"""Measure an independent, checkpoint-indexed cost audit of the AGIJobManager overlap workload."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import file_digest, sha256
from itertools import accumulate
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median_low
from tarfile import open as open_tar
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import MAX_INT, canonical
from cryptogenesis.ledger import block_id
from cryptogenesis.submission import transaction_id


RECEIPT = "AGIJOBMANAGER-LOCAL-OVERLAP-RECEIPT.json"
GETH = "geth-osaka-overlap-2/applied.json"
GETH_COLD = "geth-osaka-overlap-cold/readback.json"
NATIVE = "native-fresh-overlap-3"
LIABILITIES = ("lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds", "lockedClaims")
FIELDS = ("operations", "refused", "charged_fee", "refused_fee", "reported_gas", "signed_envelope_bytes",
          "escrow_checkpoint_sum", "total_liability_checkpoint_sum")
UNPRICED = ("distributed_security_and_operator_cost", "energy", "storage_service", "network_service",
            "verification_and_recovery_service", "labor", "capital_time_and_rate", "external_expenses")
REPETITIONS = 11


def require(condition, message):
    if not condition:
        raise ValueError(message)


def uint(value):
    if type(value) is str and value.isascii() and value.isdecimal() and len(value) <= 19:
        value = int(value)
    require(type(value) is int and 0 <= value <= MAX_INT, "expected a bounded integer measurement")
    return value


def read_member(archive, name, expected_sha256=None):
    entries = [member for member in archive.getmembers() if member.name == name]
    require(len(entries) == 1 and entries[0].isfile() and entries[0].size <= 4 * 1024 * 1024,
            f"invalid bounded public archive member {name}")
    with archive.extractfile(entries[0]) as member:
        raw = member.read()
    if expected_sha256 is not None:
        require(sha256(raw).hexdigest() == expected_sha256, "public receipt differs from its recorded digest")
    return json.loads(raw)


def sha(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def position(state, reverted, fee, gas, size):
    liabilities = state["liabilities"]
    require(set(liabilities) == set(LIABILITIES), "incomplete AGIJobManager liabilities")
    amounts = tuple(uint(liabilities[name]) for name in LIABILITIES)
    require(sum(amounts) == uint(state["balances"]["manager"]), "application custody does not match liabilities")
    return 1, int(reverted), fee, fee if reverted else 0, gas, size, amounts[0], sum(amounts)


def read_overlap(path, archive_sha256):
    require(path.stat().st_size <= 64 * 1024 * 1024 and sha(path) == archive_sha256,
            "overlap archive differs from the separately retained SHA-256")
    positions = {"native": [], "geth": []}
    with open_tar(path, "r:gz") as archive:
        metadata = read_member(archive, RECEIPT)
        manifest = {entry["path"]: entry["sha256"] for entry in metadata["artifacts"]}
        observed = read_member(archive, GETH, manifest[GETH])
        geth = observed["continuation"]["rows"]
        cold = read_member(archive, GETH_COLD, manifest[GETH_COLD])
        native_result = read_member(archive, f"{NATIVE}/result.json", manifest[f"{NATIVE}/result.json"])
        end = metadata["recovery"]
        require(uint(end["native_certificates"]) == 43 + len(geth)
                and uint(end["geth_signed_receipt_count"]) == 46 + len(geth)
                and end["native_keyless_replay"] is True and end["geth_keyless_reimport"] is True,
                "missing scoped native and Geth replay evidence")
        require(cold["terminal"] == end["geth_terminal"] == observed["application_terminal_block"]
                and cold["manifest_sha256"] == native_result["fresh_geth_receipt_sha256"] == manifest[GETH]
                and native_result["native_terminal"] == end["native_terminal"], "trusted terminal receipts disagree")
        require(len(geth) == uint(metadata["application"]["extension_calls"]) == 24, "unexpected overlap window size")
        for index, ethereum in enumerate(geth, 1):
            block = read_member(archive, f"{NATIVE}/public/seals/{43 + index:08d}.json")["native_block"]["body"]
            transaction, = block["transactions"]
            native = read_member(archive, f"{NATIVE}/extension-{index:02d}.json")
            receipt = native["receipt"]
            signed = ethereum["signed"]
            reverted = receipt["outcome"] == "reverted"
            require(receipt["outcome"] in ("reverted", "success") and uint(ethereum["status"]) == int(not reverted)
                    and uint(signed["status"]) == uint(ethereum["status"])
                    and receipt["label"] == f"{ethereum['role']} {ethereum['method']}"
                    and native["index"] == index and native["native_height"] == block["height"] == 43 + index
                    and native["geth_block_hash"] == signed["block"] and uint(signed["number"]) == 46 + index
                    and native["native_block_id"] == receipt["block_id"] == block_id(block)
                    and transaction_id(transaction) == receipt["transaction"], "position, signed receipt or outcome differs")
            require(native["state"] == ethereum["state"], "source reports do not agree at the cost checkpoint")
            fee_native = uint(receipt["fee_test_atomic"])
            delta = receipt["native_fee_credits_and_debits_test_atomic"]
            require(set(type(value) for value in delta.values()) == {int} and sum(delta.values()) == 0
                    and sum(v for v in delta.values() if v > 0) == fee_native, "native actual fee does not reconcile")
            gas_geth, fee_geth = uint(signed["gasUsed"]), uint(signed["feeWei"])
            require(fee_geth == gas_geth * uint(signed["effectiveGasPrice"]), "Geth fee does not reconcile")
            positions["native"].append(position(native["state"], reverted, fee_native,
                                                uint(receipt["native_message_gas"]), len(canonical(transaction))))
            positions["geth"].append(position(ethereum["state"], reverted, fee_geth, gas_geth, uint(signed["rawBytes"])))
        require(native["native_block_id"] == end["native_terminal"]["block_id"]
                and block["state_root"] == end["native_terminal"]["state_root"]
                and signed["block"] == cold["terminal"]["hash"] and positions["native"][-1][-1] == 0,
                "overlap positions do not reach the expected terminal liabilities and roots")
    return metadata, positions


def freeze(archive_sha256, length):
    require(24 <= length <= 64, "audit query workload expects between 24 and 64 observed positions")
    seed = "issue72-overlapping-cost-audit-v1"
    candidates = [(start, stop) for start in range(length) for stop in range(start + 1, length + 1)]
    ordered = sorted(candidates, key=lambda interval: sha256(canonical([seed, *interval])).digest())
    return {"schema": "sov.agijobmanager-cost-audit-plan.v1", "archive_sha256": archive_sha256, "seed": seed,
            "positions": length, "development": [list(pair) for pair in ordered[:24]],
            "held_out": [list(pair) for pair in ordered[24:152]], "repetitions": REPETITIONS}


def prefix(rows):
    return [tuple(accumulate(column, initial=0)) for column in zip(*rows)]


def incremental(columns, windows):
    return [tuple(column[stop] - column[start] for column in columns) for start, stop in windows]


def conventional(rows, windows):
    """Warm exact in-process sums over the same authenticated in-memory rows."""
    return [tuple(map(sum, zip(*rows[start:stop]))) for start, stop in windows]


def sqlite_setup(database, rows):
    database.execute(f"CREATE TABLE observation (id INTEGER PRIMARY KEY, {', '.join(f'{key} INTEGER' for key in FIELDS)})")
    database.executemany(f"INSERT INTO observation VALUES ({','.join('?' for _ in range(len(FIELDS) + 1))})",
                         ((index, *row) for index, row in enumerate(rows, 1)))
    cumulative = ", ".join(f"SUM({key}) OVER (ORDER BY id) AS {key}" for key in FIELDS)
    database.execute(f"CREATE TABLE cumulative AS SELECT id, {cumulative} FROM observation")
    database.execute("INSERT INTO cumulative VALUES (" + ",".join("0" for _ in range(len(FIELDS) + 1)) + ")")
    database.execute("CREATE UNIQUE INDEX position ON cumulative(id)")


def sqlite_lookup(database, windows):
    placeholders = ",".join("(?,?,?)" for _ in windows)
    differences = ",".join(f"b.{field}-a.{field}" for field in FIELDS)
    return database.execute(f"WITH queries(seq,start,stop) AS (VALUES {placeholders}) SELECT {differences} "
                            "FROM queries JOIN cumulative a ON a.id=start JOIN cumulative b ON b.id=stop ORDER BY seq",
                            [number for i, (start, stop) in enumerate(windows) for number in (i, start, stop)]).fetchall()


def timed(function, *args):
    begin, cpu = perf_counter_ns(), process_time_ns()
    output = function(*args)
    return output, {"wall_ns": perf_counter_ns() - begin, "cpu_ns": process_time_ns() - cpu}


def costs(rows, plan):
    require(all(sum(column) <= MAX_INT for column in zip(*rows)), "cost totals exceed the common integer domain")
    columns, array_setup = timed(prefix, rows)
    measures = {name: [] for name in ("prefix", "conventional-scan", "conventional-sqlite")}
    with closing(sqlite3.connect(":memory:")) as db:
        _, sql_setup = timed(sqlite_setup, db, rows)
        routes = {"prefix": (incremental, columns), "conventional-scan": (conventional, rows),
                  "conventional-sqlite": (sqlite_lookup, db)}
        for function, data in routes.values():
            function(data, plan["development"])
        expected = conventional(rows, plan["held_out"])
        names = tuple(routes)
        for run in range(plan["repetitions"]):
            shift = run % len(names)
            for name in names[shift:] + names[:shift]:
                result, measurement = timed(*routes[name], plan["held_out"])
                require(result == expected, f"{name} differs on a held-out economic audit window")
                measures[name].append(measurement)
    return {"setup": {"prefix": array_setup, "conventional-scan": {"wall_ns": 0, "cpu_ns": 0},
                      "conventional-sqlite": sql_setup},
            "samples": measures,
            "median_wall_ns": {name: median_low(entry["wall_ns"] for entry in values)
                               for name, values in measures.items()},
            "median_cpu_ns": {name: median_low(entry["cpu_ns"] for entry in values)
                              for name, values in measures.items()},
            "held_out_output_sha256": sha256(canonical([list(row) for row in expected])).hexdigest()}


def run(archive, expected_sha256, output):
    output.mkdir()
    (metadata, rows_by_ledger), acquisition = timed(read_overlap, archive, expected_sha256)
    plan = freeze(expected_sha256, len(rows_by_ledger["native"]))
    (output / "plan.json").write_bytes(canonical(plan) + b"\n")
    measures = {}
    for name, rows in rows_by_ledger.items():
        fees = dict(zip(FIELDS, map(sum, zip(*rows))))
        measures[name] = {"extension_accounting": fees, "fee_unit": "TEST_atomic" if name == "native" else "development_wei",
                          "peak_escrow": max(row[-2] for row in rows), "peak_total_liability": max(row[-1] for row in rows),
                          "cost_query": costs(rows, plan)}
    return {"schema": "sov.agijobmanager-cost-audit.v1", "scope": metadata["scope"], "plan_sha256": sha(output / "plan.json"),
            "source": metadata["source"], "terminal_anchors": metadata["recovery"], "required_live_cost_evidence": list(UNPRICED),
            "audit_implementation_sha256": sha(Path(__file__)),
            "audit_environment": {"os": platform.system(), "machine": platform.machine(),
                                  "python": platform.python_version(), "sqlite": sqlite3.sqlite_version},
            "archive_check_and_normalization": acquisition, "archive_bytes": archive.stat().st_size,
            "measurements": measures, "matched_held_out_windows_per_ledger": len(plan["held_out"]),
            "exposure_unit": "Mock-token micro-units summed across certified post-operation checkpoints",
            "timing_scope": "Audit computation after archive acquisition. The same frozen queries apply to three routes.",
            "complete_operating_cost": "BLOCKED", "service_equivalence": "NOT RUN", "financial_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256", required=True, help="separately retained SHA-256 of the public overlap archive")
    args = parser.parse_args()
    report = run(args.archive, args.sha256, args.output)
    (args.output / "verified.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
