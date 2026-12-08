"""Quorum-certified control of keyless native TEST verification and backup."""

from contextlib import closing
from dataclasses import dataclass, replace
from ipaddress import ip_address
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import time
from urllib.parse import urlsplit

from cryptogenesis.codec import MAX_INT, canonical, digest, loads
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from cryptogenesis.peer_tls import Endpoint
from cryptogenesis.validator_status import component_reader
from cryptogenesis.wallet import read_json, sign_message
from cryptogenesis.wallet_storage import sync_directory

from . import operational_tasks as tasks
from . import testnet_history_ops as native_ops
from .native_history import seal_reader
from .unified_network import StandardCrypto


CONFIG = "sovereign.operational-control.v1"
ENTRY = "sovereign.operational-control-entry.v1"
CATALOG_LIFETIME = 24 * 3600
CLOCK_WINDOW = 60
MAX_ENTRIES = 48
MAX_BUNDLE = 8 * 1024 * 1024
CHECKPOINT = "sovereign.operational-control-checkpoint.v1"
BACKUP_RESULT = "sovereign.operational-test-backup.v1"
SERVICE_KINDS = {"journal", "validator", "domain", "observer", "operator", "mirror", "capability"}


def transcript(statement, purpose):
    if purpose not in ("current", "incoming", "worker", "worker-possession"):
        raise LedgerError("unknown operational signature purpose")
    return b"SOVEREIGN/operational-control/v1/" + purpose.encode("ascii") + b"\x00" + canonical(statement)


def entry_id(statement):
    return digest(ENTRY, statement)


def journal_url(value):
    if type(value) is not str or not 1 <= len(value) <= 512 or not value.isascii():
        raise LedgerError("invalid journal URL")
    parsed = urlsplit(value)
    if (parsed.netloc != parsed.netloc.lower() or parsed.username is not None or parsed.password is not None
            or not parsed.hostname or parsed.query or parsed.fragment
            or not re.fullmatch(r"/[A-Za-z0-9._/-]+", parsed.path)
            or any(part in ("", ".", "..") for part in parsed.path[1:].split("/"))
            or parsed.port == 0):
        raise LedgerError("journal URL requires an exact uncredentialed file route")
    if parsed.scheme == "http":
        if not ip_address(parsed.hostname).is_loopback:
            raise LedgerError("cleartext journal distribution is limited to numeric loopback")
    elif parsed.scheme != "https":
        raise LedgerError("journal URL requires HTTPS or local TEST loopback")
    return value


def catalog(raw):
    records = _object(raw, label="service catalog")
    if len(records) > 48:
        raise LedgerError("service catalog exceeds the TEST record bound")
    for name, record in records.items():
        _identifier(name, "service identity")
        _object(record, {"kind", "domain", "locator"}, "service record")
        kind = record["kind"]
        if type(kind) is not str or kind not in SERVICE_KINDS:
            raise LedgerError("unknown advertised service kind")
        _identifier(record["domain"], "service domain")
        target = record["locator"]
        if kind == "validator":
            Endpoint(**_object(target, {"address", "port", "name", "pin"}, "validator locator"))
        elif kind == "journal":
            journal_url(target)
        elif type(target) is not str or not 1 <= len(target) <= 512 or not target.isascii():
            raise LedgerError("invalid advisory service locator")
    return records


@dataclass(frozen=True)
class View:
    head: str
    coordinators: dict
    workers: dict
    used_keys: frozenset
    active_workers: tuple
    revision: int = 0
    epoch: int = 0
    issued_at: int = 0
    catalog: dict | None = None
    catalog_until: int = 0
    worker: str | None = None
    lease: str | None = None
    lease_until: int = 0
    result: str | None = None
    checkpoint_revision: int = 0
    task_id: str | None = None
    task_checkpoint: dict | None = None
    previous_checkpoint: dict | None = None

    def discoveries(self, now):
        return self.catalog if self.catalog is not None and now < self.catalog_until else {}


class Control:
    def __init__(self, config, pin):
        _object(config, {"schema", "task", "domain", "lease_seconds"}, "operational control config")
        if config["schema"] != CONFIG or digest(CONFIG, config) != pin:
            raise LedgerError("operational control configuration differs from its retained pin")
        self.config = config
        self.pin = pin
        self.domain = _identifier(config["domain"], "control domain")
        self.lease_seconds = _integer(config["lease_seconds"], 10, 3600, "task lease duration")
        self.task = tasks.Task(config["task"], digest(tasks.CONFIG, config["task"]))
        self.crypto = StandardCrypto()
        self.initial = View(pin, self.task.coordinators, self.task.workers, frozenset(self.task.keys),
                            tuple(sorted(self.task.workers)))

    def proposal(self, view, action, payload, now):
        return {"schema": ENTRY, "control": self.pin, "previous": view.head, "revision": view.revision + 1,
                "epoch": view.epoch, "issued_at": now, "action": action, "payload": payload}

    def schedule(self, view, now):
        if view.result is not None or now < view.lease_until:
            return None
        workers = view.active_workers
        index = (workers.index(view.worker) + 1) % len(workers) if view.worker in workers else 0
        # Nearby pollers propose the same lease. A delayed recovery uses a later slot.
        slot = max(now - now % 5, view.issued_at, view.lease_until)
        return self.proposal(view, "assign", {"worker": workers[index]}, slot)

    def checkpoint(self, view):
        return self.task.config["checkpoint"] if view.task_checkpoint is None else view.task_checkpoint

    def projection(self, view):
        return digest(CHECKPOINT, {"control": self.pin, "head": view.head, "revision": view.revision,
                      "epoch": view.epoch, "issued_at": view.issued_at,
                      "coordinators": view.coordinators, "workers": view.workers,
                      "active_workers": list(view.active_workers), "catalog": view.catalog,
                      "catalog_until": view.catalog_until, "worker": view.worker, "lease": view.lease,
                      "lease_until": view.lease_until, "result": view.result,
                      "checkpoint_revision": view.checkpoint_revision,
                      "task": view.task_id, "task_checkpoint": self.checkpoint(view),
                      "previous_checkpoint": view.previous_checkpoint})

    def supervise(self, view, now, renew_before, lifetime):
        _integer(now, view.issued_at, label="control observation time")
        _integer(renew_before, 0, CATALOG_LIFETIME - 1, "catalog renewal window")
        _integer(lifetime, renew_before + 1, CATALOG_LIFETIME, "renewed catalog lifetime")
        if view.checkpoint_revision and view.catalog is not None and view.catalog_until <= now + renew_before:
            return self.proposal(view, "renew", {"valid_until": now + lifetime}, now)
        return self.schedule(view, now)

    def _incoming(self, view, roles):
        _object(roles, label="incoming coordinator policy")
        if len(roles) != 4 or roles.keys() & (view.workers.keys() | self.task.workers.keys()):
            raise LedgerError("incoming policy requires four coordinators distinct from workers")
        used = set(view.used_keys)
        for identity, keys in roles.items():
            _identifier(identity, "coordinator identity")
            _object(keys, set(PQ_ONLY_ALGORITHMS), "incoming dual-family keys")
            for algorithm, key in keys.items():
                if type(key) is not str or key in used or not self.crypto.validate_public_key(algorithm, key):
                    raise LedgerError("incoming key must be valid and unused in this control history")
                used.add(key)
        return frozenset(used)

    def _replace_workers(self, view, workers):
        _object(workers, label="replacement worker policy")
        if not 1 <= len(workers) <= tasks.MAX_WORKERS or workers.keys() & view.coordinators.keys():
            raise LedgerError("worker policy requires one to 32 identities distinct from coordinators")
        used = set(view.used_keys)
        for identity, keys in workers.items():
            _identifier(identity, "worker identity")
            _object(keys, set(PQ_ONLY_ALGORITHMS), "replacement worker dual-family keys")
            if keys == view.workers.get(identity):
                continue
            for algorithm, key in keys.items():
                if type(key) is not str or key in used or not self.crypto.validate_public_key(algorithm, key):
                    raise LedgerError("replacement worker keys must be valid and unused in this control history")
                used.add(key)
        active = tuple(sorted(workers))
        if workers == view.workers and active == view.active_workers:
            raise LedgerError("worker succession must change the authorized worker policy")
        successor = replace(view, workers=workers, active_workers=active, used_keys=frozenset(used))
        if view.lease is not None and workers.get(view.worker) != view.workers[view.worker]:
            successor = replace(successor, lease=None, lease_until=0)
        return successor

    def _catalog(self, view, payload, issued, now):
        until = _integer(payload["valid_until"], now + 1, issued + CATALOG_LIFETIME, "catalog expiration")
        return replace(view, catalog=catalog(payload["catalog"]), catalog_until=until)

    def preview(self, view, statement, now):
        _object(statement, {"schema", "control", "previous", "revision", "epoch", "issued_at", "action", "payload"},
                "operational control statement")
        action, payload = statement["action"], statement["payload"]
        limit = MAX_INT if view.checkpoint_revision else MAX_ENTRIES + (action == "checkpoint")
        revision = _integer(statement["revision"], 1, limit, "control revision")
        epoch = _integer(statement["epoch"], label="control epoch")
        if (statement["schema"], statement["control"], statement["previous"], revision, epoch) != (
                ENTRY, self.pin, view.head, view.revision + 1, view.epoch):
            raise LedgerError("statement must extend the current control revision and epoch")
        _integer(now, view.issued_at, label="control clock")
        issued = _integer(statement["issued_at"], max(view.issued_at, now - CLOCK_WINDOW), now, "control issuance")
        advanced = replace(view, head=entry_id(statement), revision=revision, issued_at=issued)
        if action == "checkpoint":
            _object(payload, {"projection"}, "journal checkpoint")
            if payload["projection"] != self.projection(view):
                raise LedgerError("journal checkpoint differs from the verified predecessor state")
            return replace(advanced, checkpoint_revision=revision)
        if action == "next-task":
            _object(payload, {"previous_result", "checkpoint"}, "next operational task")
            prior = self.checkpoint(view)
            target = tasks.checkpoint_pin(payload["checkpoint"])
            if (not view.checkpoint_revision or view.result is None or payload["previous_result"] != view.result
                    or target["chain_id"] != prior["chain_id"] or target["height"] <= prior["height"]):
                raise LedgerError("next task requires the last completion and a later checkpoint on the enrolled chain")
            return replace(advanced, task_id=advanced.head, task_checkpoint=target, previous_checkpoint=prior,
                           result=None, lease=None, lease_until=0)
        if action == "publish":
            _object(payload, {"catalog", "valid_until"}, "catalog publication")
            return self._catalog(advanced, payload, issued, now)
        if action == "renew":
            _object(payload, {"valid_until"}, "catalog renewal")
            if not view.checkpoint_revision or view.catalog is None:
                raise LedgerError("catalog renewal requires a checkpointed journal and a certified catalog")
            until = _integer(payload["valid_until"], max(now, view.catalog_until) + 1,
                             issued + CATALOG_LIFETIME, "renewed catalog expiration")
            return replace(advanced, catalog_until=until)
        if action == "rotate":
            _object(payload, {"coordinators", "workers", "catalog", "valid_until"}, "coordinator succession")
            used = self._incoming(view, payload["coordinators"])
            workers = payload["workers"]
            if (type(workers) is not list or not workers
                    or any(type(name) is not str or name not in view.workers for name in workers)
                    or workers != sorted(set(workers))):
                raise LedgerError("succession requires a canonical subset of authorized scoped workers")
            successor = self._catalog(advanced, payload, issued, now)
            return replace(successor, epoch=epoch + 1, coordinators=payload["coordinators"], used_keys=used,
                           active_workers=tuple(workers), lease=None, lease_until=0)
        if action == "replace-workers":
            _object(payload, {"workers"}, "worker succession")
            return self._replace_workers(advanced, payload["workers"])
        if action == "assign":
            _object(payload, {"worker"}, "worker assignment")
            expected = self.schedule(view, issued)
            if expected != statement or issued + self.lease_seconds <= now:
                raise LedgerError("assignment requires an expired lease, deterministic successor and live clock")
            return replace(advanced, worker=payload["worker"], lease=advanced.head,
                           lease_until=issued + self.lease_seconds)
        if action == "complete":
            _object(payload, {"lease", "result"}, "worker completion")
            if view.result is not None or view.lease is None or payload["lease"] != view.lease or now >= view.lease_until:
                raise LedgerError("completion requires the current unexpired lease")
            return replace(advanced, result=_commitment(payload["result"], "verified result"))
        raise LedgerError("unknown control action")

    def _verify(self, roles, approvals, statement, purpose, minimum):
        _object(approvals, label=f"{purpose} signatures")
        if len(approvals) < minimum or not approvals.keys() <= roles.keys():
            raise LedgerError(f"{purpose} signatures lack the authorized quorum")
        wire = transcript(statement, purpose)
        for name, signatures in approvals.items():
            _object(signatures, set(PQ_ONLY_ALGORITHMS), "dual-family control approval")
            if not all(self.crypto.verify(algorithm, roles[name][algorithm], signature, wire)
                       for algorithm, signature in signatures.items()):
                raise LedgerError(f"{purpose} signature verification failed")

    def _worker(self, view, advanced, statement, worker):
        if statement["action"] == "complete":
            self._verify({view.worker: view.workers[view.worker]}, worker, statement, "worker", 1)
        elif statement["action"] == "replace-workers":
            incoming = {identity: keys for identity, keys in advanced.workers.items()
                        if keys != view.workers.get(identity)}
            self._verify(incoming, worker, statement, "worker-possession", len(incoming))
        elif worker != {}:
            raise LedgerError("worker proofs apply only to completion or worker succession")

    def advance(self, view, entry, now):
        _object(entry, {"statement", "current", "incoming", "worker"}, "certified control entry")
        statement = entry["statement"]
        advanced = self.preview(view, statement, now)
        self._verify(view.coordinators, entry["current"], statement, "current", 3)
        if statement["action"] == "rotate":
            self._verify(advanced.coordinators, entry["incoming"], statement, "incoming", 3)
        elif entry["incoming"] != {}:
            raise LedgerError("incoming signatures apply only to coordinator succession")
        self._worker(view, advanced, statement, entry["worker"])
        return advanced

    def verify_archive(self, view, archive):
        pin = self.checkpoint(view)
        if view.task_id is not None and native_ops.load_pin(archive / "checkpoint.json") != native_ops.checkpoint_pin(pin):
            raise LedgerError("backup checkpoint differs from the assigned task")
        result = self.task.verify_archive(archive, additional_reserved_keys=view.used_keys, checkpoint=pin,
                                          predecessor=view.previous_checkpoint)
        if view.task_id is None:
            return result
        receipt = {"schema": BACKUP_RESULT, "control": self.pin, "task": view.task_id, "checkpoint": pin}
        return {**receipt, "result": digest(BACKUP_RESULT, receipt)}

    def execute_backup(self, view, archive, output, now):
        _integer(now, view.issued_at, label="control observation time")
        if view.task_id is None or view.result is not None or view.lease is None or now >= view.lease_until:
            raise LedgerError("native TEST backup requires a current unexpired assignment")
        self.task.verify_archive(archive, additional_reserved_keys=view.used_keys, checkpoint=view.task_checkpoint,
                                 predecessor=view.previous_checkpoint)
        genesis = read_json(archive / "genesis.json")
        seals = archive / "seals"
        pin = native_ops.checkpoint_pin(view.task_checkpoint)
        components, flat = component_reader(seals, pin["chain_id"]), seal_reader(seals)

        def source(height):
            return components(height) if (seals / f"{height:08d}").is_dir() else flat(height)

        backup = native_ops.backup(genesis, source, pin, output)
        return {**self.verify_archive(view, backup), "archive": backup.name}

    def prove_worker(self, view, statement, identity, keys, now, *, archive=None):
        advanced = self.preview(view, statement, now)
        public = {algorithm: key.public_key for algorithm, key in keys.items()}
        if statement["action"] == "replace-workers":
            if public != advanced.workers.get(identity) or public == view.workers.get(identity):
                raise LedgerError("wallet is not an incoming worker in this proposal")
            purpose = "worker-possession"
        elif statement["action"] == "complete":
            if identity != view.worker or public != view.workers[identity]:
                raise LedgerError("wallet does not match the currently assigned worker")
            if archive is None or self.verify_archive(view, archive)["result"] != advanced.result:
                raise LedgerError("worker completion requires the exact verified TEST archive")
            purpose = "worker"
        else:
            raise LedgerError("worker proofs apply only to completion or worker succession")
        return {identity: sign_message(self.crypto, keys, transcript(statement, purpose))}

    def reserve_vote(self, db, view, statement, worker, purpose, identity, keys, *, now=None, archive=None):
        def wall_clock():
            return int(time()) if now is None else now

        advanced = self.preview(view, statement, wall_clock())
        self._worker(view, advanced, statement, worker)
        if purpose == "current":
            roles = view.coordinators
        elif purpose == "incoming" and statement["action"] == "rotate":
            roles = advanced.coordinators
        else:
            raise LedgerError("invalid coordinator vote purpose")
        public = {algorithm: key.public_key for algorithm, key in keys.items()}
        if roles.get(identity) != public:
            raise LedgerError("wallet does not match the exact authorized coordinator role")
        if statement["action"] == "complete":
            if archive is None or self.verify_archive(view, archive)["result"] != advanced.result:
                raise LedgerError("coordinator requires independently verified completion evidence")
        if statement["action"] == "next-task":
            if archive is None:
                raise LedgerError("coordinator requires the public archive for the successor checkpoint")
            self.task.verify_archive(archive, additional_reserved_keys=advanced.used_keys,
                                     checkpoint=advanced.task_checkpoint, predecessor=advanced.previous_checkpoint)

        owner = digest("sovereign-control-vote-owner-v1", [self.pin, identity, public])
        wire = transcript(statement, purpose)
        with db:
            db.execute("BEGIN IMMEDIATE")
            self.preview(view, statement, wall_clock())
            if db.execute("SELECT identity FROM owner").fetchone() != (owner,):
                raise LedgerError("vote journal belongs to another authority")
            existing = db.execute("SELECT proposal, signatures FROM votes WHERE previous=?", (view.head,)).fetchone()
            if existing is not None:
                if existing[0] != advanced.head:
                    raise LedgerError("coordinator already reserved a different child for this certified head")
                return loads(existing[1])
            signature = sign_message(self.crypto, keys, wire)
            self.preview(view, statement, wall_clock())
            db.execute("INSERT INTO votes VALUES (?, ?, ?)", (view.head, advanced.head, canonical(signature)))
        return signature

    def replay(self, data):
        if len(data) > MAX_BUNDLE or data and not data.endswith(b"\n"):
            raise LedgerError("control bundle exceeds its bound or is incomplete")
        view, heads = self.initial, [self.pin]
        for line in data.split(b"\n")[:-1]:
            view = self.replay_entry(view, line)
            heads.append(view.head)
        return view, tuple(heads)

    def replay_entry(self, view, line):
        item = _object(loads(line), {"statement", "current", "incoming", "worker"}, "retained control entry")
        statement = _object(item["statement"], label="retained control statement")
        if line != canonical(item):
            raise LedgerError("control bundle requires canonical entries")
        return self.advance(view, item, statement.get("issued_at"))


def initialize_votes(path, control, identity, keys):
    public = {algorithm: key.public_key for algorithm, key in keys.items()}
    owner = digest("sovereign-control-vote-owner-v1", [control.pin, _identifier(identity), public])
    with TemporaryDirectory(dir=path.parent, prefix="control-votes-") as temporary:
        staging = Path(temporary) / "votes.db"
        staging.touch(mode=0o600)
        with closing(tasks.database(staging, write=True)) as db, db:
            db.execute("CREATE TABLE owner (identity TEXT PRIMARY KEY)")
            db.execute("INSERT INTO owner VALUES (?)", (owner,))
            db.execute("CREATE TABLE votes (previous TEXT PRIMARY KEY, proposal TEXT NOT NULL, "
                       "signatures BLOB NOT NULL)")
        os.link(staging, path)
        sync_directory(path.parent)
