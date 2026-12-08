"""Signed handoff of a read-only, keyless native TEST checkpoint verification task."""

from argparse import ArgumentParser
from contextlib import closing
from dataclasses import dataclass, replace
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.custody import _commitment
from cryptogenesis.history import _check_no_role_overlap
from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import sync_directory

from .native_history import seal_reader
from .proof_components import anchor, load
from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger


CONFIG = "sovereign.operational-task.v1"
EVENT = "sovereign.operational-task-event.v1"
CAPABILITY = "verify-native-test-checkpoint"
MAX_EVENTS = 256
MAX_LEASE = 3600
MAX_WORKERS = 32
CLOCK_WINDOW = 60


def checkpoint_pin(checkpoint):
    _object(checkpoint, {"chain_id", "height", "tip", "state_root"}, "task checkpoint")
    _integer(checkpoint["height"], 1, label="task checkpoint height")
    for name in ("chain_id", "tip", "state_root"):
        _commitment(checkpoint[name], name)
    return checkpoint


def message(statement):
    return b"SOVEREIGN/operational-task-event/v1\x00" + canonical(statement)


def event_id(statement):
    return digest(EVENT, statement)


@dataclass(frozen=True)
class State:
    head: str
    revision: int = 0
    issued_at: int = 0
    worker: str | None = None
    lease: str | None = None
    expires_at: int = 0
    heartbeat_at: int | None = None
    result: str | None = None

    def status(self, at_unix):
        if self.result is not None:
            return "complete"
        if self.lease is None:
            return "waiting"
        return "assigned" if at_unix < self.expires_at else "expired"


class Task:
    def __init__(self, config, pin):
        self.config = _object(config, {"schema", "task", "checkpoint", "capability", "coordinators", "workers"},
                              "task configuration")
        self.pin = digest(CONFIG, config)
        if config["schema"] != CONFIG or self.pin != pin or config["capability"] != CAPABILITY:
            raise LedgerError("task differs from its independent configuration pin or supported capability")
        _identifier(config["task"], "task identity")
        checkpoint_pin(config["checkpoint"])
        self.crypto = OpenSSLCrypto()
        self.keys = set()
        self.coordinators = self._roles(config["coordinators"], 4, 4, "coordinators")
        self.workers = self._roles(config["workers"], 1, MAX_WORKERS, "workers")
        if self.coordinators.keys() & self.workers.keys():
            raise LedgerError("task workers and coordinators must be distinct roles")

    def _roles(self, raw, lower, upper, label):
        roles = _object(raw, label=label)
        if not lower <= len(roles) <= upper:
            raise LedgerError(f"invalid number of task {label}")
        for name, keys in roles.items():
            _identifier(name, "task role")
            _object(keys, set(PQ_ONLY_ALGORITHMS), "role signature keys")
            for algorithm, public in keys.items():
                if (type(public) is not str or public in self.keys
                        or not self.crypto.validate_public_key(algorithm, public)):
                    raise LedgerError("task roles require distinct valid public keys in both families")
                self.keys.add(public)
        return roles

    def _verify(self, roles, signatures, statement, *, minimum):
        _object(signatures, label="task signature approvals")
        if len(signatures) < minimum or not signatures.keys() <= roles.keys():
            raise LedgerError("task event lacks the enrolled approval threshold")
        transcript = message(statement)
        for role, pair in signatures.items():
            _object(pair, set(PQ_ONLY_ALGORITHMS), "task dual-family signatures")
            for algorithm, signature in pair.items():
                if not self.crypto.verify(algorithm, roles[role][algorithm], signature, transcript):
                    raise LedgerError("task event signature verification failed")

    def transition(self, state, event, at_unix):
        _object(event, {"statement", "approvals"}, "task event")
        statement = _object(event["statement"], {"schema", "task_pin", "previous", "issued_at", "action", "payload"},
                            "task statement")
        if (statement["schema"] != EVENT or statement["task_pin"] != self.pin
                or statement["previous"] != state.head or state.result is not None
                or state.revision >= MAX_EVENTS):
            raise LedgerError("task event cannot extend the current journal head")
        now = _integer(at_unix, state.issued_at, label="task clock")
        issued = _integer(statement["issued_at"], max(state.issued_at, now - CLOCK_WINDOW), now,
                          "task issuance time")
        head = event_id(statement)
        state = replace(state, head=head, revision=state.revision + 1, issued_at=issued)
        action, payload = statement["action"], statement["payload"]
        if action == "assign":
            _object(payload, {"worker", "expires_at"}, "task assignment")
            worker = _identifier(payload["worker"], "assigned worker")
            if worker not in self.workers:
                raise LedgerError("task assignment requires an enrolled worker")
            expires = _integer(payload["expires_at"], now + 1, issued + MAX_LEASE, "lease expiration")
            self._verify(self.coordinators, event["approvals"], statement, minimum=3)
            return replace(state, worker=worker, lease=head, expires_at=expires, heartbeat_at=None)
        if action == "revoke":
            _object(payload, {"lease"}, "task revocation")
            if state.lease is None or payload["lease"] != state.lease:
                raise LedgerError("task revocation requires the current lease")
            self._verify(self.coordinators, event["approvals"], statement, minimum=3)
            return replace(state, worker=None, lease=None, expires_at=0, heartbeat_at=None)
        if action not in ("heartbeat", "complete"):
            raise LedgerError("unknown task action")
        fields = {"lease", "result"} if action == "complete" else {"lease"}
        _object(payload, fields, "worker submission")
        if state.lease is None or payload["lease"] != state.lease or now >= state.expires_at:
            raise LedgerError("worker submission requires the current unexpired lease")
        self._verify({state.worker: self.workers[state.worker]}, event["approvals"], statement, minimum=1)
        if action == "complete":
            return replace(state, result=_commitment(payload["result"], "task result"))
        return replace(state, heartbeat_at=issued)

    def verify_archive(self, archive, *, additional_reserved_keys=(), checkpoint=None, predecessor=None):
        """Verify exact certified TEST state without any native signing key."""
        founding = self.config["checkpoint"]
        checkpoint = founding if checkpoint is None else checkpoint_pin(checkpoint)
        pins = {founding["height"]: founding}
        for pin in (checkpoint,) if predecessor is None else (checkpoint, checkpoint_pin(predecessor)):
            if pin["chain_id"] != founding["chain_id"] or not founding["height"] <= pin["height"] <= checkpoint["height"]:
                raise LedgerError("task checkpoints must belong to the enrolled TEST history")
            if pin["height"] in pins and pins[pin["height"]] != pin:
                raise LedgerError("task history pins disagree at the same height")
            pins[pin["height"]] = pin
        genesis = _object(read_json(archive / "genesis.json"), label="native genesis")
        asset = _object(genesis.get("native_asset"), label="native TEST asset")
        if asset.get("symbol") != "TEST" or "financial_authority" in genesis:
            raise LedgerError("task verification only accepts valueless native TEST histories")
        seals = archive / "seals"
        flat = seal_reader(seals)
        parent = StandardNativeLedger(genesis, StandardCrypto())
        if parent.chain_id != checkpoint["chain_id"]:
            raise LedgerError("archive genesis differs from the independently pinned TEST chain")
        reserved_keys = self.keys.union(additional_reserved_keys)
        _check_no_role_overlap(parent.state, reserved_keys)
        for height in range(1, checkpoint["height"] + 1):
            directory = seals / f"{height:08d}"
            seal = load(directory, "seal", anchor(parent))["seal"] if directory.is_dir() else flat(height)
            parent = verify_certified(parent, seal)
            _check_no_role_overlap(parent.state, reserved_keys)
            if (pin := pins.get(height)) is not None and (parent.tip, parent.state_commitment()) != (
                    pin["tip"], pin["state_root"]):
                raise LedgerError("archive does not match the task's exact certified checkpoint")
        receipt = {"schema": "sovereign.operational-test-verification.v1",
                   "task_pin": self.pin, "checkpoint": checkpoint}
        return {**receipt, "result": digest(receipt["schema"], receipt)}


def initialize(path):
    with TemporaryDirectory(dir=path.parent, prefix="task-journal-") as root:
        staged = Path(root) / "journal.db"
        staged.touch(mode=0o600)
        with closing(database(staged, write=True)) as db, db:
            db.execute("CREATE TABLE events (revision INTEGER PRIMARY KEY, body BLOB NOT NULL)")
        os.link(staged, path)
        sync_directory(path.parent)


def database(path, *, write=False):
    if path.is_symlink() or not path.is_file():
        raise LedgerError("task journal must be an initialized regular database")
    db = sqlite3.connect(path.absolute().as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True,
                         timeout=5)
    db.execute("PRAGMA trusted_schema=OFF")
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES + 32_768)
    return db


def replay(db, task, floor):
    state = State(task.pin)
    found = state.head == floor
    for revision, raw in db.execute("SELECT revision, body FROM events ORDER BY revision"):
        if revision != state.revision + 1:
            raise LedgerError("task journal contains an invalid revision")
        event = _object(loads(raw), {"statement", "approvals"}, "retained task event")
        statement = _object(event["statement"], label="retained task statement")
        state = task.transition(state, event, statement.get("issued_at"))
        found |= state.head == floor
    if not found:
        raise LedgerError("task journal does not contain the independently retained head")
    return state


def submit(db, task, floor, event, archive, *, at_unix=None):
    _object(event, {"statement", "approvals"}, "task event")
    statement = _object(event["statement"], label="task statement")
    result = None
    if statement.get("action") == "complete":
        if archive is None:
            raise LedgerError("task completion requires the independently readable native archive")
        # Check the worker before doing expensive archive verification outside the write lock.
        preflight = replay(db, task, floor)
        task.transition(preflight, event, int(time()) if at_unix is None else at_unix)
        result = task.verify_archive(archive)["result"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        state = replay(db, task, floor)
        now = int(time()) if at_unix is None else at_unix
        next_state = task.transition(state, event, now)
        if next_state.result != result:
            raise LedgerError("completion does not bind the independently verified result")
        db.execute("INSERT INTO events VALUES (?, ?)", (next_state.revision, canonical(event)))
    return next_state, now


def snapshot(source, destination, task, floor):
    """Publish a consistent local backup after authenticating the copied task history."""
    with TemporaryDirectory(dir=destination.parent, prefix="task-backup-") as root:
        staged = Path(root) / "journal.db"
        staged.touch(mode=0o600)
        with closing(database(staged, write=True)) as target:
            source.backup(target)
            state = replay(target, task, floor)
        with staged.open("rb") as stream:
            os.fsync(stream.fileno())
        os.link(staged, destination)
        sync_directory(destination.parent)
    return state


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--config-pin", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--journal", required=True, type=Path)
    for name in ("status", "submit", "snapshot"):
        command = commands.add_parser(name)
        command.add_argument("--journal", required=True, type=Path)
        command.add_argument("--floor", required=True, help="independently retained task journal head")
        if name == "snapshot":
            command.add_argument("--output", required=True, type=Path)
        if name == "submit":
            command.add_argument("--event", required=True, type=Path)
            command.add_argument("--archive", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("--archive", required=True, type=Path)
    transcript = commands.add_parser("transcript")
    transcript.add_argument("--statement", required=True, type=Path)
    transcript.add_argument("--output", required=True, type=Path)

    args = parser.parse_args(argv)
    try:
        task = Task(read_json(args.config), args.config_pin)
        if args.command == "transcript":
            statement = read_json(args.statement)
            if _object(statement, label="task statement").get("task_pin") != task.pin or statement.get("schema") != EVENT:
                raise LedgerError("statement is outside the configured task")
            with args.output.open("xb") as stream:
                stream.write(message(statement))
            return
        if args.command == "verify":
            result = task.verify_archive(args.archive)
        else:
            if args.command == "init":
                initialize(args.journal)
                state, now = State(task.pin), int(time())
            else:
                with closing(database(args.journal, write=args.command == "submit")) as db:
                    if args.command == "submit":
                        state, now = submit(db, task, args.floor, read_json(args.event), args.archive)
                    else:
                        state = (snapshot(db, args.output, task, args.floor) if args.command == "snapshot"
                                 else replay(db, task, args.floor))
                        now = _integer(int(time()), state.issued_at, label="coordinator clock")
            result = {**vars(state), "status": state.status(now), "task_pin": task.pin,
                      "task": task.config["task"], "capability": CAPABILITY, "checkpoint": task.config["checkpoint"]}
        print(canonical(result).decode("ascii"))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"operational task refused: {error}\n")


if __name__ == "__main__":
    main()
