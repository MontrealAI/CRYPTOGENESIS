"""Authenticated equal-weight validator slots for an isolated TEST registry."""

import hashlib
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

CAPACITY = 10**12
DEPTH = (CAPACITY - 1).bit_length()
MAX_COMMITTEE = 1024
MAX_BATCH = 512
MAX_REVISION = (1 << 63) - 1
_NAMESPACE = b"SOVEREIGN/TEST/VALIDATOR-REGISTRY/v1/"
_PROOF_MAGIC = b"SVR1"


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside registry profile")
    return value


def _bytes(value, size):
    if type(value) is not bytes or len(value) != size:
        raise ValueError("invalid fixed-width registry field")
    return value


def _u64(value):
    return value.to_bytes(8, "big")


def _hash(label, *fields):
    return hashlib.sha256(_NAMESPACE + label + b"\0" + b"".join(fields)).digest()


@dataclass(frozen=True)
class Node:
    digest: bytes
    count: int


def _branch(level, left, right):
    return Node(
        _hash(b"branch", bytes([level]), _u64(left.count), left.digest,
              _u64(right.count), right.digest),
        left.count + right.count,
    )


_EMPTY = [Node(_hash(b"empty"), 0)]
for _level in range(1, DEPTH + 1):
    _EMPTY.append(_branch(_level, _EMPTY[-1], _EMPTY[-1]))
_EMPTY = tuple(_EMPTY)


def _leaf(slot, identity):
    if identity is None:
        return _EMPTY[0]
    return Node(_hash(b"leaf", _u64(slot), _bytes(identity, 32)), 1)


@dataclass(frozen=True)
class Snapshot:
    registry: bytes
    revision: int
    root: Node

    def __post_init__(self):
        _bytes(self.registry, 32)
        _integer(self.revision, 0, MAX_REVISION)
        _check_node(self.root, DEPTH, 0)

    @property
    def digest(self):
        return _hash(b"snapshot", self.registry, _u64(self.revision),
                     _u64(self.root.count), self.root.digest)


@dataclass(frozen=True)
class Sibling:
    level: int
    node: Node


@dataclass(frozen=True)
class Proof:
    slot: int
    identity: bytes | None
    siblings: tuple[Sibling, ...]

    def encode(self):
        _integer(self.slot, 0, CAPACITY - 1)
        _check_path(self.slot, 0, self.siblings)
        identity = b"" if self.identity is None else _bytes(self.identity, 32)
        return (_PROOF_MAGIC + _u64(self.slot) + bytes([len(identity)]) + identity
                + b"".join(bytes([s.level]) + _u64(s.node.count) + s.node.digest
                           for s in self.siblings))

    @classmethod
    def decode(cls, data):
        if (type(data) is not bytes or not 13 <= len(data) <= 45 + DEPTH * 41
                or data[:4] != _PROOF_MAGIC or data[12] not in (0, 32)):
            raise ValueError("invalid registry proof framing")
        offset = 13 + data[12]
        if offset > len(data) or (len(data) - offset) % 41:
            raise ValueError("invalid registry proof length")
        siblings = tuple(
            Sibling(data[i], Node(data[i + 9:i + 41], int.from_bytes(data[i + 1:i + 9], "big")))
            for i in range(offset, len(data), 41)
        )
        proof = cls(int.from_bytes(data[4:12], "big"), data[13:offset] or None, siblings)
        _integer(proof.slot, 0, CAPACITY - 1)
        _check_path(proof.slot, 0, proof.siblings)
        return proof


def _check_node(node, level, index):
    _bytes(node.digest, 32)
    capacity = max(0, min(1 << level, CAPACITY - (index << level)))
    _integer(node.count, 0, capacity)
    if (node.count == 0) != (node.digest == _EMPTY[level].digest):
        raise ValueError("noncanonical empty registry subtree")


def _check_path(index, height, siblings):
    if type(siblings) is not tuple or len(siblings) > DEPTH - height:
        raise ValueError("invalid registry path size")
    previous = height - 1
    for sibling in siblings:
        level = _integer(sibling.level, previous + 1, DEPTH - 1)
        _check_node(sibling.node, level, (index >> (level - height)) ^ 1)
        if not sibling.node.count:
            raise ValueError("explicit empty registry sibling")
        previous = level


def _ascend(snapshot, node, index, height, siblings):
    _check_node(node, height, index)
    _check_path(index, height, siblings)
    by_level = {s.level: s.node for s in siblings}
    before = 0
    for level in range(height, DEPTH):
        sibling = by_level.get(level, _EMPTY[level])
        if index & 1:
            before += sibling.count
            node = _branch(level + 1, sibling, node)
        else:
            node = _branch(level + 1, node, sibling)
        index >>= 1
    if node != snapshot.root:
        raise ValueError("proof does not match the pinned registry root")
    return before


def verify_proof(snapshot, proof):
    """Verify inclusion or absence and return the number of eligible slots before it."""
    slot = _integer(proof.slot, 0, CAPACITY - 1)
    return _ascend(snapshot, _leaf(slot, proof.identity), slot, 0, proof.siblings)


@dataclass(frozen=True)
class Partition:
    height: int
    index: int
    root: Node
    siblings: tuple[Sibling, ...]


def _partition_bounds(height, index):
    _integer(height, 0, DEPTH)
    return _integer(index, 0, (CAPACITY - 1) >> height) << height


def verify_partition(snapshot, partition):
    """Authenticate a partition root and return its first eligible rank."""
    _partition_bounds(partition.height, partition.index)
    return _ascend(snapshot, partition.root, partition.index, partition.height, partition.siblings)


def reconstruct_partition(height, index, records):
    """Compute a partition root from its ordered (slot, identity) records."""
    first = _partition_bounds(height, index)
    last = min(CAPACITY, first + (1 << height)) - 1
    nodes = {}
    identities = set()
    for slot, identity in records:
        _integer(slot, first, last)
        _bytes(identity, 32)
        if identity in identities:
            raise ValueError("duplicate registry identity in partition")
        nodes[slot] = _leaf(slot, identity)
        identities.add(identity)
        first = slot + 1
    for level in range(height):
        nodes = {
            parent: _branch(level + 1, nodes.get(2 * parent, _EMPTY[level]),
                            nodes.get(2 * parent + 1, _EMPTY[level]))
            for parent in {slot >> 1 for slot in nodes}
        }
    return nodes.get(index, _EMPTY[height])


class Registry:
    """Local materializer. Callers independently authenticate snapshots and changes."""

    def __init__(self, path: Path, registry: bytes):
        self.registry = _bytes(registry, 32)
        self.db = sqlite3.connect(path)
        try:
            with self._transaction(write=True):
                self.db.execute("CREATE TABLE IF NOT EXISTS registry_metadata ("
                                "singleton INTEGER PRIMARY KEY CHECK(singleton = 1),"
                                "registry BLOB NOT NULL, revision INTEGER NOT NULL)")
                self.db.execute("CREATE TABLE IF NOT EXISTS registry_identities ("
                                "slot INTEGER PRIMARY KEY, identity BLOB NOT NULL UNIQUE)")
                self.db.execute("CREATE TABLE IF NOT EXISTS registry_nodes ("
                                "level INTEGER, position INTEGER, digest BLOB NOT NULL,"
                                "count INTEGER NOT NULL, PRIMARY KEY(level, position)) WITHOUT ROWID")
                self.db.execute("INSERT OR IGNORE INTO registry_metadata VALUES (1, ?, 0)", (registry,))
                self._snapshot()
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    @contextmanager
    def _transaction(self, *, write=False):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield

    def _node(self, level, position):
        row = self.db.execute("SELECT digest, count FROM registry_nodes WHERE level=? AND position=?",
                              (level, position)).fetchone()
        return Node(*row) if row else _EMPTY[level]

    def _snapshot(self):
        registry, revision = self.db.execute(
            "SELECT registry, revision FROM registry_metadata WHERE singleton=1"
        ).fetchone()
        if registry != self.registry:
            raise ValueError("wrong registry namespace")
        return Snapshot(registry, revision, self._node(DEPTH, 0))

    def snapshot(self):
        with self._transaction():
            return self._snapshot()

    def _require(self, expected):
        if self._snapshot() != expected:
            raise ValueError("registry snapshot changed")

    def _identity(self, slot):
        row = self.db.execute("SELECT identity FROM registry_identities WHERE slot=?", (slot,)).fetchone()
        return row[0] if row else None

    def _update(self, slot, identity):
        if identity is None:
            cursor = self.db.execute("DELETE FROM registry_identities WHERE slot=?", (slot,))
            if not cursor.rowcount:
                raise ValueError("cannot revoke an absent validator")
        else:
            try:
                self.db.execute("INSERT INTO registry_identities VALUES (?, ?)", (slot, identity))
            except sqlite3.IntegrityError as exc:
                raise ValueError("duplicate registry slot or identity") from exc
        node = _leaf(slot, identity)
        for level in range(DEPTH + 1):
            if node.count:
                self.db.execute("INSERT OR REPLACE INTO registry_nodes VALUES (?, ?, ?, ?)",
                                (level, slot, node.digest, node.count))
            else:
                self.db.execute("DELETE FROM registry_nodes WHERE level=? AND position=?", (level, slot))
            if level < DEPTH:
                sibling = self._node(level, slot ^ 1)
                left, right = (sibling, node) if slot & 1 else (node, sibling)
                node = _branch(level + 1, left, right)
                slot >>= 1

    def apply(self, expected, changes):
        """Atomically apply a bounded ordered list of pre-authorized TEST changes."""
        if type(changes) not in (tuple, list) or not 1 <= len(changes) <= MAX_BATCH:
            raise ValueError("invalid registry mutation batch size")
        with self._transaction(write=True):
            self._require(expected)
            revision = _integer(expected.revision + 1, 1, MAX_REVISION)
            for slot, identity in changes:
                _integer(slot, 0, CAPACITY - 1)
                if identity is not None:
                    _bytes(identity, 32)
                self._update(slot, identity)
            self.db.execute("UPDATE registry_metadata SET revision=? WHERE singleton=1", (revision,))
            return self._snapshot()

    def _path(self, height, index):
        siblings = []
        for level in range(height, DEPTH):
            sibling = self._node(level, index ^ 1)
            if sibling.count:
                siblings.append(Sibling(level, sibling))
            index >>= 1
        return tuple(siblings)

    def prove(self, expected, slot):
        _integer(slot, 0, CAPACITY - 1)
        with self._transaction():
            self._require(expected)
            proof = Proof(slot, self._identity(slot), self._path(0, slot))
            verify_proof(expected, proof)
            return proof

    def prove_rank(self, expected, rank):
        _integer(rank, 0, expected.root.count - 1)
        with self._transaction():
            self._require(expected)
            index, remaining = 0, rank
            siblings = []
            for level in reversed(range(DEPTH)):
                left_index = 2 * index
                left = self._node(level, left_index)
                if remaining < left.count:
                    index, sibling = left_index, self._node(level, left_index + 1)
                else:
                    remaining -= left.count
                    index, sibling = left_index + 1, left
                if sibling.count:
                    siblings.append(Sibling(level, sibling))
            proof = Proof(index, self._identity(index), tuple(reversed(siblings)))
            if proof.identity is None or verify_proof(expected, proof) != rank:
                raise ValueError("inconsistent registry rank")
            return proof

    def prove_partition(self, expected, height, index):
        _partition_bounds(height, index)
        with self._transaction():
            self._require(expected)
            proof = Partition(height, index, self._node(height, index), self._path(height, index))
            verify_partition(expected, proof)
            return proof


def sample_ranks(population, size, snapshot_digest, epoch, duty, seed):
    """Uniform ordered sample under a uniform hash-stream model and an unbiased seed."""
    _integer(population, 1, CAPACITY)
    _integer(size, 1, min(population, MAX_COMMITTEE))
    _integer(epoch, 0, MAX_REVISION)
    domain = _hash(b"committee", _bytes(snapshot_digest, 32), _u64(population), _u64(size),
                   _u64(epoch), _bytes(duty, 32), _bytes(seed, 32))
    swaps = {}
    selected = []
    for remaining in range(population, population - size, -1):
        ceiling = 2**64 - (2**64 % remaining)
        for attempt in range(128):
            draw = int.from_bytes(_hash(b"draw", domain, _u64(remaining), bytes([attempt]))[:8], "big")
            if draw < ceiling:
                break
        else:
            raise ValueError("registry committee draw exhausted")
        position = draw % remaining
        selected.append(swaps.get(position, position))
        tail = remaining - 1
        tail_rank = swaps.pop(tail, tail)
        if position != tail:
            swaps[position] = tail_rank
    return tuple(selected)


def committee_ranks(snapshot, size, epoch, duty, seed):
    return sample_ranks(snapshot.root.count, size, snapshot.digest, epoch, duty, seed)


def verify_committee(snapshot, size, epoch, duty, seed, proofs):
    """Verify ordered assignments using a pinned snapshot and externally agreed seed."""
    ranks = committee_ranks(snapshot, size, epoch, duty, seed)
    if type(proofs) is not tuple or len(proofs) != size:
        raise ValueError("incomplete committee proof set")
    identities = set()
    for rank, proof in zip(ranks, proofs, strict=True):
        if proof.identity is None or verify_proof(snapshot, proof) != rank or proof.identity in identities:
            raise ValueError("ineligible, duplicate or misordered committee member")
        identities.add(proof.identity)
    return tuple(proof.identity for proof in proofs)
