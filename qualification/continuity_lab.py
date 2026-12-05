"""Encrypted process-restart signing for an isolated, freshly enrolled valueless fixture."""

import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass
import fcntl
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import secrets
from select import select
import sqlite3
import stat
from struct import pack, unpack
from subprocess import Popen, TimeoutExpired
import sys
from threading import Lock
from time import monotonic

from cryptogenesis import backup, evolution_registry, ledger, wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import CryptoError, MAX_MESSAGE_BYTES
from cryptogenesis.evolution_transitions import DIRECT_DOMAIN
from cryptogenesis.wallet_storage import sync_directory
from qualification.distributed_peer import PACEMAKER_DOMAIN
from qualification.native_signer import DEADLINE_SECONDS, FRAME_LIMIT, DeviceKey
from qualification.round_transcript import DOMAIN as ROUND_DOMAIN
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


ENROLLMENT = "cryptogenesis.isolated-valueless-signing.v1"
PROTOCOL = "cryptogenesis.isolated-valueless-signing-pipe.v1"
CONSTRUCTOR = b"SOVEREIGN/producer-acceleration/isolated-constructor/v1\0"
TRANSACTION = b"CRYPTOGENESIS/transaction/v1\0"
POSSESSION = b"CRYPTOGENESIS/possession/v1\0"
FINALITY = b"CRYPTOGENESIS/finality/v1\0"
SUITES = tuple(ledger.PQ_ONLY_ALGORITHMS)
HASH = re.compile(r"[a-f0-9]{64}")
COMMITMENT = re.compile(r"[a-f0-9]{96}:[a-f0-9]{96}")
REQUEST_FIELDS = {"schema", "request", "algorithm", "public_key", "message_length"}


def _private_directory(path):
    path = Path(path).absolute()
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("signer directory must be private and owned by this service")
    return path


def _read_private(path):
    return wallet._read_regular(path, private=True)


def _unlock(root, path):
    path = Path(path).resolve(strict=True)
    if path.is_relative_to(root.resolve()):
        raise ValueError("unlock material must be stored separately from the signer backup")
    value = _read_private(path)
    backup._passphrase(value)
    return value


def _crypto(enrollment):
    library = Path(enrollment["library"])
    with library.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != enrollment["library_sha256"]:
            raise ValueError("signer libcrypto differs from its enrollment digest")
    return StandardCrypto(memory_library=library)


def enroll(directory, unlock_path, roles, *, library, library_sha256):
    """Generate fresh keys, returning only the public roster. Never import old keys."""
    roles = tuple(sorted(roles))
    if (not 1 <= len(roles) <= 64 or len(set(roles)) != len(roles)
            or any(not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", name) for name in roles)):
        raise ValueError("require a bounded, distinct roster of named fixture roles")
    root = Path(directory).absolute()
    library = Path(library).resolve(strict=True)
    password = _unlock(root, unlock_path)
    spec = {"schema": ENROLLMENT, "library": str(library), "library_sha256": library_sha256}
    backend = _crypto(spec)
    root.mkdir(mode=0o700)
    sync_directory(root.parent)
    roster, batches = {}, []
    for index in range(0, len(roles), 8):
        names = roles[index:index + 8]
        documents = {}
        for name in names:
            keys = wallet.new_keys(backend, SUITES)
            documents[name] = wallet.wallet_document(keys)
            roster[name] = {suite: key.public_key for suite, key in keys.items()}
        filename = f"keys-{index // 8}.json"
        wallet.write_json(root / filename, backup._seal(canonical(documents), password))
        batches.append({"file": filename, "roles": list(names)})
    wallet.write_json(root / "enrollment.json", {**spec, "roster": roster, "batches": batches})
    return roster


def _pull(fd, size, deadline):
    result = bytearray()
    while len(result) < size:
        if not select([fd], [], [], max(0, deadline - monotonic()))[0]:
            raise TimeoutError("signer pipe read deadline")
        data = os.read(fd, size - len(result))
        if not data:
            raise EOFError("signer pipe closed")
        result.extend(data)
    return bytes(result)


def _push(fd, data, deadline):
    remaining = memoryview(data)
    while remaining:
        if not select([], [fd], [], max(0, deadline - monotonic()))[1]:
            raise TimeoutError("signer pipe write deadline")
        try:
            count = os.write(fd, remaining)
        except BlockingIOError:
            continue
        remaining = remaining[count:]


def _frame(fd, deadline):
    length, = unpack("!I", _pull(fd, 4, deadline))
    ledger._integer(length, 1, FRAME_LIMIT, "signing frame")
    return loads(_pull(fd, length, deadline))


def _encoded(row):
    raw = canonical(row)
    return pack("!I", len(raw)) + raw


class Channel:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.lock = Lock()
        self.failed = False
        os.set_blocking(writer, False)

    def exchange(self, request, message):
        with self.lock:
            if self.failed:
                raise CryptoError("reopen the signer after a transport interruption")
            deadline = monotonic() + DEADLINE_SECONDS
            try:
                _push(self.writer, _encoded(request), deadline)
                _push(self.writer, message, deadline)
                return _frame(self.reader, deadline)
            except (OSError, EOFError, ValueError) as error:
                self.failed = True
                raise CryptoError("the isolated signer did not return a complete response") from error

    def close(self):
        with self.lock:
            self.failed = True


@dataclass(frozen=True)
class PipeKey(DeviceKey):
    channel: Channel | None = None

    def sign(self, backend, message, *, evidence=None):
        if self.channel is None or evidence is not None or type(message) is not bytes or not 1 <= len(message) <= MAX_MESSAGE_BYTES:
            raise CryptoError("invalid isolated signing route or intent")
        request = {"schema": PROTOCOL, "request": secrets.token_hex(32), "algorithm": self.algorithm,
                   "public_key": self.public_key, "message_length": len(message)}
        response = self.channel.exchange(request, message)
        if (type(response) is not dict or response.get("schema") != PROTOCOL
                or response.get("request") != request["request"] or not response.get("signature")
                or not backend.verify(self.algorithm, self.public_key, response["signature"], message)):
            raise CryptoError("isolated signer refused the intent or returned an unbound signature")
        return response["signature"]


def _keys(roster, channel=None):

    def key_for(role):
        return {suite: PipeKey(suite, public, "", os.geteuid(), channel)
                for suite, public in roster[role].items()}

    return key_for


def public_handles(directory):
    root = _private_directory(directory)
    return _keys(_read_private(root / "enrollment.json")["roster"])


def bind(directory, genesis):
    """Pin the exact genesis and require every enrolled key to have one scoped role."""
    root = _private_directory(directory)
    enrollment = _read_private(root / "enrollment.json")
    if ("financial_authority" in genesis or genesis.get("launch_profile") != ledger.PQ_ONLY_LAUNCH_PROFILE
            or genesis.get("round_protocol") != ledger.SUSTAINED_ROUND_PROFILE):
        raise ValueError("the lab signer accepts only a fresh valueless sustained dual-PQ genesis")
    initial = StandardNativeLedger(genesis, _crypto(enrollment))
    if initial.validator_count != 4 or initial.quorum != 3:
        raise ValueError("the lab signer requires four validators and three-seat quorum")
    roles = {}
    policies = {}
    state = initial.state
    groups = (("account", {name: row["policy"] for name, row in state["accounts"].items()}),
              ("validator", state["validators"]), ("governor", state.get("governors", {})),
              ("reviewer", {f"evolution-{name}": policy for name, policy in
                            initial.genesis.get(evolution_registry.FIELD, {}).get("reviewers", {}).items()}))
    for kind, members in groups:
        for name, row in members.items():
            if name in roles:
                raise ValueError("signer roles may not overlap")
            roles[name], policies[name] = kind, row["keys"]
    if policies != enrollment["roster"]:
        raise ValueError("the genesis does not bind the entire freshly enrolled signer roster")
    floor = {"chain_id": initial.chain_id, "genesis_tip": initial.tip, "roles": roles,
             "enrollment_sha256": sha256(canonical(enrollment)).hexdigest()}
    marker = root / "binding.json"
    if marker.exists():
        if _read_private(marker) != floor:
            raise ValueError("signer directory is already bound to a different genesis")
        with _journal(root, floor):
            return floor
    wallet.write_json(marker, floor)
    descriptor = os.open(root / "signer.sqlite3", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(descriptor)
    with _journal(root, floor, initialize=True):
        pass
    sync_directory(root)
    return floor


@contextmanager
def _journal(root, binding, *, initialize=False):
    path = root / "signer.sqlite3"
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("missing private enrolled signer journal")
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True, isolation_level=None)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        if initialize:
            db.executescript("""
                CREATE TABLE binding (slot INTEGER PRIMARY KEY, identity BLOB NOT NULL);
                CREATE TABLE intents (role TEXT NOT NULL, lane TEXT NOT NULL, position INTEGER NOT NULL,
                    phase TEXT NOT NULL, parent TEXT NOT NULL, candidate TEXT NOT NULL, digest TEXT NOT NULL,
                    PRIMARY KEY (role, lane, position, phase));
                CREATE TABLE signatures (role TEXT NOT NULL, lane TEXT NOT NULL, position INTEGER NOT NULL,
                    phase TEXT NOT NULL, suite TEXT NOT NULL, signature TEXT NOT NULL,
                    PRIMARY KEY (role, lane, position, phase, suite));
            """)
            db.execute("INSERT INTO binding VALUES (0,?)", (canonical(binding),))
        if db.execute("SELECT identity FROM binding WHERE slot=0").fetchone() != (canonical(binding),):
            raise ValueError("signer journal does not match its enrolled genesis")
        yield db


@dataclass(frozen=True)
class Slot:
    lane: str
    position: int
    phase: str = ""
    parent: str = ""
    candidate: str = ""


def _scope(role, binding, message):
    prefix, separator, payload = message.partition(b"\0")
    domain = prefix + separator
    if domain not in {TRANSACTION, POSSESSION, ROUND_DOMAIN, PACEMAKER_DOMAIN, FINALITY, DIRECT_DOMAIN, CONSTRUCTOR}:
        raise ValueError("signed message domain is outside the valueless fixture")
    row = loads(payload)
    if canonical(row) != payload:
        raise ValueError("signed message is not canonical")
    kind = binding["roles"][role]
    if domain == DIRECT_DOMAIN:
        ledger._object(row, {"component", "block"}, "direct valueless finality")
        row = row["block"]
    if type(row) is not dict or row.get("chain_id") != binding["chain_id"]:
        raise ValueError("signing request belongs to another chain")
    if domain == TRANSACTION:
        operation = row.get("kind")
        if kind == "account" and row.get("actor") == role and operation in {"compute", "transfer"}:
            return Slot("transaction", ledger._integer(row["nonce"], label="account signing nonce"))
        if kind == "governor" and row.get("actor") == "governance" and operation == evolution_registry.KIND:
            return Slot("transaction", ledger._integer(row["nonce"], label="governance signing nonce"))
    if domain == POSSESSION and kind == "reviewer" and row.get("kind") == evolution_registry.KIND:
        if row.get("actor") == "governance" and role == "evolution-" + row["payload"]["component"]:
            return Slot("review", ledger._integer(row["nonce"], label="review signing nonce"))
    if domain == CONSTRUCTOR and role == "evolution-evm":
        fields = {"chain_id", "decision", "proposal_sha256", "approved_source_sha256",
                  "independent_review", "financial_authority"}
        if (set(row) == fields and row["decision"] == "APPROVE_ISOLATED_TEST_ONLY"
                and row["independent_review"] is False and row["financial_authority"] is False
                and all(HASH.fullmatch(row[key]) for key in ("proposal_sha256", "approved_source_sha256"))):
            return Slot("constructor", 0)
    if kind == "validator" and domain in {ROUND_DOMAIN, PACEMAKER_DOMAIN, FINALITY, DIRECT_DOMAIN}:
        slot = _vote_slot(role, binding, domain, row)
        if slot is not None:
            return slot
    raise ValueError("signing operation is outside the enrolled role")


def _vote_slot(role, binding, domain, row):
    height = ledger._integer(row["height"], 1, label="signer height")
    if domain in {FINALITY, DIRECT_DOMAIN}:
        phase, parent, candidate = "finality", row["parent_hash"], ledger.block_id(row)
    elif row["round"] != 0 or type(row["round"]) is not int:
        return None
    elif domain == PACEMAKER_DOMAIN and row["kind"] == "proposal" and row["validator"] == role:
        phase, parent, candidate = "proposal", row["parent"], row["proposal"]
    elif domain == ROUND_DOMAIN and row["phase"] in {"prevote", "precommit"}:
        phase, parent, candidate = row["phase"], row["parent"], row["proposal"]
    else:
        return None
    if (not COMMITMENT.fullmatch(parent) or not COMMITMENT.fullmatch(candidate)
            or (height == 1 and parent != binding["genesis_tip"])):
        raise ValueError("invalid valueless proposal context")
    return Slot("vote", height, phase, parent, candidate)


def _sign(db, binding, backend, role, key, message):
    slot = _scope(role, binding, message)
    identity = (role, slot.lane, slot.position, slot.phase)
    wire_hash = sha256(message).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute("SELECT MAX(position) FROM intents WHERE role=? AND lane=?", identity[:2]).fetchone()[0]
        if latest is not None and slot.position < latest:
            raise ValueError("signing request is below the durable position")
        existing = {phase: (parent, candidate, digest) for phase, parent, candidate, digest in db.execute(
            "SELECT phase,parent,candidate,digest FROM intents WHERE role=? AND lane=? AND position=?", identity[:3])}
        for parent, candidate, _ in existing.values():
            if (parent, candidate) != (slot.parent, slot.candidate):
                raise ValueError("signing request conflicts with its retained candidate")
        prior = existing.get(slot.phase)
        if prior is not None:
            if prior[2] != wire_hash:
                raise ValueError("signing slot already binds different message bytes")
            signature = db.execute("SELECT signature FROM signatures WHERE role=? AND lane=? AND position=?"
                                   " AND phase=? AND suite=?", (*identity, key.algorithm)).fetchone()
            if signature is not None:
                return signature[0]
        elif "finality" in existing:
            raise ValueError("a finalized slot cannot enter another phase")
        else:
            db.execute("INSERT INTO intents VALUES (?,?,?,?,?,?,?)",
                       (*identity, slot.parent, slot.candidate, wire_hash))
        signature = backend.sign(key, message)
        db.execute("INSERT INTO signatures VALUES (?,?,?,?,?,?)", (*identity, key.algorithm, signature))
        # Old slots retain their digest and can never sign again. The certificate
        # archive and the operation journal retain the older signatures they use.
        if latest is not None and slot.position > latest:
            db.execute("DELETE FROM signatures WHERE role=? AND lane=? AND position<?", identity[:3])
        return signature


def _exchange(reader, writer, keys, db, binding, backend):
    deadline = monotonic() + DEADLINE_SECONDS
    head = ledger._object(_frame(reader, deadline), REQUEST_FIELDS, "device request")
    if head["schema"] != PROTOCOL or not HASH.fullmatch(head["request"]):
        raise ValueError("invalid isolated signing request")
    size = ledger._integer(head["message_length"], 1, MAX_MESSAGE_BYTES, "device request payload")
    message = _pull(reader, size, deadline)
    try:
        role, key = keys[(head["algorithm"], head["public_key"])]
        signature = _sign(db, binding, backend, role, key, message)
    except (ValueError, KeyError, TypeError):
        signature = None
    _push(writer, _encoded({"schema": PROTOCOL, "request": head["request"], "signature": signature}), deadline)


def _serve(directory, unlock_path, ready_fd, reader, writer):
    root = _private_directory(directory)
    enrollment = _read_private(root / "enrollment.json")
    binding = _read_private(root / "binding.json")
    if binding["enrollment_sha256"] != sha256(canonical(enrollment)).hexdigest():
        raise ValueError("signer enrollment has changed")
    lock = os.open(root / "service.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        backend, password = _crypto(enrollment), _unlock(root, unlock_path)
        keys = {}
        for batch in enrollment["batches"]:
            documents = backup._open(_read_private(root / batch["file"]), password)
            if set(documents) != set(batch["roles"]):
                raise ValueError("encrypted enrollment batch has a different role roster")
            for role, material in documents.items():
                pairs = wallet.validate_wallet(material, backend)
                if {suite: key.public_key for suite, key in pairs.items()} != enrollment["roster"][role]:
                    raise ValueError("encrypted wallet does not match its enrolled role")
                for suite, key in pairs.items():
                    if (suite, key.public_key) in keys:
                        raise ValueError("enrolled signing keys must be distinct across roles")
                    keys[(suite, key.public_key)] = (role, key)
        with _journal(root, binding) as db:
            os.set_blocking(writer, False)
            os.write(ready_fd, b"1")
            os.close(ready_fd)
            while True:
                select([reader], [], [])
                try:
                    _exchange(reader, writer, keys, db, binding, backend)
                except (EOFError, BrokenPipeError):
                    return
    finally:
        os.close(lock)


@contextmanager
def _running(directory, unlock_path):
    root = _private_directory(directory)
    reader, writer = os.pipe()
    request_read, request_write = os.pipe()
    response_read, response_write = os.pipe()
    child = None
    channel = None
    try:
        try:
            child = Popen([sys.executable, "-m", __name__, str(root), str(Path(unlock_path).absolute()),
                           str(writer), str(request_read), str(response_write)],
                          pass_fds=(writer, request_read, response_write), stdin=0, stdout=2, start_new_session=True)
        finally:
            os.close(writer)
            os.close(request_read)
            os.close(response_write)
        if not select([reader], [], [], 120)[0] or os.read(reader, 1) != b"1" or child.poll() is not None:
            raise ValueError("the isolated signer did not establish encrypted enrollment and journal readiness")
        channel = Channel(response_read, request_write)
        yield child, _keys(_read_private(root / "enrollment.json")["roster"], channel)
    finally:
        if channel is not None:
            channel.close()
        os.close(reader)
        os.close(request_write)
        os.close(response_read)
        if child is not None:
            try:
                child.wait(timeout=10)
            except TimeoutExpired:
                child.kill()
                child.wait()


@contextmanager
def serving(directory, unlock_path):
    """Run a separate signer process; reopening requires the same bound journal."""
    with _running(directory, unlock_path) as (_, key_for):
        yield key_for


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("unlock", type=Path)
    parser.add_argument("ready_fd", type=int)
    parser.add_argument("reader", type=int)
    parser.add_argument("writer", type=int)
    args = parser.parse_args()
    _serve(args.directory, args.unlock, args.ready_fd, args.reader, args.writer)


if __name__ == "__main__":
    main()
