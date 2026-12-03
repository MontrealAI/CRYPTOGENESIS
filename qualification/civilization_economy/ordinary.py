"""Run and cold-check a conventional SQLite procurement with separately signed authorizations."""

import argparse
import base64
import copy
import json
import platform
import resource
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

from .customer import HERE, encode, load, openssl, require, sha, tender

ACCOUNTS = {
    "sponsor": 20000,
    "buyer": 20000,
    "supplier": 0,
    "worker": 0,
    "reviewer": 0,
    "publisher": 0,
    "commission": 0,
    "future-commission": 0,
    "service-provider": 0,
    "refund-reserve": 0,
    "processor": 0,
}
ROLES = ("sponsor", "buyer", "supplier", "reviewer", "auditor")
# This fixed tender acts as the ordinary platform's authorization policy.
AUTHORIZATIONS = {
    "contract": ("sponsor", ()),
    "escrow": ("sponsor", (("sponsor", "commission", 4500),)),
    "receipt": ("reviewer", ()),
    "award": ("sponsor", (("commission", "worker", 4500),)),
    "agreement": ("supplier", ()),
    "paid-right": ("buyer", (("buyer", "supplier", 12000), ("buyer", "processor", 3))),
    "operated": ("reviewer", ()),
    "service-cost": ("supplier", (("supplier", "service-provider", 1200),)),
    "reserve": ("supplier", (("supplier", "refund-reserve", 1800),)),
    "successor": ("supplier", (("supplier", "future-commission", 3200),)),
    "refund": ("sponsor", (("commission", "sponsor", 4500),)),
}


def authorized(token, role, postings, rights):
    expected = AUTHORIZATIONS.get(token)
    require(
        expected == (role, tuple(tuple(row) for row in postings)),
        "ordinary role or posting is unauthorized",
    )
    require(
        (tuple(rights) if rights else None)
        == (("R01-FC-C", "buyer") if token == "paid-right" else None),
        "ordinary right differs from the fixed tender",
    )


SCHEMA = """CREATE TABLE accounts(name TEXT PRIMARY KEY,balance INTEGER NOT NULL CHECK(balance>=0));
CREATE TABLE journal(seq INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE, body BLOB NOT NULL, hash TEXT NOT NULL, sig BLOB NOT NULL);
CREATE TABLE rights(asset TEXT NOT NULL, buyer TEXT NOT NULL, PRIMARY KEY(asset,buyer));"""


def signing_key(root, role):
    key = root / (role + ".pem")
    openssl(["genpkey", "-algorithm", "ED25519", "-out", key])
    return key, openssl(["pkey", "-in", key, "-pubout", "-outform", "DER"])


def signed(key, body, root):
    path = root / "to-sign"
    path.write_bytes(encode(body))
    return openssl(["pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", path])


def verify_sig(public, body, signature, root):
    (root / "key").write_bytes(public)
    (root / "msg").write_bytes(encode(body))
    (root / "sig").write_bytes(signature)
    openssl(
        [
            "pkeyutl",
            "-verify",
            "-rawin",
            "-pubin",
            "-keyform",
            "DER",
            "-inkey",
            root / "key",
            "-in",
            root / "msg",
            "-sigfile",
            root / "sig",
        ]
    )


def connect(path):
    db = sqlite3.connect(path, timeout=8, isolation_level=None)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    return db


def append(
    db,
    keys,
    root,
    *,
    token,
    role,
    purpose,
    postings=(),
    rights=None,
    exercise_failure=False,
):
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT 1 FROM journal WHERE token=?", (token,)).fetchone():
            raise ValueError("duplicate authorized operation")
        authorized(token, role, postings, rights)
        old = db.execute(
            "SELECT seq,hash FROM journal ORDER BY seq DESC LIMIT 1"
        ).fetchone() or (0, "0" * 64)
        body = {
            "sequence": old[0] + 1,
            "previous": old[1],
            "token": token,
            "role": role,
            "purpose": purpose,
            "postings": [list(x) for x in postings],
            "rights": list(rights) if rights else None,
        }
        sig = signed(keys[role], body, root)
        for debit, credit, amount in postings:
            require(
                debit != credit and type(amount) is int and amount > 0,
                "invalid double-entry allocation",
            )
            cur = db.execute(
                "UPDATE accounts SET balance=balance-? WHERE name=? AND balance>=?",
                (amount, debit, amount),
            )
            require(cur.rowcount == 1, "insufficient funds")
            require(
                db.execute(
                    "UPDATE accounts SET balance=balance+? WHERE name=?",
                    (amount, credit),
                ).rowcount
                == 1,
                "missing recipient",
            )
        if rights:
            db.execute("INSERT INTO rights(asset,buyer) VALUES(?,?)", rights)
        if exercise_failure:
            raise RuntimeError(
                "deliberate interruption before immutable journal insertion"
            )
        h = sha(encode(body) + sig)
        db.execute(
            "INSERT INTO journal VALUES(?,?,?,?,?)",
            (old[0] + 1, token, encode(body), h, sig),
        )
        db.commit()
        return h
    except BaseException:
        db.rollback()
        raise


def readback(output, trusted, expected_technical):
    require(
        output["schema"] == "sovereign.civilization.ordinary-procurement.v1"
        and output["technical_receipt_sha256"] == expected_technical,
        "wrong conventional contract or receipt",
    )
    checkpoint = output["detached_checkpoint"]
    require(
        sha(encode(checkpoint)) == trusted, "substituted detached ordinary checkpoint"
    )
    keys = {
        n: base64.b64decode(v, validate=True) for n, v in output["public_keys"].items()
    }
    require(
        set(keys) == set(ROLES) and len({sha(x) for x in keys.values()}) == len(ROLES),
        "invalid ordinary role keys",
    )
    values = dict(ACCOUNTS)
    rights = set()
    head = "0" * 64
    ids = set()
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        for i, e in enumerate(output["journal"], 1):
            b = e["body"]
            signature = base64.b64decode(e["signature"], validate=True)
            require(
                b["sequence"] == i and b["previous"] == head and b["token"] not in ids,
                "duplicate or broken ordinary log",
            )
            authorized(b["token"], b["role"], b["postings"], b["rights"])
            ids.add(b["token"])
            verify_sig(keys[b["role"]], b, signature, root)
            head = sha(encode(b) + signature)
            require(e["hash"] == head, "signed ordinary event differs")
            for debit, credit, amount in b["postings"]:
                require(
                    debit != credit
                    and type(amount) is int
                    and amount > 0
                    and values[debit] >= amount,
                    "invalid portable journal payment",
                )
                values[debit] -= amount
                values[credit] += amount
            if b["rights"]:
                r = tuple(b["rights"])
                require(r not in rights, "duplicate portable right")
                rights.add(r)
        path_ids = ["contract", "escrow", "receipt"] + (
            [
                "award",
                "agreement",
                "paid-right",
                "operated",
                "service-cost",
                "reserve",
                "successor",
            ]
            if rights
            else ["refund"]
        )
        require(
            [entry["body"]["token"] for entry in output["journal"]] == path_ids,
            "ordinary authorization sequence is incomplete",
        )
        require(
            checkpoint["statement"]
            == {
                "tip": head,
                "event_count": len(ids),
                "technical_receipt_sha256": expected_technical,
                "account_state_sha256": sha(encode(values)),
                "rights_sha256": sha(encode(sorted(rights))),
            }
            and output["terminal_accounts"] == values
            and sum(values.values()) == sum(ACCOUNTS.values()),
            "ordinary checkpoint and portal state differ",
        )
        require(
            set(checkpoint["signatures"]) == {"buyer", "auditor"},
            "two checkpoint signatures required",
        )
        for role, sig in checkpoint["signatures"].items():
            verify_sig(
                keys[role],
                checkpoint["statement"],
                base64.b64decode(sig, validate=True),
                root,
            )
    return {
        "native_blockchain_used": False,
        "signed_events_verified": len(ids),
        "checkpoint_sha256": trusted,
        "two_checkpoint_signatures": True,
        "ordinary_rights": len(rights),
        "economic_conservation_test": sum(values.values()),
        "technical_receipt_sha256": expected_technical,
    }


def run(terms, technical, expected_technical):
    require(
        sha(technical.read_bytes()) == expected_technical,
        "expected independently obtained evaluation receipt",
    )
    original = load(technical)
    eligible = (
        original.get("stage") == "FC-C"
        and original.get("decision") == "GO"
        and original.get("eligible") is True
        and original.get("correctness", {}).get("complete_delivery") is True
    )
    cold = tender(terms, eligible=eligible, incumbent=True)
    warm = tender(terms, eligible=True, incumbent=True)
    require(warm["decision"] == "ORDINARY", "matched-equivalent renewal must compete")
    cpu = time.process_time_ns()
    wall = time.monotonic_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    stage_times = {}
    with tempfile.TemporaryDirectory(prefix="ordinary-r01-procurement-") as name:
        root = Path(name)
        t = time.monotonic_ns()
        generated = {r: signing_key(root, r) for r in ROLES}
        keys = {r: q[0] for r, q in generated.items()}
        public = {r: base64.b64encode(q[1]).decode() for r, q in generated.items()}
        stage_times["five_key_enrollments_ns"] = time.monotonic_ns() - t
        dbpath = root / "procurement.sqlite"
        db = connect(dbpath)
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO accounts VALUES(?,?)", ACCOUNTS.items())
        t = time.monotonic_ns()

        def post(token, role, purpose, postings=(), rights=None, fail=False):
            return append(
                db,
                keys,
                root,
                token=token,
                role=role,
                purpose=purpose,
                postings=postings,
                rights=rights,
                exercise_failure=fail,
            )

        post(
            "contract",
            "sponsor",
            "Freeze the public FC-C technical handoff " + expected_technical,
        )
        post(
            "escrow",
            "sponsor",
            "ordinary funded service commission",
            [("sponsor", "commission", 4500)],
        )
        post(
            "receipt",
            "reviewer",
            "independently obtained FC-C outcome " + str(original.get("decision")),
        )
        if eligible:
            post(
                "award",
                "sponsor",
                "settle funded commission",
                [("commission", "worker", 4500)],
            )
            post(
                "agreement",
                "supplier",
                "grant nonexclusive reproducible operational service and refund obligations",
            )
            post(
                "paid-right",
                "buyer",
                "accept licence and service atomically",
                [("buyer", "supplier", 12000), ("buyer", "processor", 3)],
                ("R01-FC-C", "buyer"),
            )
            post(
                "operated",
                "reviewer",
                "one completed checked site " + expected_technical,
            )
            post(
                "service-cost",
                "supplier",
                "contracted source service reimbursement",
                [("supplier", "service-provider", 1200)],
            )
            post(
                "reserve",
                "supplier",
                "reserve for maintenance or refund",
                [("supplier", "refund-reserve", 1800)],
            )
            post(
                "successor",
                "supplier",
                "reinvest earlier proceeds in a separate future commission",
                [("supplier", "future-commission", 3200)],
            )
        else:
            post(
                "refund",
                "sponsor",
                "unearned service refunds intact escrow",
                [("commission", "sponsor", 4500)],
            )
        stage_times["contract_and_operations_ns"] = time.monotonic_ns() - t
        count = db.execute("SELECT count(*) FROM journal").fetchone()[0]
        start = db.execute("SELECT name,balance FROM accounts ORDER BY name").fetchall()
        try:
            post(
                "contract",
                "buyer",
                "duplicate charged action",
                [("buyer", "supplier", 1)],
            )
        except ValueError as e:
            require(
                str(e) == "duplicate authorized operation",
                "unexpected duplicate outcome",
            )
        else:
            raise ValueError("duplicate order accepted")
        probe = connect(dbpath)
        # Roll back a separately signed permissioned transaction on an isolated database snapshot.
        scratchpath = root / "rollback.sqlite"
        scratch = connect(scratchpath)
        db.backup(scratch)
        scratch.execute("DELETE FROM journal WHERE token='escrow'")
        try:
            append(
                scratch,
                keys,
                root,
                token="escrow",
                role="sponsor",
                purpose="deliberate interrupted escrow",
                postings=[("sponsor", "commission", 4500)],
                exercise_failure=True,
            )
        except RuntimeError as e:
            require("deliberate interruption" in str(e), "unexpected interruption")
        else:
            raise ValueError("interruption test failed")
        require(
            start
            == scratch.execute(
                "SELECT name,balance FROM accounts ORDER BY name"
            ).fetchall()
            and len(
                scratch.execute(
                    "SELECT token FROM journal WHERE token='escrow'"
                ).fetchall()
            )
            == 0,
            "interrupted independent connection changed ordinary balances",
        )
        scratch.close()
        db.execute("BEGIN IMMEDIATE")
        probe.execute("PRAGMA busy_timeout=0")
        try:
            probe.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            require("locked" in str(e), "unexpected simultaneous writer outcome")
        else:
            raise ValueError("competing ordinary writer bypassed active transaction")
        finally:
            db.rollback()
        probe.close()
        try:
            post(
                "unauthorized",
                "buyer",
                "attempt to spend the sponsor balance",
                [("sponsor", "supplier", 1)],
            )
        except ValueError as e:
            require("unauthorized" in str(e), "unexpected wrong-role refusal")
        else:
            raise ValueError("wrong role changed ordinary balance")
        require(
            start
            == db.execute("SELECT name,balance FROM accounts ORDER BY name").fetchall()
            and count == db.execute("SELECT count(*) FROM journal").fetchone()[0],
            "uncommitted or replayed work changed ordinary balances",
        )
        db.execute("PRAGMA wal_checkpoint(FULL)")
        db.close()
        db = sqlite3.connect(f"file:{dbpath}?mode=ro", uri=True)
        require(
            db.execute("PRAGMA integrity_check").fetchone() == ("ok",),
            "cold reopened database differs",
        )
        journal = [
            {
                "body": json.loads(b),
                "hash": h,
                "signature": base64.b64encode(sig).decode(),
            }
            for b, h, sig in db.execute(
                "SELECT body,hash,sig FROM journal ORDER BY seq"
            )
        ]
        balances = dict(db.execute("SELECT name,balance FROM accounts"))
        rights = sorted(db.execute("SELECT * FROM rights"))
        db.close()
        st = {
            "tip": journal[-1]["hash"],
            "event_count": len(journal),
            "technical_receipt_sha256": expected_technical,
            "account_state_sha256": sha(encode(balances)),
            "rights_sha256": sha(encode(rights)),
        }
        checkpoint = {
            "statement": st,
            "signatures": {
                role: base64.b64encode(signed(keys[role], st, root)).decode()
                for role in ("buyer", "auditor")
            },
        }
        output = {
            "schema": "sovereign.civilization.ordinary-procurement.v1",
            "technical_receipt_sha256": expected_technical,
            "ordinary_renewal_winner": warm["decision"] == "ORDINARY",
            "same_receipt_commercial_result": cold,
            "provenance": {
                "independent_organizations": 0,
                "external_customers": 0,
                "native_payments": 0,
                "scope": "Executable conventional procurement counterfactual using the same technical handoff and equivalent rights. SQLite balances are isolated symbolic benchmarks.",
            },
            "public_keys": public,
            "journal": journal,
            "terminal_accounts": balances,
            "detached_checkpoint": checkpoint,
            "functional_controls": {
                "duplicate_refused": True,
                "concurrent_writer_excluded": True,
                "wrong_role_and_debit_refused": True,
                "mid_transaction_rollback": True,
                "cold_read_only_integrity_check": True,
                "substituted_checkpoint_rejected": False,
            },
            "metrics": {
                "sqlite_version": sqlite3.sqlite_version,
                "python": platform.python_version(),
                "database_bytes": dbpath.stat().st_size,
            },
        }
        pin = sha(encode(checkpoint))
        t = time.monotonic_ns()
        readback(output, pin, expected_technical)
        stage_times["fresh_signed_export_readback_ns"] = time.monotonic_ns() - t
        try:
            readback(output, "0" * 64, expected_technical)
        except ValueError as e:
            require(
                "substituted detached" in str(e),
                "unexpected ordinary cold-check failure",
            )
        else:
            raise ValueError("alternate ordinary checkpoint accepted")
        mutated = copy.deepcopy(output)
        mutated["journal"][0]["body"]["purpose"] += " altered"
        try:
            readback(mutated, pin, expected_technical)
        except (ValueError, subprocess.CalledProcessError):
            pass
        else:
            raise ValueError("modified signed ordinary history accepted")
        output["functional_controls"].update(
            substituted_checkpoint_rejected=True,
            modified_authorized_history_rejected=True,
        )
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    output["metrics"].update(
        stage_times,
        elapsed_ns=time.monotonic_ns() - wall,
        process_cpu_ns=time.process_time_ns() - cpu,
        child_cpu_seconds=round(
            after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, 6
        ),
        main_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    v = p.add_subparsers(dest="action", required=True)
    a = v.add_parser("run")
    a.add_argument("--terms", type=Path, default=HERE / "terms.json")
    a.add_argument("--technical", type=Path, required=True)
    a.add_argument("--technical-sha256", required=True)
    a.add_argument("--out", type=Path, required=True)
    c = v.add_parser("verify")
    c.add_argument("--record", type=Path, required=True)
    c.add_argument("--checkpoint-sha256", required=True)
    c.add_argument("--technical-sha256", required=True)
    args = p.parse_args()
    if args.action == "verify":
        print(
            json.dumps(
                readback(
                    load(args.record), args.checkpoint_sha256, args.technical_sha256
                ),
                sort_keys=True,
                indent=2,
            )
        )
        return
    result = run(load(args.terms), args.technical, args.technical_sha256)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as f:
        f.write(encode(result))
    print(
        json.dumps(
            {
                "record_sha256": sha(encode(result)),
                "detached_checkpoint_sha256": sha(
                    encode(result["detached_checkpoint"])
                ),
                "metrics": result["metrics"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
