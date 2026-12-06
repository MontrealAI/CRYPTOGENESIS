"""Restart an advisory queue without access to the validator or wallet keys."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
import fcntl
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from zipfile import ZipFile

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import write_json
from cryptogenesis.wallet_storage import private_directory, regular_fd
from qualification import engine_queue
from qualification.native_history import NativeHistory, seal_reader

ARCHIVE_SHA256 = "f374a40ae311d79de8eb3309541bd0a1f123856629cfa62903b448b813adbe44"
ARCHIVE_BYTES = 1471648
PRODUCT = "ALPHA_GENESIS_HARNESS_0.3.0"
LIMIT = 4 * 1024 * 1024
INPUTS = ("plan.json", "primary.json", "altered.json", "successor.json", "genesis.json",
          "transfer-index.json", "seals/00000001.json", "seals/00000002.json", "seals/00000003.json")


def ensure(condition, why):
    if not condition:
        raise ValueError(why)


def checksum(body):
    return sha256(body).hexdigest()


def bounded(path, size):
    return read_bounded(Path(path), size)


def pins_at(path):
    pins = loads(bounded(path, 4096))
    ensure(type(pins) is dict and set(pins) == {"chain_id", "height", "tip", "root"}, "expected exact public checkpoint pins")
    return pins


@contextmanager
def review_package(archive, output):
    body = bounded(archive, ARCHIVE_BYTES)
    ensure(len(body) == ARCHIVE_BYTES and checksum(body) == ARCHIVE_SHA256, "published HARNESS archive differs")
    with ZipFile(BytesIO(body)) as zipped:
        zipped.extractall(output)
    yield output / PRODUCT


@contextmanager
def snapshot(source):
    """Review only the nine named, bounded objects copied for this request."""
    with TemporaryDirectory(prefix="sovereign-queue-intake-") as directory:
        root = Path(directory)
        genesis_dir = root / "seals"
        genesis_dir.mkdir()
        manifest = {}
        for name in INPUTS:
            body = bounded(source / name, LIMIT if name.startswith("seals/") else 131072)
            (root / name).write_bytes(body)
            manifest[name] = {"sha256": checksum(body), "bytes": len(body)}
        yield root, manifest


def funded_snapshot(root, pins):
    ensure(pins["height"] == 3, "queue requires the three-commission funded checkpoint")
    plan = loads(bounded(root / "plan.json", 131072))
    expected = engine_queue.PLAN | {"driver_sha256": engine_queue.file_hash(engine_queue.__file__),
                                   "public_policy_sha256": engine_queue.dispatch.POLICY_SHA256}
    ensure(plan == expected, "signed queue plan or prescribed driver differs")
    history = NativeHistory(loads(bounded(root / "genesis.json", 131072)), pins["chain_id"], seal_reader(root / "seals"))
    ledger, _ = history.advance(pins["height"], pins["tip"])
    ensure(engine_queue.heads(ledger) == pins, "funded native checkpoint differs")
    jobs = ledger.state["compute"]["jobs"]
    ensure(set(jobs) == set(engine_queue.LABELS), "certified funding has the wrong Job set")
    for name, queue in engine_queue.workloads().items():
        item = jobs[name]
        spec = digest("engine-queue-spec-v1", {"plan": plan, "job": name, "queue": queue})
        ensure((item["status"], item["escrow"], item["spec"], item["sponsor"], item["worker"], item["reviewer"], item["arbiter"]) ==
               ("open", plan["job_amounts"][name], spec, engine_queue.SPONSOR, engine_queue.WORKER,
                engine_queue.REVIEWER, engine_queue.ARBITER), f"wrong escrow, scope or authority for {name}")
    return {name: item["escrow"] for name, item in sorted(jobs.items())}


class Journal:
    """A single review campaign, with atomic state updates and an OS-released worker lock."""

    def __init__(self, root):
        self.root = private_directory(root, "review journal requires a private local directory")
        self.path = self.root / "review.sqlite3"

    @contextmanager
    def connection(self):
        descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        os.close(descriptor)
        checked = regular_fd(self.path, private=True)
        os.close(checked)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("""CREATE TABLE IF NOT EXISTS queue (
                slot INTEGER PRIMARY KEY CHECK (slot = 1),
                request BLOB NOT NULL, report BLOB, observed BLOB)""")
            yield db

    @contextmanager
    def active(self):
        path = self.root / "worker.lock"
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(descriptor)

    def row(self, db):
        entry = db.execute("SELECT request,report,observed FROM queue WHERE slot=1").fetchone()
        ensure(entry is not None, "queue has no funded request")
        return tuple(None if item is None else loads(item) for item in entry)

    def status(self):
        with self.connection() as db:
            request, report, observed = self.row(db)
        return {"id": request["id"], "phase": "observed" if observed else "reviewed" if report else "queued",
                "report_sha256": checksum(canonical(report)) if report else None,
                "observed_checkpoint": observed["pins"] if observed else None,
                "authority": "read-only advisory"}

    def intake(self, source, checkpoint):
        with snapshot(source) as (folder, manifest):
            amounts = funded_snapshot(folder, checkpoint)
        body = {"funded": checkpoint, "inputs": manifest, "escrow_test": amounts, "harness_sha256": ARCHIVE_SHA256}
        request = body | {"id": checksum(canonical(body))}
        with self.active(), self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO queue(slot,request) VALUES(1,?)", (canonical(request),))
            ensure(self.row(db)[0] == request, "different public input cannot replace the funded request")
        return self.status()

    def work(self, source, harness):
        with self.active(), snapshot(source) as (folder, manifest):
            with self.connection() as db:
                request, saved, _ = self.row(db)
            ensure(request["inputs"] == manifest, "held input did not match the funded intake")
            if saved is not None:
                return saved | {"recovered_without_review": True}
            wall, cpu = perf_counter_ns(), process_time_ns()
            print(json.dumps({"event": "review-start", "request_id": request["id"]}), flush=True)
            with review_package(harness, folder) as harness_dir:
                actual = engine_queue.review(folder, harness_dir)
            report = {"request_id": request["id"], "results": actual["results"],
                      "retained_fresh_checks": actual["retained"]["verification_calls"],
                      "ordinary_fresh_checks": actual["ordinary"]["successor_calls"], "transfer": actual["transfer"],
                      "wall_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu,
                      "authority": "advisory only; no signing or submission"}
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                again, prior, seen = self.row(db)
                ensure(again == request and prior is None and seen is None, "queue changed while reviewing")
                db.execute("UPDATE queue SET report=? WHERE slot=1", (canonical(report),))
        return report | {"recovered_without_review": False}

    def publish(self, output):
        with self.connection() as db:
            _, report, _ = self.row(db)
        ensure(report is not None, "review advisory is not available")
        try:
            write_json(output, report)
        except FileExistsError:
            ensure(bounded(output, 131072) == canonical(report) + b"\n", "advisory output already contains different bytes")
        return {"request_id": report["request_id"], "public_sha256": checksum(canonical(report) + b"\n"),
                "authority": report["authority"]}

    def reconcile(self, source, checkpoint, harness):
        with self.active(), snapshot(source) as (folder, manifest):
            with self.connection() as db:
                request, report, observed = self.row(db)
            ensure(report is not None and request["inputs"] == manifest, "observation requires the locally reviewed input")
            if observed is not None:
                ensure(observed["pins"] == checkpoint, "journal refuses a stale or conflicting terminal checkpoint")
                return observed | {"already_observed": True}
            ensure(checkpoint["height"] == 14 and checkpoint["chain_id"] == request["funded"]["chain_id"],
                   "observation requires the certified terminal checkpoint on the funded chain")
            ensure(pins_at(source / "funded-checkpoint.json") == request["funded"], "terminal history references different funding")
            provenance = loads(bounded(source / "review.json", 131072))
            ensure(provenance["results"] == report["results"], "terminal review results differ from durable advisory")
            with review_package(harness, folder) as harness_dir:
                external_pins = folder / "trusted-terminal-pins.json"
                write_json(external_pins, checkpoint)
                verified = engine_queue.verify(source, harness_dir, external_pins)
            ensure(verified["funded_checkpoint"] == request["funded"] and verified["pins"] == checkpoint,
                   "certified reconciliation differs from trusted checkpoints")
            observation = {"request_id": request["id"], "pins": checkpoint,
                           "paid_test": verified["settled_test"], "refunded_test": verified["refunded_test"],
                           "unresolved_escrow_test": verified["unresolved_escrow_test"],
                           "native_account_deltas_test": verified["balance_deltas_test"],
                           "authority": "read-only; observed separate native action"}
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                ensure(self.row(db) == (request, report, None), "queue changed before acknowledgment")
                db.execute("UPDATE queue SET observed=? WHERE slot=1", (canonical(observation),))
        return observation | {"already_observed": False}


def main():
    options = ArgumentParser(description=__doc__)
    options.add_argument("journal", type=Path)
    commands = options.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    for name in ("intake", "work", "reconcile"):
        parser = commands.add_parser(name)
        parser.add_argument("source", type=Path)
        if name != "work":
            parser.add_argument("pins", type=Path)
        if name != "intake":
            parser.add_argument("harness", type=Path)
    commands.add_parser("publish").add_argument("output", type=Path)
    args = options.parse_args()
    journal = Journal(args.journal)
    try:
        if args.command == "status":
            result = journal.status()
        elif args.command == "intake":
            result = journal.intake(args.source, pins_at(args.pins))
        elif args.command == "work":
            result = journal.work(args.source, args.harness)
        elif args.command == "publish":
            result = journal.publish(args.output)
        else:
            result = journal.reconcile(args.source, pins_at(args.pins), args.harness)
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        options.exit(1, f"queue refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
