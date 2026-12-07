"""Isolated TEST committee handoff and exact native signature certificates."""

import base64
import binascii
from dataclasses import dataclass
from functools import cached_property, lru_cache
import hashlib
import sqlite3

from cryptogenesis import codec
from cryptogenesis.crypto import ALGORITHMS
from cryptogenesis.wallet import sign_message

from . import validator_registry as registry
from .validator_committee_risk import horizon_risk

SUITES = ("ml-dsa-65", "slh-dsa-sha2-128f")
SIGNATURE_WIDTH = sum(ALGORITHMS[suite].signature_bytes for suite in SUITES)
PAGE_VOTERS = 24
PAGE_BYTES = PAGE_VOTERS * SIGNATURE_WIDTH
MAX_STATE_BYTES = 1024 * 1024
_SCOPE = b"SOVEREIGN/TEST/COMMITTEE-CERTIFICATION/v1/"
_HEADER = b"SQC1"
OUTGOING = "outgoing-seal"
INCOMING = "incoming-accept"
ADMISSION = "governed-admission"
_ROLES = (OUTGOING, INCOMING)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fixed(value, width):
    _require(type(value) is bytes and len(value) == width, "invalid certificate field width")
    return value


def _digest(label, document):
    return hashlib.sha384(_SCOPE + label + b"\0" + codec.canonical(document)).digest()


@dataclass(frozen=True)
class Budget:
    adversarial: int
    draws: int
    failure_bits: int

    def document(self):
        return {"adversarial": self.adversarial, "draws": self.draws, "failure_bits": self.failure_bits}


@lru_cache(maxsize=32)
def committee_size(population, budget):
    """First 3f+1 committee meeting the exact horizon bound in the TEST profile."""
    registry._integer(population, 4, registry.CAPACITY)
    registry._integer(budget.adversarial, 0, population)
    registry._integer(budget.draws, 1, registry.CAPACITY)
    registry._integer(budget.failure_bits, 1, 256)
    for size in range(4, min(population, registry.MAX_COMMITTEE) + 1, 3):
        # The support contains no failure event once the committee can tolerate
        # every adversarial identity, even if all of them are selected.
        if budget.adversarial <= (size - 1) // 3:
            return size
        bound = horizon_risk(population, budget.adversarial, size, budget.draws)
        if bound.numerator * (1 << budget.failure_bits) <= bound.denominator:
            return size
    raise ValueError("no committee meets the supplied lifetime security budget")


@dataclass(frozen=True)
class Credential:
    ml_dsa: str
    slh_dsa: str
    administrator: bytes
    infrastructure: bytes

    def __post_init__(self):
        _fixed(self.administrator, 32)
        _fixed(self.infrastructure, 32)
        for key in (self.ml_dsa, self.slh_dsa):
            _require(type(key) is str and 1 <= len(key) <= 4096 and key.isascii(), "invalid public key encoding")
            try:
                decoded = base64.b64decode(key, validate=True)
            except binascii.Error as exc:
                raise ValueError("invalid public key encoding") from exc
            _require(bool(decoded) and base64.b64encode(decoded).decode("ascii") == key,
                     "noncanonical public key encoding")

    def keys(self):
        return dict(zip(SUITES, (self.ml_dsa, self.slh_dsa), strict=True))

    def document(self):
        return {"keys": self.keys(), "administrator": self.administrator.hex(),
                "infrastructure": self.infrastructure.hex()}

    @cached_property
    def identity(self):
        # The existing registry profile commits to exactly 32-byte identities.
        return hashlib.sha256(_SCOPE + b"credential\0" + codec.canonical(self.document())).digest()


@dataclass(frozen=True)
class Epoch:
    network: bytes
    number: int
    snapshot: registry.Snapshot
    seed: bytes
    budget: Budget

    def __post_init__(self):
        _fixed(self.network, 48)
        _fixed(self.seed, 32)
        registry._integer(self.number, 0, registry.MAX_REVISION)
        registry._integer(self.budget.draws, 1, registry.CAPACITY)
        _require(self.number < self.budget.draws, "epoch outside TEST lifetime budget horizon")

    def document(self):
        return {"network": self.network.hex(), "epoch": self.number,
                "snapshot": self.snapshot.digest.hex(), "seed": self.seed.hex(),
                "budget": self.budget.document()}

    @cached_property
    def duty(self):
        # The complete independently authorized profile defines one draw per epoch.
        return hashlib.sha256(_SCOPE + b"duty\0" + codec.canonical(self.document())).digest()


@dataclass(frozen=True)
class Committee:
    epoch: Epoch
    proofs: tuple[registry.Proof, ...]
    credentials: tuple[Credential, ...]

    def __post_init__(self):
        _require(type(self.credentials) is tuple, "committee credentials must be immutable")
        epoch = self.epoch
        size = committee_size(epoch.snapshot.root.count, epoch.budget)
        _require(len(self.credentials) == size, "incomplete committee credential set")
        identities = registry.verify_committee(epoch.snapshot, size, epoch.number, epoch.duty,
                                               epoch.seed, self.proofs)
        _require(identities == tuple(member.identity for member in self.credentials),
                 "credential does not match its eligible slot")
        _unique_keys(self.credentials)
        _fault_domains(self.credentials, (size - 1) // 3)

    @property
    def size(self):
        return len(self.credentials)

    @property
    def quorum(self):
        return 2 * self.size // 3 + 1

    @cached_property
    def digest(self):
        return _digest(b"committee", {"epoch": self.epoch.document(),
                                      "ordered": [member.identity.hex() for member in self.credentials]})


def _unique_keys(credentials):
    for suite in SUITES:
        _require(len({member.keys()[suite] for member in credentials}) == len(credentials),
                 "duplicate signing key in certificate authority")


def _fault_domains(credentials, limit):
    for attribute in ("administrator", "infrastructure"):
        counts = {}
        for member in credentials:
            label = getattr(member, attribute)
            counts[label] = counts.get(label, 0) + 1
        _require(max(counts.values()) <= limit, "single fault domain exceeds fault budget")


@dataclass(frozen=True)
class GovernorSet:
    credentials: tuple[Credential, ...]
    size = 4
    quorum = 3

    def __post_init__(self):
        _require(type(self.credentials) is tuple and len(self.credentials) == self.size,
                 "incorrect TEST admission authority size")
        _unique_keys(self.credentials)
        _fault_domains(self.credentials, 1)

    @cached_property
    def digest(self):
        return _digest(b"governors", {"ordered": [member.identity.hex() for member in self.credentials]})


def _raw(signature, suite):
    width = ALGORITHMS[suite].signature_bytes
    _require(type(signature) is str and len(signature) == 4 * ((width + 2) // 3), "incorrect signature length")
    try:
        value = base64.b64decode(signature, validate=True)
    except binascii.Error as exc:
        raise ValueError("malformed certificate signature") from exc
    _require(len(value) == width and base64.b64encode(value).decode("ascii") == signature,
             "noncanonical certificate signature")
    return value


def vote_message(transcript, role, index):
    _require(role in (*_ROLES, ADMISSION), "invalid certificate role")
    registry._integer(index, 0, registry.MAX_COMMITTEE - 1)
    return _SCOPE + role.encode("ascii") + b"\0" + index.to_bytes(2, "big") + transcript


@dataclass(frozen=True)
class Certificate:
    header: bytes
    pages: tuple[bytes, ...]

    @classmethod
    def assemble(cls, committee, votes):
        """Encode an exact quorum. The consumer verifies every original signature."""
        _require(type(votes) is dict and len(votes) == committee.quorum, "incorrect certificate quorum")
        for index in votes:
            registry._integer(index, 0, committee.size - 1)
        bitmap = bytearray((committee.size + 7) // 8)
        encoded = []
        for index in sorted(votes):
            signatures = votes[index]
            _require(type(signatures) is dict and set(signatures) == set(SUITES), "both PQ signatures required")
            bitmap[index // 8] |= 1 << (index % 8)
            encoded.append(b"".join(_raw(signatures[suite], suite) for suite in SUITES))
        pages = tuple(b"".join(encoded[i:i + PAGE_VOTERS]) for i in range(0, len(encoded), PAGE_VOTERS))
        return cls(_HEADER + bytes(bitmap), pages)

    def wire(self):
        """Yield one header and the original bounded native signature pages."""
        yield self.header
        yield from self.pages

    def verify(self, committee, transcript, role, backend):
        indexes = _signers(committee, self.header)
        batches = _batches(indexes)
        _require(type(self.pages) is tuple and len(self.pages) == len(batches), "incorrect certificate pages")
        for batch, page in zip(batches, self.pages, strict=True):
            _fixed(page, len(batch) * SIGNATURE_WIDTH)
        for batch, page in zip(batches, self.pages, strict=True):
            _verify_page(batch, page, committee, transcript, role, backend)
        return indexes


def _signers(committee, header):
    _fixed(header, len(_HEADER) + (committee.size + 7) // 8)
    _require(header.startswith(_HEADER), "incorrect certificate header")
    bitmap = int.from_bytes(header[len(_HEADER):], "little")
    _require(bitmap.bit_length() <= committee.size and bitmap.bit_count() == committee.quorum,
             "incorrect certificate signers")
    return tuple(index for index in range(committee.size) if bitmap >> index & 1)


def _batches(indexes):
    return tuple(indexes[start:start + PAGE_VOTERS] for start in range(0, len(indexes), PAGE_VOTERS))


def _verify_page(batch, page, committee, transcript, role, backend):
    for position, index in enumerate(batch):
        keys = committee.credentials[index].keys()
        message = vote_message(transcript, role, index)
        offset = position * SIGNATURE_WIDTH
        for suite in SUITES:
            end = offset + ALGORITHMS[suite].signature_bytes
            signature = base64.b64encode(page[offset:end]).decode("ascii")
            _require(backend.verify(suite, keys[suite], signature, message), "invalid native PQ vote")
            offset = end


def _read_exact(reader, size):
    data = bytearray()
    while len(data) < size:
        remaining = size - len(data)
        received = reader.read(remaining)
        _require(type(received) is bytes and 0 < len(received) <= remaining, "truncated certificate stream")
        data.extend(received)
    return bytes(data)


def verify_wire(reader, committee, transcript, role, backend):
    """Consume one exact-quorum frame, buffering at most one signature page."""
    indexes = _signers(committee, _read_exact(reader, len(_HEADER) + (committee.size + 7) // 8))
    for batch in _batches(indexes):
        page = _read_exact(reader, len(batch) * SIGNATURE_WIDTH)
        _verify_page(batch, page, committee, transcript, role, backend)
    return indexes

def state_commitment(state):
    _require(type(state) is bytes and 1 <= len(state) <= MAX_STATE_BYTES, "invalid TEST handoff state size")
    return hashlib.sha384(_SCOPE + b"application-state\0" + state).digest()


@dataclass(frozen=True)
class Checkpoint:
    height: int
    state_root: bytes
    active: bytes
    predecessor: bytes
    governors: bytes

    def __post_init__(self):
        registry._integer(self.height, 0, registry.MAX_REVISION)
        for field in (self.state_root, self.active, self.predecessor, self.governors):
            _fixed(field, 48)

    def document(self):
        return {"height": self.height, "state_root": self.state_root.hex(), "active": self.active.hex(),
                "predecessor": self.predecessor.hex(), "governors": self.governors.hex()}

    @cached_property
    def digest(self):
        return _digest(b"checkpoint", self.document())


@dataclass(frozen=True)
class Handoff:
    previous: Checkpoint
    outgoing: Committee
    incoming: Committee
    governors: GovernorSet

    def __post_init__(self):
        old, new = self.outgoing.epoch, self.incoming.epoch
        _require(self.previous.active == self.outgoing.digest
                 and self.previous.governors == self.governors.digest, "wrong checkpoint authority")
        for suite in SUITES:
            governors = {member.keys()[suite] for member in self.governors.credentials}
            _require(not governors.intersection(member.keys()[suite] for committee in (self.outgoing, self.incoming)
                                                for member in committee.credentials),
                     "admission key also serves as a committee signing key")
        _require(old.network == new.network and old.snapshot.registry == new.snapshot.registry
                 and new.number == old.number + 1 and old.budget == new.budget,
                 "wrong network, epoch or horizon budget")
        _require(new.snapshot.revision >= old.snapshot.revision, "registry rollback")
        if new.snapshot.revision == old.snapshot.revision:
            _require(new.snapshot == old.snapshot, "registry equivocation at a retained revision")

    @cached_property
    def next(self):
        return Checkpoint(self.previous.height + 1, self.previous.state_root,
                          self.incoming.digest, self.previous.digest, self.governors.digest)

    @cached_property
    def transcript(self):
        return codec.canonical({"network": self.outgoing.epoch.network.hex(),
                                "prior": self.previous.digest.hex(), "successor": self.next.document(),
                                "from": self.outgoing.digest.hex(), "to": self.incoming.digest.hex()})

    def authorize(self, admission, backend):
        admission.verify(self.governors, self.transcript, ADMISSION, backend)

    def verify(self, admission, outgoing_certificate, incoming_certificate, backend):
        self.authorize(admission, backend)
        outgoing_certificate.verify(self.outgoing, self.transcript, OUTGOING, backend)
        incoming_certificate.verify(self.incoming, self.transcript, INCOMING, backend)
        return self.next


class Journal:
    """Per-role durable one-vote lock and keyless checkpoint floor for the TEST fixture."""

    def __init__(self, path, identity, pinned):
        self.identity = _fixed(identity, 32)
        self.db = sqlite3.connect(path)
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("CREATE TABLE IF NOT EXISTS floor ("
                                "id INTEGER PRIMARY KEY CHECK(id=1), identity BLOB, height INTEGER, anchor BLOB)")
                self.db.execute("CREATE TABLE IF NOT EXISTS votes ("
                                "height INTEGER, role TEXT, transcript BLOB, signatures BLOB,"
                                "PRIMARY KEY(height, role))")
                self.db.execute("CREATE TABLE IF NOT EXISTS retained_states ("
                                "root BLOB PRIMARY KEY, state BLOB NOT NULL) WITHOUT ROWID")
                self.db.execute("INSERT OR IGNORE INTO floor VALUES(1, ?, ?, ?)",
                                (identity, pinned.height, pinned.digest))
                self._expect(pinned)
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def _expect(self, checkpoint):
        row = self.db.execute("SELECT identity, height, anchor FROM floor WHERE id=1").fetchone()
        _require(row == (self.identity, checkpoint.height, checkpoint.digest), "wrong journal identity or checkpoint")

    def vote(self, handoff, role, keys, backend, *, admission, outgoing_certificate=None, state=None):
        _require(role in _ROLES, "invalid handoff role")
        committee = handoff.outgoing if role == OUTGOING else handoff.incoming
        identities = tuple(member.identity for member in committee.credentials)
        _require(self.identity in identities, "signer is ineligible for the requested phase")
        index = identities.index(self.identity)
        authorized = committee.credentials[index].keys()
        _require(type(keys) is dict and set(keys) == set(SUITES)
                 and all(keys[suite].public_key == authorized[suite] for suite in SUITES),
                 "signing credentials do not match the committee")
        handoff.authorize(admission, backend)
        if role == INCOMING:
            _require(isinstance(outgoing_certificate, Certificate), "incoming vote requires outgoing quorum")
            outgoing_certificate.verify(handoff.outgoing, handoff.transcript, OUTGOING, backend)
            _require(state_commitment(state) == handoff.previous.state_root, "incoming state does not match checkpoint")
        message = vote_message(handoff.transcript, role, index)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._expect(handoff.previous)
            row = self.db.execute("SELECT transcript, signatures FROM votes WHERE height=? AND role=?",
                                  (handoff.next.height, role)).fetchone()
            if row:
                _require(row[0] == message, "journal already sealed a different handoff")
                signatures = codec.loads(row[1])
            else:
                signatures = sign_message(backend, keys, message)
            _require(set(signatures) == set(SUITES) and all(
                backend.verify(suite, authorized[suite], signatures[suite], message) for suite in SUITES
            ), "invalid durable native signature")
            if role == INCOMING:
                self.db.execute("INSERT OR REPLACE INTO retained_states VALUES(?, ?)",
                                (handoff.previous.state_root, state))
            if row is None:
                self.db.execute("INSERT INTO votes VALUES(?, ?, ?, ?)",
                                (handoff.next.height, role, message, codec.canonical(signatures)))
            return index, signatures

    def advance(self, handoff, admission, outgoing, incoming, backend):
        result = handoff.verify(admission, outgoing, incoming, backend)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._expect(handoff.previous)
            self.db.execute("UPDATE floor SET height=?, anchor=? WHERE id=1", (result.height, result.digest))
        return result
