"""Durable queue for data-only assessments under the registered superiority contract."""

from argparse import ArgumentParser
from contextlib import closing
import json
from math import isfinite
import os
from pathlib import Path
import signal
import sqlite3
import stat
import sys
from threading import Event

from cryptogenesis import codec
from cryptogenesis.research_storage import HEX, read_bounded, sha256
from cryptogenesis.source_monitor import private_state

from . import readiness, storage


INPUTS = ("atlas", "storage", "geth", "native_prague")
SCHEMA = "sovereign.research-campaign.v1"
MANIFEST_LIMIT = 8192
MAX_WORK = 32


def identity():
    return {name: sha256(read_bounded(path, readiness.MAX_RECEIPT_BYTES)) for name, path in (
        ("contract", storage.CONTRACT), ("readiness", Path(readiness.__file__)),
        ("storage", Path(storage.__file__)),
    )}


def manifest(raw, pin):
    if type(pin) is not str or not HEX.fullmatch(pin) or sha256(raw) != pin or len(raw) > MANIFEST_LIMIT:
        raise ValueError("campaign requires its externally retained manifest digest")
    data = codec.loads(raw)
    if type(data) is not dict or data.keys() != {"schema", "evaluator", "receipts"} or data["schema"] != SCHEMA:
        raise ValueError("unrecognized campaign manifest")
    receipts = data["receipts"]
    if (type(receipts) is not dict or receipts.keys() != set(INPUTS) or
            any(type(value) is not str or not HEX.fullmatch(value) for value in receipts.values())):
        raise ValueError("campaign must name each required receipt digest")
    if data["evaluator"] != identity():
        raise ValueError("campaign evaluator or contract differs from the installed sources")
    return data


def checked_payloads(specification, payloads):
    for name, raw in zip(INPUTS, payloads, strict=True):
        if type(raw) is not bytes or not 0 < len(raw) <= readiness.MAX_RECEIPT_BYTES:
            raise ValueError("raw receipt exceeds the assessment budget")
        if sha256(raw) != specification["receipts"][name]:
            raise ValueError(f"{name} receipt differs from its registered digest")


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("ambiguous receipt fields")
    return result


def _nonfinite(_):
    raise ValueError("nonfinite receipt metric")


def _finite_number(raw):
    value = float(raw)
    if not isfinite(value):
        _nonfinite(raw)
    return value


def assessment(pin, specification, payloads):
    checked_payloads(specification, payloads)
    result = {"campaign": pin, "authority": "research evidence only", "evaluator": specification["evaluator"],
              "input_sha256": specification["receipts"], "operational_promotion": "ABSTAIN",
              "financial_promotion": "ABSTAIN"}
    try:
        receipts = [json.loads(raw, object_pairs_hook=_unique_fields, parse_constant=_nonfinite,
                               parse_float=_finite_number) for raw in payloads]
        verdict = readiness.evaluate(*receipts)
    except (ValueError, TypeError, KeyError, ArithmeticError, RecursionError):
        return result | {"status": "refused", "reason": "receipt verification failed"}
    return result | {"status": "assessed", "verdict": verdict}


def database(directory, *, initialize=False):
    root = private_state(directory)
    path = root / "campaigns.sqlite3"
    if initialize:
        os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NONBLOCK | os.O_NOFOLLOW, 0o600))
    for member in (path, root / "campaigns.sqlite3-journal"):
        try:
            info = member.lstat()
        except FileNotFoundError:
            if member == path:
                raise ValueError("initialize campaign state first") from None
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("campaign journal requires private regular local files")
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=rw", uri=True, timeout=5)
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, len(INPUTS) * readiness.MAX_RECEIPT_BYTES + 65536)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=EXTRA")
        if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise ValueError("campaign journal requires durable rollback recovery")
        if initialize:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone() == (0,):
                    db.execute("CREATE TABLE settings (singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
                               "paused INTEGER NOT NULL CHECK(paused IN (0,1)))")
                    db.execute("INSERT INTO settings VALUES (1,0)")
                    db.execute("CREATE TABLE campaigns (seq INTEGER PRIMARY KEY, pin TEXT NOT NULL UNIQUE, "
                               "state TEXT NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','assessed','refused','cancelled')), "
                               "manifest BLOB NOT NULL, atlas BLOB NOT NULL, storage BLOB NOT NULL, geth BLOB NOT NULL, "
                               "native_prague BLOB NOT NULL, result BLOB)")
                    db.execute("CREATE INDEX pending_campaigns ON campaigns(seq) WHERE state='queued'")
                    db.execute("PRAGMA user_version=1")
        if db.execute("PRAGMA user_version").fetchone() != (1,):
            raise ValueError("unknown campaign journal version")
    except BaseException:
        db.close()
        raise
    return db


def submit(db, pin, raw, payloads):
    checked_payloads(manifest(raw, pin), payloads)
    with db:
        db.execute("INSERT INTO campaigns(pin,manifest,atlas,storage,geth,native_prague) VALUES(?,?,?,?,?,?) "
                   "ON CONFLICT(pin) DO NOTHING", (pin, raw, *payloads))
        row = db.execute("SELECT manifest,atlas,storage,geth,native_prague,state FROM campaigns WHERE pin=?",
                         (pin,)).fetchone()
        if row[:-1] != (raw, *payloads):
            raise ValueError("existing campaign content disagrees with its registered identity")
    return {"campaign": pin, "status": row[-1]}


def work(db):
    # The existing evaluator performs bounded in-process computation. Holding one local
    # transaction avoids leases, interrupted claims and clocks in the correctness path.
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT paused FROM settings WHERE singleton=1").fetchone() == (1,):
            return None
        row = db.execute("SELECT pin,manifest,atlas,storage,geth,native_prague FROM campaigns "
                         "WHERE state='queued' ORDER BY seq LIMIT 1").fetchone()
        if row is None:
            return None
        pin, raw, *payloads = row
        result = assessment(pin, manifest(raw, pin), payloads)
        db.execute("UPDATE campaigns SET state=?,result=? WHERE pin=?", (result["status"], codec.canonical(result), pin))
        return result


def inspect(db, pin, *, verify=False):
    row = db.execute("SELECT manifest,atlas,storage,geth,native_prague,state,result FROM campaigns WHERE pin=?",
                     (pin,)).fetchone()
    if row is None:
        raise ValueError("unknown campaign")
    raw, *payloads, state, result = row
    if state in ("queued", "cancelled"):
        if verify:
            raise ValueError("campaign has no completed assessment")
        return {"campaign": pin, "status": state}
    if verify and result != codec.canonical(assessment(pin, manifest(raw, pin), payloads)):
        raise ValueError("stored assessment differs from replay")
    return codec.loads(result)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "identity", "pause", "resume"):
        commands.add_parser(name)
    enqueue = commands.add_parser("submit")
    enqueue.add_argument("manifest", type=Path)
    enqueue.add_argument("pin")
    for name in INPUTS:
        enqueue.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    for name in ("status", "verify", "cancel"):
        commands.add_parser(name).add_argument("pin")
    commands.add_parser("work").add_argument("--max-jobs", type=int, choices=range(1, MAX_WORK + 1), default=1)
    commands.add_parser("serve").add_argument("--poll-seconds", type=int, choices=range(1, 61), default=2)
    args = parser.parse_args()
    action = args.command
    try:
        if action == "identity":
            result = identity()
        else:
            with closing(database(args.state, initialize=action == "init")) as db:
                if action == "serve":
                    stop = Event()
                    for alarm in (signal.SIGINT, signal.SIGTERM):
                        signal.signal(alarm, lambda *_: stop.set())
                    print("research campaign worker ready", file=sys.stderr, flush=True)
                    while not stop.is_set():
                        completed = work(db)
                        if completed is None:
                            stop.wait(args.poll_seconds)
                        else:
                            print(json.dumps(completed, sort_keys=True), flush=True)
                    return
                if action == "submit":
                    raw = read_bounded(args.manifest, MANIFEST_LIMIT)
                    paths = (getattr(args, name) for name in INPUTS)
                    result = submit(db, args.pin, raw, tuple(read_bounded(path, readiness.MAX_RECEIPT_BYTES) for path in paths))
                elif action == "work":
                    result = []
                    for _ in range(args.max_jobs):
                        completed = work(db)
                        if completed is None:
                            break
                        result.append(completed)
                elif action in ("status", "verify"):
                    result = inspect(db, args.pin, verify=action == "verify")
                elif action == "cancel":
                    with db:
                        db.execute("UPDATE campaigns SET state='cancelled' WHERE pin=? AND state='queued'", (args.pin,))
                        result = inspect(db, args.pin)
                elif action in ("pause", "resume"):
                    with db:
                        db.execute("UPDATE settings SET paused=? WHERE singleton=1", (int(action == "pause"),))
                    result = {"paused": action == "pause"}
                else:
                    result = {"schema_version": 1, "authority": "research evidence only"}
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"campaign service refused: {error}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
