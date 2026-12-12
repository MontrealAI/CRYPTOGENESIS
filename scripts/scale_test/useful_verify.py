"""Check the offline TEST evidence with the installed wheel and an external inventory pin.

This replays the agent's signed public history. The pool, operator and paired
measurements are checked as records. Real sites and person-level acceptance
cannot be inferred. Invoke useful_pool.py / useful_recovery.py for a fresh run.
"""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import sys
from statistics import median
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_rehearsal_receipt
import useful_cost_check
import useful_pool_audit
import useful_readback
import useful_regression


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def parallel_readback(data, meta, seen):
    require(data["runner"] == digest(HERE/"useful_parallel.py") and data["wheel"] == meta["wheel"]
            and data["provider"] == meta["provider"] and len(set(data["cpus"])) == 2
            and data["live_credit"] == data["operators"] == 0 and data["promotion"] is False,
            "incorrect parallel comparison scope")
    require(data["isolated"] == useful_pool_audit.totals(2, isolated=True) and
            data["opening"] == data["terminal"] == data["replay"]["totals"] == useful_pool_audit.totals(2)
            and len(data["exits"]) == len(data["duties"]) == len(data["replay"]["checkpoints"]) == 2,
            "incorrect parallel obligations")
    heads = data["replay"]["checkpoints"]
    for slot, head in enumerate(heads):
        duty, exit_record = data["duties"][slot], data["exits"][slot]
        require(duty["members"] == duty["performed"] == 9 and duty["duties"] == 218 and
                head["chain_id"] not in seen and head["height"] == exit_record["height"] == 116 and
                head["tip"] == exit_record["tip"], "incorrect parallel certification")
        seen.add(head["chain_id"])
    require(data["fixed_order"] == "ABBA-BAAB", "unexpected schedule")
    for step, (kind, batch) in enumerate(zip("ABBABAAB", data["results"], strict=True)):
        lanes = batch["lanes"]
        require(batch["mode"] == ("serial" if kind == "A" else "parallel") and len(lanes) == 2
                and batch["cpu_ns"] > 0 and batch["relay_bytes"] > 0, "incomplete batch")
        for i, lane in enumerate(lanes):
            require(lane["slot"] == i and lane["checkpoint"]["chain_id"] == heads[i]["chain_id"] and
                    lane["checkpoint"]["height"] == 67 + 6*(step+1) and
                    0 <= lane["start_ns"] < lane["paid_ns"] < lane["end_ns"] <= batch["elapsed_ns"]
                    and 0 < lane["payment_finality_ns"] <= lane["paid_ns"]-lane["start_ns"]
                    and len(lane["job_finality_ns"]) == 5 and min(lane["job_finality_ns"]) > 0
                    and sum(lane["job_finality_ns"]) <= lane["end_ns"]-lane["paid_ns"],
                    "wrong number or timing of payment and Job certificates")
        overlap = max(0, min(l["end_ns"] for l in lanes)-max(l["start_ns"] for l in lanes))
        require(overlap == batch["overlap_ns"] and (overlap > 0) == (kind == "B"), "different overlap")
    summary = {}
    for mode in ("serial", "parallel"):
        rows = [r for r in data["results"] if r["mode"] == mode]
        times = [r["elapsed_ns"] for r in rows]
        summary[mode] = dict(median_batch_ns=median(times), worst_batch_ns=max(times),
                             outcomes_s=16e9/sum(times), cpu_ns_per_outcome=sum(r["cpu_ns"] for r in rows)/16)
    require(summary == data["summary"], "unmatched speed or CPU report")
    return dict(summary=summary, rate_ratio=summary["parallel"]["outcomes_s"]/summary["serial"]["outcomes_s"],
                cpu_ratio=summary["parallel"]["cpu_ns_per_outcome"]/summary["serial"]["cpu_ns_per_outcome"])


def verify_evidence(root, digest_pin, wheel):
    inventory = root / "inventory.json"
    raw = inventory.read_bytes()
    require(sha256(raw).hexdigest() == digest_pin, "changed inventory")
    meta = json.loads(raw)
    files = meta["files"]
    actual = {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*")
              if p.is_file() and p != inventory and not p.is_symlink()}
    require(files == actual, "unexpected, missing or substituted evidence")
    with redirect_stdout(sys.stderr):
        useful_regression.check(wheel, meta["wheel"])
    def read(name):
        return json.loads((root/name).read_bytes())

    client = read("clients.json")
    en, fr, agent = client["traces"]
    require([t["case"] for t in client["traces"]] == ["en", "fr", "agent"] and
            len({t["audit"]["chain_id"] for t in client["traces"]}) == 3 and
            client["agent_archive_sha256"] == files["agent-public.zip"] and client["human_acceptance"] is False,
            "different journey or claim")
    with TemporaryDirectory() as temp, ZipFile(root/"agent-public.zip") as archive:
        names = ["genesis.json", *(f"stage-{i:04d}.json" for i in range(1, 14))]
        require(sorted(archive.namelist()) == names, "unexpected public archive entry")
        for name in names:
            require(archive.getinfo(name).file_size < 2**21, "oversized record")
            (Path(temp)/name).write_bytes(archive.read(name))
        replayed = useful_readback.audit(Path(temp), agent["audit"]["pin"])
    for k in ("chain_id", "tip", "state_root", "height", "stages", "balances", "supply", "fees"):
        require(replayed[k] == agent["audit"][k], "different certified " + k)
    for t in (en, fr, agent):
        require([s["balances"] for s in t["audit"]["stages"]] == [s["balances"] for s in replayed["stages"]],
                "unmatched ownership path")
    require(agent["checks"]["txids"] == [s["txid"] for s in replayed["stages"]], "unmatched receipts")
    pilot = HERE / "receipts"
    opening = audit_rehearsal_receipt.check((pilot/"rehearsal-49-signed.json").read_bytes(),
        "0940cb2f461a9b1c4838cca357c554844d20b1f9b50659b034da10fb5a5bd8f7",
        json.loads((pilot/"rehearsal-49-predeclared.json").read_bytes()),
        "dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1", "1b6a67e850477e08d5848449e467cf91eb17f7ce")
    small, recovery = read("pooled.json"), read("recovery.json")
    require(small["fault"]["valid_votes"] == 3 < small["fault"]["quorum"] == 4 and
            small["fault"]["parent"]["height"] == 13 < small["fault"]["held_until"][0]["height"] == 29
            and small["isolated"]["in_transit"] == 40 and small["isolated"]["entitlements"]["pending"] == 4
            and small["terminal"]["supply"] == small["terminal"]["spendable"] == 2000
            and small["terminal"]["application_escrow"] == small["terminal"]["in_transit"] == 0
            and small["terminal"]["entitlements"] == dict(claimed=0, cancelled=0, pending=0, settled=2, refunded=2)
            and small["local_jobs"] == 2 and small["altered_proofs_refused"] == 12
            and recovery["source_sha256"] == files["pooled.json"] and not recovery["independent_witness"]
            and len(small["pools"]) == len(recovery["results"]) == 2, "incomplete offline control")
    for pool, restored in zip(small["pools"], recovery["results"], strict=True):
        r = restored["recovered"]
        require(pool["checkpoint"] == r["checkpoint"] and r["keyless_restore"] and not r["eligible"]
                and r["roster_status"] == "retired" and r["role"] == pool["exit_role"]
                and r["certified_exit"]["height"] == pool["exit_height"] == 29
                and r["certified_exit"]["before_test"] == r["certified_exit"]["after_test"] == pool["exit_reward"] > 0
                and r["verified_feed_records"] == restored["reopened_records"] > 0
                and r["joins"] == 5 and r["disjoint_handoffs"] == 2 and not r["live_credit"]
                and pool["duplicate_refusals"] == ["domain_claim", "domain_cancel", "domain_settle", "domain_refund"],
                "unmatched operator verification")
    groups, chains = {}, set()
    for count in (2, 3, 4):
        folder = f"case-{count}"
        key = folder+"/receipt.json"
        report = useful_pool_audit.audit(root/folder, files[key], meta["wheel"])
        require(report["shape"]["pools"] == count, "layout swapped")
        for head in read(key)["recovered"]["checkpoints"]:
            require(head["chain_id"] not in chains, "reused chain")
            chains.add(head["chain_id"])
        report["alterations_refused"] = useful_pool_audit.challenge(root/folder, meta["wheel"], False)
        groups[folder] = report
    parallel = [parallel_readback(read(name), meta, chains)
                for name in ("parallel.json", "parallel-2.json", "parallel-3.json")]
    comparisons = {}
    for name in ("cost.json", "cost-repeat.json"):
        data = (root/name).read_bytes()
        comparisons[name] = dict(useful_cost_check.check(data, files[name]),
                                  changes_refused=useful_cost_check.check_mutations(data))
    return dict(live_credit=0, pilot_receipt=opening, replayed_stages=replayed["height"],
                fees=replayed["fees"], recovered_roles=2, shapes=groups, cost=comparisons, parallel=parallel)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--inventory-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_evidence(HERE/"receipts/useful-work", args.inventory_sha256, args.wheel),
                     sort_keys=True, indent=2))
