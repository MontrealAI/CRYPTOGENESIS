"""Immutable authenticated Patricia tree for nonzero EVM storage words."""

from collections.abc import Mapping
from dataclasses import dataclass
import re

from .codec import MAX_INT, digest


BITS = 256
NODE_DOMAIN = "ledger-evm-storage-slot-node-v1"
EMPTY_KIND = "evm-slot-tree-empty-v1"
LEAF_KIND = "evm-slot-tree-leaf-v1"
BRANCH_KIND = "evm-slot-tree-branch-v1"
_WORD = re.compile(r"[0-9a-f]{64}")
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
_ZERO = "0" * 64


def node_digest(document):
    return digest(NODE_DOMAIN, document)


EMPTY_ROOT = node_digest({"kind": EMPTY_KIND})


def is_node(document):
    return type(document) is dict and document.get("kind") in (LEAF_KIND, BRANCH_KIND)


def _slot(value):
    if type(value) is not str or not _WORD.fullmatch(value):
        raise ValueError("EVM storage slot must be a lowercase 256-bit word")
    return int(value, 16)


def _nonzero_word(value):
    if type(value) is not str or not _WORD.fullmatch(value) or value == _ZERO:
        raise ValueError("EVM storage value must be a nonzero lowercase 256-bit word")
    return value


def _count(value, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_INT:
        raise ValueError("invalid authenticated EVM slot count")
    return value


def _commitment(value):
    if type(value) is not str or not _COMMITMENT.fullmatch(value):
        raise ValueError("invalid EVM storage tree commitment")
    return value


def _first_difference(left, right):
    return BITS - (left ^ right).bit_length()


def _side(key, bit):
    return (key >> (BITS - bit - 1)) & 1


@dataclass(frozen=True, slots=True)
class _Node:
    root: str
    count: int
    first: int
    last: int
    bit: int
    value: str | None = None
    left: "_Node | None" = None
    right: "_Node | None" = None

    def wire(self):
        if self.bit == BITS:
            return _leaf_record(self.first, self.value)
        return _branch_record(self.bit, self.count, self.left.root, self.right.root)


def _leaf_record(key, value):
    return {"kind": LEAF_KIND, "slot": f"{key:064x}", "value": value}


def _branch_record(bit, count, left, right):
    return {"kind": BRANCH_KIND, "bit": bit, "count": count, "left": left, "right": right}


def _leaf(key, value):
    return _Node(node_digest(_leaf_record(key, value)), 1, key, key, BITS, value)


def _branch(left, right):
    if left.last >= right.first:
        raise ValueError("EVM storage tree branches overlap or are unordered")
    bit = _first_difference(left.first, right.last)
    if _side(left.last, bit) or not _side(right.first, bit):
        raise ValueError("EVM storage tree does not branch at its first distinguishing bit")
    count = _count(left.count + right.count, 2)
    root = node_digest(_branch_record(bit, count, left.root, right.root))
    return _Node(root, count, left.first, right.last, bit, left=left, right=right)


def _write(node, key, value):
    if node is None:
        return None if value is None else _leaf(key, value)
    if node.bit == BITS and node.first == key:
        if node.value == value:
            return node
        return None if value is None else _leaf(key, value)
    divergence = _first_difference(node.first, key)
    if divergence < node.bit:
        if value is None:
            return node
        fresh = _leaf(key, value)
        return _branch(node, fresh) if _side(key, divergence) else _branch(fresh, node)
    if _side(key, node.bit):
        updated = _write(node.right, key, value)
        if updated is node.right:
            return node
        return node.left if updated is None else _branch(node.left, updated)
    updated = _write(node.left, key, value)
    if updated is node.left:
        return node
    return node.right if updated is None else _branch(updated, node.right)


@dataclass(frozen=True, slots=True, eq=False)
class SlotTree:
    """Persistent tree. Each query/update follows at most 256 binary branches."""

    _root: _Node | None = None

    @classmethod
    def from_slots(cls, slots):
        if not isinstance(slots, Mapping):
            raise ValueError("EVM slots must be a mapping")
        tree = cls()
        for slot, value in slots.items():
            tree = tree.write(slot, _nonzero_word(value))
        return tree

    @property
    def root(self):
        return self._root.root if self._root else EMPTY_ROOT

    def __len__(self):
        return self._root.count if self._root else 0

    def __deepcopy__(self, memo):
        return self

    def __eq__(self, other):
        if type(other) is not SlotTree:
            return NotImplemented
        return self.root == other.root

    def __hash__(self):
        return hash(self.root)

    def get(self, slot, default=None):
        key = _slot(slot)
        node = self._root
        while node is not None and node.bit < BITS:
            node = node.right if _side(key, node.bit) else node.left
        return node.value if node is not None and node.first == key else default

    def write(self, slot, value):
        key = _slot(slot)
        if value is not None:
            _nonzero_word(value)
        updated = _write(self._root, key, value)
        return self if updated is self._root else SlotTree(updated)

    def proof(self, slot):
        """Return the addressed path, ending with its leaf for presence or absence."""
        key = _slot(slot)
        path = []
        node = self._root
        while node is not None:
            path.append(node.wire())
            if node.bit == BITS:
                break
            node = node.right if _side(key, node.bit) else node.left
        return path

    def objects(self):
        """Stream reachable immutable node documents for a complete snapshot."""
        pending = [] if self._root is None else [self._root]
        while pending:
            node = pending.pop()
            yield node.root, node.wire()
            if node.bit < BITS:
                pending.extend((node.right, node.left))


def _checked(document, expected):
    if not is_node(document):
        raise ValueError("invalid EVM storage tree node kind")
    if document["kind"] == LEAF_KIND:
        if document.keys() != {"kind", "slot", "value"}:
            raise ValueError("invalid EVM storage leaf fields")
        _slot(document["slot"])
        _nonzero_word(document["value"])
    else:
        if (document.keys() != {"kind", "bit", "count", "left", "right"}
                or type(document["bit"]) is not int or not 0 <= document["bit"] < BITS):
            raise ValueError("invalid EVM storage branch fields")
        _count(document["count"], 2)
        left, right = _commitment(document["left"]), _commitment(document["right"])
        if left == right or EMPTY_ROOT in (left, right):
            raise ValueError("invalid EVM storage branch children")
    if node_digest(document) != expected:
        raise ValueError("EVM storage node differs from the authenticated commitment")
    return document


def restore(root, count, fetch):
    """Restore a complete tree, authenticating each node, exact count and shape."""
    _commitment(root)
    _count(count)
    if root == EMPTY_ROOT:
        if count:
            raise ValueError("empty EVM storage commitment has a nonempty count")
        return SlotTree()
    remaining = 2 * count - 1

    def visit(commitment, previous_bit, maximum_count):
        nonlocal remaining
        if remaining <= 0 or maximum_count < 1:
            raise ValueError("EVM storage tree exceeds its authenticated object count")
        remaining -= 1
        document = _checked(fetch(commitment), commitment)
        if document["kind"] == LEAF_KIND:
            return _leaf(_slot(document["slot"]), document["value"])
        bit, claimed = document["bit"], document["count"]
        if bit <= previous_bit or claimed > maximum_count:
            raise ValueError("EVM storage tree branch exceeds its authenticated shape")
        left = visit(document["left"], bit, claimed - 1)
        right = visit(document["right"], bit, claimed - left.count)
        branch = _branch(left, right)
        if branch.root != commitment:
            raise ValueError("EVM storage tree branch has a noncanonical shape or count")
        return branch

    restored = visit(root, -1, count)
    if remaining or restored.count != count:
        raise ValueError("EVM storage tree count differs from the authenticated index")
    return SlotTree(restored)


def verify_proof(root, slot, nodes, *, count=None):
    """Authenticate one word or prove absence against a trusted slot-tree root."""
    _commitment(root)
    key = _slot(slot)
    if count is not None:
        _count(count)
    if type(nodes) is not list or len(nodes) > BITS + 1:
        raise ValueError("invalid EVM storage proof length")
    if root == EMPTY_ROOT:
        if nodes or count not in (None, 0):
            raise ValueError("invalid proof of empty EVM storage")
        return None
    direction = []
    expected, previous_bit, ceiling = root, -1, MAX_INT
    for document in nodes:
        document = _checked(document, expected)
        if document["kind"] == LEAF_KIND:
            found = _slot(document["slot"])
            if (len(nodes) != len(direction) + 1 or not ceiling
                    or (not direction and count not in (None, 1))
                    or any(_side(found, bit) != side for bit, side in direction)):
                raise ValueError("invalid EVM storage proof leaf path")
            return document["value"] if found == key else None
        bit, claimed = document["bit"], document["count"]
        if (bit <= previous_bit or claimed > ceiling
                or (not direction and count is not None and claimed != count)):
            raise ValueError("invalid EVM storage proof branch path")
        side = _side(key, bit)
        direction.append((bit, side))
        expected, previous_bit, ceiling = document["right" if side else "left"], bit, claimed - 1
    raise ValueError("EVM storage proof omits the authenticated leaf")
