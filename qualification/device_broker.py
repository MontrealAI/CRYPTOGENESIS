"""Bound a native device key to verified consensus context and durable vote locks."""

from argparse import ArgumentParser
from base64 import b64encode
from contextlib import closing, contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
import socket
from socketserver import BaseRequestHandler
import sqlite3
import stat
from struct import pack, unpack
from tempfile import TemporaryDirectory
from time import monotonic, time

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import MAX_MESSAGE_BYTES
from cryptogenesis.history import _commitment
from cryptogenesis.history_renewal import retained_checkpoint
from cryptogenesis.ledger import SUSTAINED_ROUND_PROFILE, LedgerError, _identifier, _integer, _object, block_id
from cryptogenesis.wallet import _read_regular, read_json, write_json
from cryptogenesis.wallet_storage import AlreadyLocked, private_lock

from .chained_peer import verify_phases
from .distributed_peer import PACEMAKER_DOMAIN, leader, signed_message, verify_timeout
from .live_admission import LiveRoutes
from .native_history import NativeHistory, seal_reader
from .native_signer import DEADLINE_SECONDS, EVIDENCE_SCHEMA, FRAME_LIMIT, _read
from .round_transcript import DOMAIN, PHASES


FINALITY = b"CRYPTOGENESIS/finality/v1\x00"
REQUEST = {"schema", "request", "algorithm", "public_key", "message_length", "evidence_length"}
CONTEXT = {"candidate", "announcement", "prevotes", "timeout"}
HEX = re.compile(r"[0-9a-f]{64}")
HOLD = "sovereign.device-signing-hold.v1"
HOLD_REASONS = ("operator-hold", "device-unavailable", "suspected-compromise")


def _statement(ledger, validator, wire, evidence):
    if ledger.genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
        raise LedgerError("device broker requires sustained native rules")
    domain, sep, payload = wire.partition(b"\0")
    if not sep:
        raise LedgerError("unknown device signing domain")
    domain += sep
    body = loads(payload)
    if canonical(body) != payload:
        raise LedgerError("device messages must be canonical")
    routes = LiveRoutes(ledger, governed=True)
    packet = None
    if domain == FINALITY:
        _object(evidence, {"announcement", "proposal", "prevotes", "precommits", "prior_prevotes", "timeouts"},
                "native finality evidence")
        routes.announcement(evidence["announcement"])
        if evidence["announcement"]["body"] != body or evidence["announcement"]["packet"] != evidence["proposal"]:
            raise LedgerError("device finality message differs from the verified proposal")
        verify_phases(routes, block_id(body), evidence)
        return "application", -1, block_id(body), None, routes
    _object(evidence, CONTEXT, "device round evidence")
    if domain == DOMAIN:
        _object(body, set(routes.anchor) | {"round", "phase", "proposal"}, "device phase body")
        kind = body["phase"]
        if kind not in PHASES:
            raise LedgerError("device phase differs from the permitted signing purpose")
        announcement = evidence["announcement"]
        routes.announcement(announcement)
        commitment = announcement["packet"]["proposal"]
        number = body["round"]
        if (evidence["candidate"] != announcement["body"] or number != announcement["packet"]["round"]
                or body != routes.body(number, kind, commitment)):
            raise LedgerError("device phase differs from its certified parent and proposal")
        proof = evidence["prevotes"]
        if kind == "precommit" or announcement["packet"]["prior"] >= 0:
            routes.verify(proof)
            expected = number if kind == "precommit" else announcement["packet"]["prior"]
            if (proof["round"], proof["phase"], proof["proposal"]) != (expected, "prevote", commitment):
                raise LedgerError("device phase proof differs from the requested candidate")
        elif proof is not None:
            raise LedgerError("device received unreferenced phase evidence")
    elif domain == PACEMAKER_DOMAIN:
        packet = {key: value for key, value in body.items() if key not in routes.anchor}
        kind, number = packet.get("kind"), packet.get("round")
        if packet.get("validator") != validator:
            raise LedgerError("device may only sign for its enrolled validator")
        if kind == "timeout":
            _object(packet, {"kind", "validator", "round"}, "device timeout")
            if any(evidence[name] is not None for name in ("candidate", "announcement", "prevotes")):
                raise LedgerError("device timeout carries unrelated evidence")
            commitment, proof = "", None
        elif kind == "proposal":
            _object(packet, {"kind", "validator", "round", "proposal", "prior"}, "device proposal")
            if validator != leader(tuple(sorted(routes.state["validators"])), number, routes.anchor["height"]):
                raise LedgerError("device cannot sign for an unscheduled proposer")
            commitment = routes.add(evidence["candidate"])
            prior = _integer(packet["prior"], -1, number - 1, "device prior round")
            proof = evidence["prevotes"]
            if packet["proposal"] != commitment or evidence["announcement"] is not None:
                raise LedgerError("device proposal differs from its candidate")
            if prior >= 0:
                routes.verify(proof)
                if (proof["round"], proof["phase"], proof["proposal"]) != (prior, "prevote", commitment):
                    raise LedgerError("device proposal lacks its prior authenticated quorum")
            elif proof is not None:
                raise LedgerError("device proposal carries unreferenced prevotes")
        else:
            raise LedgerError("device pacemaker operation is outside the allowed domains")
        if signed_message(routes, packet) != wire:
            raise LedgerError("device message does not bind the exact certified parent")
    else:
        raise LedgerError("device key is restricted to native consensus messages")
    _integer(number, 0, routes.round_limit, "device round")
    if number:
        verify_timeout(routes, number - 1, evidence["timeout"])
    elif evidence["timeout"]:
        raise LedgerError("initial round cannot carry a prior timeout proof")
    return kind, number, commitment, proof, routes


class SignerJournal:
    """A disk-bound signer position independent of the node's vote database."""

    def __init__(self, directory, chain, validator, algorithm, public, *, initialize=False, read_only=False):
        if initialize and read_only:
            raise LedgerError("device journal readback cannot initialize signing state")
        if type(public) is not str or not public.isascii():
            raise LedgerError("device journal requires its enrolled public key")
        root = Path(directory)
        if initialize:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise LedgerError("device journal requires a private directory owned by the device service")
        binding = {"chain_id": chain, "validator": _identifier(validator, "device validator"),
                   "algorithm": algorithm, "public": public}
        path = root / "signer.sqlite3"
        marker = root / "enrollment.json"
        if initialize:
            # An initialization that did not finish requires an explicit custody investigation.
            if path.exists() or path.is_symlink():
                raise LedgerError("refusing to recreate a previously used device journal")
            write_json(marker, binding)
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.close(descriptor)
        if not path.exists() and not path.is_symlink():
            raise LedgerError("device signer continuity journal is missing or bound to another key")
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077
                or _read_regular(marker, private=True) != binding):
            raise LedgerError("device signer continuity journal is missing or bound to another key")
        self.db = (sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, isolation_level=None)
                   if read_only else sqlite3.connect(path, isolation_level=None))
        self.chain, self.validator, self.algorithm, self.public = chain, validator, algorithm, public
        self.root = root
        self.hold_binding = {"chain_id": chain, "validator": validator, "algorithm": algorithm,
                             "public_key_sha256": sha256(public.encode("ascii")).hexdigest()}
        try:
            if not read_only:
                self.db.execute("PRAGMA journal_mode=WAL")
                self.db.execute("PRAGMA synchronous=FULL")
            if initialize:
                self.db.executescript("""
                    CREATE TABLE enrollment (slot INTEGER PRIMARY KEY, binding BLOB NOT NULL);
                    CREATE TABLE votes (
                        height INTEGER NOT NULL, round INTEGER NOT NULL, kind TEXT NOT NULL, parent TEXT NOT NULL,
                        candidate TEXT NOT NULL, digest TEXT NOT NULL, signature TEXT NOT NULL,
                        PRIMARY KEY (height, round, kind)
                    );
                """)
                self.db.execute("INSERT INTO enrollment VALUES (0,?)", (canonical(binding),))
            if self.db.execute("SELECT binding FROM enrollment WHERE slot=0").fetchone() != (canonical(binding),):
                raise LedgerError("device journal enrollment is inconsistent")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    @contextmanager
    def exclusive_broker(self):
        """Keep one serving process on this private journal while allowing administrative holds."""
        try:
            with private_lock(self.root / ".device-broker.lock"):
                yield
        except AlreadyLocked as error:
            raise LedgerError("a device broker already owns this signer journal") from error

    def hold_record(self):
        """Return the first durable hold for this enrolled key, if present."""
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='device_hold'").fetchone():
            return None
        row = self.db.execute("SELECT record FROM device_hold WHERE slot=0").fetchone()
        if row is None:
            raise LedgerError("the device hold record is missing")
        record = _object(loads(row[0]), {"schema", "binding", "reason", "local_time", "last_vote"},
                         "retained device hold")
        if (record["schema"] != HOLD or record["binding"] != self.hold_binding
                or record["reason"] not in HOLD_REASONS or canonical(record) != row[0]):
            raise LedgerError("the retained hold differs from the enrolled device")
        _integer(record["local_time"], label="device hold local time")
        previous = record["last_vote"]
        if previous is not None:
            _object(previous, {"height", "parent"}, "device hold last vote")
            _integer(previous["height"], 1, label="device hold last vote height")
            _commitment(previous["parent"], "device hold last vote parent")
        return record

    def require_available(self):
        if self.hold_record() is not None:
            raise LedgerError("local device signing is held pending authorized recovery")

    def hold(self, reason):
        """Latch a one-way local hold under the same durable lock as a vote."""
        if reason not in HOLD_REASONS:
            raise LedgerError("choose a supported local security incident reason")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            retained = self.hold_record()
            if retained is not None:
                if retained["reason"] != reason:
                    raise LedgerError("this device already retains a different incident hold")
                return retained
            last = self._last_vote()
            record = {"schema": HOLD, "binding": self.hold_binding, "reason": reason, "local_time": int(time()),
                      "last_vote": {"height": last[0], "parent": last[1]} if last else None}
            self.db.execute("CREATE TABLE device_hold (slot INTEGER PRIMARY KEY CHECK (slot=0), record BLOB NOT NULL)")
            self.db.execute("INSERT INTO device_hold VALUES (0,?)", (canonical(record),))
        return record

    def require_seat(self, ledger):
        state = ledger.state
        if (ledger.chain_id != self.chain or self.algorithm not in ledger.active_algorithms
                or state["validators"].get(self.validator, {}).get("keys", {}).get(
                self.algorithm) != self.public):
            raise LedgerError("device has no active signing seat at this certified parent")

    def _certified_head(self):
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='certified_head'").fetchone():
            return None
        row = self.db.execute("SELECT height,tip FROM certified_head WHERE slot=0").fetchone()
        if row is None:
            raise LedgerError("the device certified head is missing")
        _integer(row[0], label="device certified head height")
        _commitment(row[1], "device certified head tip")
        return row

    def _last_vote(self):
        return self.db.execute("SELECT height,parent FROM votes ORDER BY height DESC LIMIT 1").fetchone()

    def _required_parents(self):
        retained = self._certified_head()
        latest = self._last_vote()
        return ([retained] if retained else []) + ([(latest[0] - 1, latest[1])] if latest else [])

    def _check_parents(self, native, target):
        pending = {}
        for height, tip in self._required_parents():
            if height > target:
                raise LedgerError("device history is below its durable certified head or vote parent")
            if height <= native.ledger.height:
                if native.tip_at(height) != tip:
                    raise LedgerError("device history does not extend its durable certified head or vote parent")
            elif pending.setdefault(height, tip) != tip:
                raise LedgerError("device journal retains conflicting certified parents")
        return pending

    def observe_certified_head(self, native, height, tip, *, checkpoint):
        """Persist the authenticated head before checking the device's current signing eligibility."""
        if native.ledger.chain_id != self.chain:
            raise LedgerError("device history belongs to another chain")
        height = _integer(height, label="device observed height")
        _object(checkpoint, label="authenticated device witness checkpoint")
        _integer(checkpoint.get("height"), 1, height, "device witness height")
        pending = self._check_parents(native, height)

        def check(block):
            body = block["body"]
            if body["height"] in pending and block_id(body) != pending[body["height"]]:
                raise LedgerError("device history does not extend its durable certified head or vote parent")

        ledger, _ = native.advance(height, tip, checkpoint=checkpoint, apply=check if pending else None)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._check_parents(native, height)
            if self._certified_head() != (height, tip):
                self.db.execute("""CREATE TABLE IF NOT EXISTS certified_head (
                    slot INTEGER PRIMARY KEY CHECK (slot=0), height INTEGER NOT NULL, tip TEXT NOT NULL)""")
                self.db.execute("INSERT OR REPLACE INTO certified_head VALUES (0,?,?)", (height, tip))
        return ledger

    def sign(self, ledger, wire, evidence, sign):
        self.require_seat(ledger)
        kind, number, candidate, proof, _ = _statement(ledger, self.validator, wire, evidence)
        height, parent = ledger.height + 1, ledger.tip
        commitment = sha256(wire).hexdigest()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.require_available()
            observed = self._certified_head()
            if observed is not None and observed != (ledger.height, parent):
                raise LedgerError("device signing request differs from its durable certified head")
            latest = self._last_vote()
            if latest and (latest[0] > height or (latest[0] == height and latest[1] != parent)):
                raise LedgerError("device refuses a rollback or conflicting certified parent")
            saved = self.db.execute("SELECT digest,signature FROM votes WHERE height=? AND round=? AND kind=?",
                                    (height, number, kind)).fetchone()
            if saved:
                if saved[0] != commitment or not ledger.crypto.verify(self.algorithm, self.public, saved[1], wire):
                    raise LedgerError("device already authorized another value in this signing slot")
                return saved[1]
            applied = self.db.execute("SELECT 1 FROM votes WHERE height=? AND kind='application'", (height,)).fetchone()
            if applied:
                raise LedgerError("the device finalized this height and cannot sign another phase")
            if number >= 0:
                latest_round = self.db.execute("SELECT max(round) FROM votes WHERE height=?", (height,)).fetchone()[0]
                if latest_round is not None and number < latest_round:
                    raise LedgerError("device refuses a fresh signature below its durable round")
            if kind == "prevote":
                lock = self.db.execute("""SELECT round,candidate FROM votes WHERE height=? AND kind='precommit'
                                          ORDER BY round DESC LIMIT 1""", (height,)).fetchone()
                if lock and candidate != lock[1] and (proof is None or not lock[0] <= proof["round"] < number):
                    raise LedgerError("device cannot abandon a precommit without an authenticated newer prevote")
            signature = sign(wire)
            if not ledger.crypto.verify(self.algorithm, self.public, signature, wire):
                raise LedgerError("the enrolled device did not produce a valid signature")
            self.db.execute("INSERT INTO votes VALUES (?,?,?,?,?,?,?)",
                            (height, number, kind, parent, candidate, commitment, signature))
        return signature


class DeviceHandler(BaseRequestHandler):
    def handle(self):
        try:
            _, uid, _ = unpack("=iII", self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != self.server.client_uid:
                return
            deadline = monotonic() + DEADLINE_SECONDS
            length, = unpack("!I", _read(self.request, 4, deadline))
            _integer(length, 1, FRAME_LIMIT, "device header length")
            head = _object(loads(_read(self.request, length, deadline)), REQUEST, "device signing request")
            guard = self.server.guard
            if (head["schema"] != EVIDENCE_SCHEMA or type(head["request"]) is not str or not HEX.fullmatch(head["request"])
                    or head["algorithm"] != guard.algorithm or head["public_key"] != guard.public):
                return
            wire = _read(self.request, _integer(head["message_length"], 1, MAX_MESSAGE_BYTES, "message size"), deadline)
            evidence = loads(_read(self.request, _integer(head["evidence_length"], 1, MAX_BYTES, "evidence size"), deadline))
            signature = guard.sign(self.server.current(), wire, evidence, self.server.sign_device)
            answer = canonical({"schema": EVIDENCE_SCHEMA, "request": head["request"], "signature": signature})
            self.request.sendall(pack("!I", len(answer)) + answer)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            return


class ProviderDevice:
    def __init__(self, backend, module, expected_digest, key_uri):
        self.backend, self.module, self.pin, self.key_uri = backend, Path(module), expected_digest, key_uri
        if (not self.module.is_absolute() or self.module.is_symlink() or not self.module.is_file()
                or not re.fullmatch(r"[A-Za-z0-9_-]+[.]so", self.module.name)
                or not HEX.fullmatch(expected_digest) or not key_uri.startswith("pkcs11:")
                or not key_uri.isascii() or len(key_uri) > 1024 or "?" in key_uri
                or any(name.split("=", 1)[0] not in {"token", "manufacturer", "serial", "model",
                                                    "object", "id", "type", "slot-id"}
                       for name in key_uri.removeprefix("pkcs11:").split(";"))):
            raise LedgerError("provide an explicitly pinned provider module and a non-secret token URI")

    def __call__(self, wire):
        if (self.module.is_symlink() or self.module.stat().st_size > 128 * 1024 * 1024
                or sha256(self.module.read_bytes()).hexdigest() != self.pin):
            raise LedgerError("device provider module differs from its operator-approved digest")
        with TemporaryDirectory(prefix="sovereign-device-") as root:
            message, signed = Path(root) / "intent.bin", Path(root) / "signature.bin"
            message.write_bytes(wire)
            self.backend._run(["pkeyutl", "-sign", "-rawin", "-provider-path", str(self.module.parent),
                               "-provider", self.module.stem, "-provider", "default",
                               "-inkey", self.key_uri, "-in", str(message), "-out", str(signed)])
            if not 1 <= signed.stat().st_size < FRAME_LIMIT:
                raise LedgerError("device provider signature exceeds its protocol bound")
            return b64encode(signed.read_bytes()).decode("ascii")


def main(argv=None):
    from socketserver import UnixStreamServer

    parser = ArgumentParser(description=__doc__)
    for path in ("journal", "socket", "genesis", "trust-state", "seals", "head", "public-key", "module"):
        parser.add_argument("--" + path, type=Path, required=True)
    for value in ("chain-id", "validator", "algorithm", "key-uri", "module-sha256"):
        parser.add_argument("--" + value, required=True)
    parser.add_argument("--client-uid", required=True, type=int)
    parser.add_argument("--initialize-new-device", action="store_true")
    args = parser.parse_args(argv)
    try:
        genesis = read_json(args.genesis)
        with closing(NativeHistory(genesis, args.chain_id, seal_reader(args.seals), retain_blocks=False)) as native:
            public = read_json(args.public_key)
            if not native.ledger.crypto.validate_public_key(args.algorithm, public):
                raise LedgerError("enrolled device public key does not match its algorithm")
            device = ProviderDevice(native.ledger.crypto, args.module, args.module_sha256, args.key_uri)
            with SignerJournal(args.journal, args.chain_id, args.validator, args.algorithm, public,
                               initialize=args.initialize_new_device) as guard, guard.exclusive_broker():
                guard.require_available()

                def current():
                    retained = retained_checkpoint(args.trust_state)
                    head = read_json(args.head)
                    ledger = guard.observe_certified_head(native, head["height"], head["tip"], checkpoint=retained)
                    guard.require_seat(ledger)
                    return ledger

                current()
                with UnixStreamServer(str(args.socket), DeviceHandler) as server:
                    args.socket.chmod(0o660)
                    server.client_uid = _integer(args.client_uid, 0, 2**31 - 1, "native peer UID")
                    server.guard, server.current, server.sign_device = guard, current, device
                    try:
                        server.serve_forever()
                    finally:
                        args.socket.unlink(missing_ok=True)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
