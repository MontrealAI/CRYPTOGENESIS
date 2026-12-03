"""Compare the portable assessor with SQLite and public OpenSSL verification fixtures."""

import argparse
import base64
import hashlib
import json
import platform
import sqlite3
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import cryptogenesis_assess as assess

BASE = Path(__file__).resolve().parent / "examples"
FIELDS = ("id", "owner", "rights", "unit", "amount_minor", "obligation_state")


def data(name):
    return assess.read_document(BASE / name)


def sql_compare(before, after):
    class ExactSum:
        def __init__(self):
            self.value = 0

        def step(self, value):
            self.value += int(value)

        def finalize(self):
            return str(self.value)

    db = sqlite3.connect(":memory:")
    db.create_aggregate("exact_sum", 1, ExactSum)
    try:
        observed = {}
        for name, snapshot in [("a", before), ("b", after)]:
            db.execute(
                f"CREATE TABLE {name} (id TEXT PRIMARY KEY,owner TEXT NOT NULL,rights TEXT NOT NULL,unit TEXT NOT NULL,amount_minor TEXT NOT NULL,obligation_state TEXT NOT NULL) WITHOUT ROWID"
            )
            db.executemany(
                f"INSERT INTO {name} VALUES (?,?,?,?,?,?)",
                (tuple(row[k] for k in FIELDS) for row in snapshot["records"]),
            )
            observed[name + "_totals"] = dict(
                db.execute(
                    f"SELECT unit,exact_sum(amount_minor) FROM {name} GROUP BY unit ORDER BY unit"
                )
            )
            ordered = [
                dict(zip(FIELDS, row))
                for row in db.execute(
                    f"SELECT id,owner,rights,unit,amount_minor,obligation_state FROM {name} ORDER BY id"
                )
            ]
            observed[name + "_pin"] = assess.digest(
                assess.canonical({**snapshot, "records": ordered})
            )
        delta = {}
        for key in FIELDS[1:]:
            for (identity,) in db.execute(
                f"SELECT a.id FROM a JOIN b USING(id) WHERE a.{key} != b.{key}"
            ):
                delta.setdefault(identity, []).append(key)
        return {
            "added": [
                x[0]
                for x in db.execute(
                    "SELECT id FROM b EXCEPT SELECT id FROM a ORDER BY id"
                )
            ],
            "missing": [
                x[0]
                for x in db.execute(
                    "SELECT id FROM a EXCEPT SELECT id FROM b ORDER BY id"
                )
            ],
            "changed": [
                {"id": key, "fields": sorted(delta[key])} for key in sorted(delta)
            ],
            "before_totals": observed["a_totals"],
            "after_totals": observed["b_totals"],
            "before_sha256": observed["a_pin"],
            "after_sha256": observed["b_pin"],
        }
    finally:
        db.close()


def sql_inventory(inv, policy):
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(
            "CREATE TABLE assets(id,purpose,alg,provider,custodian);CREATE TABLE rules(purpose,alg,act);CREATE TABLE edges(dep,consumer);"
        )
        for row in inv["assets"]:
            db.execute(
                "INSERT INTO assets VALUES(?,?,?,?,?)",
                tuple(
                    row[k]
                    for k in ("id", "purpose", "algorithm", "provider", "custodian")
                ),
            )
            db.executemany(
                "INSERT INTO edges VALUES(?,?)",
                [(dep, row["id"]) for dep in row["depends_on"]],
            )
        db.executemany(
            "INSERT INTO rules VALUES(?,?,?)",
            ((r["purpose"], r["algorithm"], r["action"]) for r in policy["algorithms"]),
        )
        db.execute(
            "CREATE TEMP VIEW seeds AS SELECT id FROM assets JOIN rules USING(purpose,alg) WHERE act='plan-migration'"
        )
        result = {
            "migration_assets": [
                r[0] for r in db.execute("SELECT id FROM seeds ORDER BY id")
            ],
            "transitive_dependants": [
                r[0]
                for r in db.execute(
                    "WITH RECURSIVE affected(id) AS (SELECT id FROM seeds UNION SELECT consumer FROM edges JOIN affected ON affected.id=edges.dep) SELECT id FROM affected EXCEPT SELECT id FROM seeds ORDER BY id"
                )
            ],
        }
        for field, output in [
            ("provider", "shared_providers"),
            ("custodian", "shared_custodians"),
        ]:
            groups = {}
            for k, identity in db.execute(
                f"SELECT {field},id FROM assets WHERE {field} IN (SELECT {field} FROM assets GROUP BY {field} HAVING count(*) > 1) ORDER BY {field},id"
            ):
                groups.setdefault(k, []).append(identity)
            result[output] = groups
        return result
    finally:
        db.close()


def timed(fn):
    started = perf_counter_ns()
    value = fn()
    return value, perf_counter_ns() - started


def continuity_benchmark():
    before = data("records-before.json")
    base = before["records"][0]
    rows = [
        {**base, "id": f"case-{i:05d}", "amount_minor": str(i * 7 - 2500)}
        for i in range(10000)
    ]
    before["records"] = rows
    revised = [
        {**r, "owner": "other-owner"} if i % 101 == 0 else dict(r)
        for i, r in enumerate(rows)
    ]
    revised[1]["amount_minor"] = str(int(revised[1]["amount_minor"]) - 1)
    revised[2]["amount_minor"] = str(int(revised[2]["amount_minor"]) + 1)
    after = {**before, "records": list(reversed(revised))}
    vectors = {"portable": [], "sqlite": []}

    def run_portable():
        return assess.compare_records(before, after)

    def run_sql():
        return sql_compare(before, after)

    for trial in range(7):
        callbacks = [("portable", run_portable), ("sqlite", run_sql)]
        results = {}
        for name, callback in callbacks if trial % 2 == 0 else reversed(callbacks):
            result, ns = timed(callback)
            results[name] = result
            vectors[name].append(ns)
        common = results["sqlite"]
        assert all(results["portable"][k] == v for k, v in common.items())
        assert (
            common["before_totals"] == common["after_totals"]
            and len(common["changed"]) == 102
        )
    return {
        "records_each": len(rows),
        "changed_records": len(common["changed"]),
        "mismatch_receipt_sha256": assess.digest(assess.canonical(common)),
        "wall_ns": vectors,
        "median_wall_ns": {k: median(v) for k, v in vectors.items()},
        "scope": "Seven paired same-input runs on in-memory decoded JSON. Both build indexes, compute sorted content pins, field-level changes, and exact integer totals. Portable also validates the entire schema. SQLite uses an in-memory primary key and native joins; Python packs its rows and computes the same canonical digests. Excludes collection, JSON input decoding and network.",
    }


def signature_comparison():
    fixture = data("public-signature-transcripts.json")
    message = base64.b64decode(fixture["transcript_base64"], validate=True)
    evidence = {}
    commands = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        msg = root / "message"
        alt = root / "changed"
        msg.write_bytes(message)
        alt.write_bytes(message + b"!")
        for row in fixture["vectors"]:
            name = row["algorithm"]
            key = base64.b64decode(row["public_key_der_base64"], validate=True)
            sig = base64.b64decode(row["signature_base64"], validate=True)
            keypath = root / (name + ".der")
            sigpath = root / (name + ".sig")
            keypath.write_bytes(key)
            sigpath.write_bytes(sig)
            command = [
                "openssl",
                "pkeyutl",
                "-verify",
                "-rawin",
                "-pubin",
                "-keyform",
                "DER",
                "-inkey",
                str(keypath),
                "-sigfile",
                str(sigpath),
                "-provider",
                "default",
                "-propquery",
                "provider=default",
            ]
            if row["context"]:
                command += ["-pkeyopt", "context-string:" + row["context"]]
            commands[name] = command
            valid = subprocess.run(
                command + ["-in", str(msg)],
                capture_output=True,
                timeout=15,
                check=False,
            )
            wrong = subprocess.run(
                command + ["-in", str(alt)],
                capture_output=True,
                timeout=15,
                check=False,
            )
            if valid.returncode != 0 or wrong.returncode != 1:
                raise RuntimeError(
                    "OpenSSL did not meet the reference case for " + name
                )
            evidence[name] = {
                "public_key_spki_der_bytes": len(key),
                "signature_bytes": len(sig),
                "original": "accepted",
                "changed": "rejected",
                "wall_ns": [],
            }
        names = list(commands)
        for trial in range(7):
            for name in names[trial % len(names) :] + names[: trial % len(names)]:
                _, ns = timed(
                    lambda name=name: subprocess.run(
                        commands[name] + ["-in", str(msg)],
                        capture_output=True,
                        timeout=15,
                        check=True,
                    )
                )
                evidence[name]["wall_ns"].append(ns)
        for record in evidence.values():
            record["median_wall_ns"] = median(record["wall_ns"])
    return {
        "provider": subprocess.check_output(["openssl", "version"], text=True).strip(),
        "transcript_bytes": len(message),
        "transcript_sha256": hashlib.sha256(message).hexdigest(),
        "fixture_sha256": hashlib.sha256(
            (BASE / "public-signature-transcripts.json").read_bytes()
        ).hexdigest(),
        "algorithms": evidence,
        "scope": "Existing public signatures, one historic message, direct public-key verification, seven process-inclusive timings per scheme. No key generation, external endpoint, private key, signing or transport measurement.",
    }


def run(with_openssl=True):
    before = data("records-before.json")
    altered = data("records-altered.json")
    recovered = data("records-recovered.json")
    inv = data("inventory.json")
    policy = data("policy.json")
    observed = assess.assess(inv, policy, BASE / "evidence", "2026-12-03")
    reference = sql_inventory(inv, policy)
    assert all(observed[k] == v for k, v in reference.items())
    counts = Counter(row["action"] for row in observed["rows"])
    assert counts == {"plan-migration": 2, "monitor": 2, "evaluate": 1, "unmapped": 1}
    delta = sql_compare(before, altered)
    assert all(
        assess.compare_records(before, altered)[k] == v for k, v in delta.items()
    )
    assert assess.compare_records(before, recovered)["status"] == "equal"
    return {
        "schema": "cryptogenesis.pilot.qualification.v1",
        "version": assess.__version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version,
        "inventory_sql_reference": reference,
        "synthetic_record_differences": delta["changed"],
        "record_comparison": continuity_benchmark(),
        "public_signatures": signature_comparison() if with_openssl else None,
        "independent_institutional_acceptance": False,
    }


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--without-openssl", action="store_true")
    opts = args.parse_args()
    if not __debug__:
        raise SystemExit("run with Python assertions enabled")
    print(json.dumps(run(not opts.without_openssl), indent=2, sort_keys=True))
