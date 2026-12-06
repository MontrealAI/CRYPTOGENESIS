"""Durable local verification queue with idempotent terminal receipts."""

from argparse import ArgumentParser
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import stat

from cryptogenesis.codec import canonical, loads

from .engine import ContractError, evaluate, mission_id, read_document, receipt, render


MAX_PENDING = 4096
MAX_BATCH = 256
MAX_MISSION_BYTES = 64 * 1024


def open_queue(path):
    """Open a database in an operator-controlled directory with a short lock timeout."""
    path = Path(path)
    try:
        created = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ContractError("queue needs a regular local database")
    else:
        os.close(created)
    db = sqlite3.connect(path, timeout=3)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS missions (
                sequence INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
                mission BLOB NOT NULL, evidence BLOB NOT NULL, outcome BLOB)""")
            db.execute("CREATE INDEX IF NOT EXISTS pending_missions ON missions(sequence) WHERE outcome IS NULL")
    except BaseException:
        db.close()
        raise
    return db


def enqueue(db, jobs):
    """Commit a bounded batch or leave the queue unchanged."""
    if not 1 <= len(jobs) <= MAX_BATCH:
        raise ContractError("queue admission requires a bounded nonempty batch")
    rows = []
    for mission, evidence in jobs:
        mission_id(mission)
        if mission["claim"]["kind"] != "escrow-reconciliation":
            raise ContractError("queue accepts self-contained escrow checks")
        contract, proof = canonical(mission), canonical(evidence)
        if len(contract) + len(proof) > MAX_MISSION_BYTES:
            raise ContractError("queued mission exceeds its byte budget")
        rows.append((mission["id"], contract, proof))

    inserted = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        pending = db.execute("SELECT count(*) FROM missions WHERE outcome IS NULL").fetchone()[0]
        for name, contract, proof in rows:
            old = db.execute("SELECT mission,evidence FROM missions WHERE name=?", (name,)).fetchone()
            if old is not None:
                if old != (contract, proof):
                    raise ContractError("mission ID already binds different inputs")
                continue
            if pending + inserted >= MAX_PENDING:
                raise ContractError("pending queue is full")
            db.execute("INSERT INTO missions(name,mission,evidence) VALUES (?,?,?)", (name, contract, proof))
            inserted += 1
    return inserted


def run_batch(db, limit=MAX_BATCH):
    """Process one bounded batch. An interrupted or repeated attempt can be retried."""
    results = [(canonical(check(mission, evidence)), sequence) for sequence, mission, evidence in pending(db, limit)]
    return complete(db, results)


def pending(db, limit):
    if type(limit) is not int or not 1 <= limit <= MAX_BATCH:
        raise ContractError("invalid worker batch size")
    selected = db.execute("SELECT sequence, mission, evidence FROM missions WHERE outcome IS NULL "
                          "ORDER BY sequence LIMIT ?", (limit,)).fetchall()
    return [(sequence, loads(contract), loads(evidence)) for sequence, contract, evidence in selected]


def check(mission, evidence):
    try:
        return evaluate(mission, evidence)
    except ContractError:
        return receipt(mission_id(mission), "exact-escrow-v1", "ABSTAIN", "INVALID_CONTRACT", None, None)


def complete(db, results):
    with db:
        # Multiple workers may evaluate the same job. Only the first commit persists its receipt.
        return db.executemany("UPDATE missions SET outcome=? WHERE sequence=? AND outcome IS NULL", results).rowcount


def result(db, name):
    row = db.execute("SELECT outcome FROM missions WHERE name=?", (name,)).fetchone()
    if row is None:
        raise ContractError("unknown queued mission")
    return None if row[0] is None else loads(row[0])


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    submit = commands.add_parser("add")
    submit.add_argument("mission", type=Path)
    submit.add_argument("evidence", type=Path)
    worker = commands.add_parser("run")
    worker.add_argument("--limit", type=int, default=MAX_BATCH)
    report = commands.add_parser("result")
    report.add_argument("name")
    args = parser.parse_args(argv)
    try:
        with closing(open_queue(args.database)) as db:
            if args.command == "add":
                output = {"admitted": enqueue(db, [(read_document(args.mission), read_document(args.evidence))])}
            elif args.command == "run":
                output = {"completed": run_batch(db, args.limit)}
            else:
                output = result(db, args.name)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(render(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
