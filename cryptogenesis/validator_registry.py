"""Counted active validator commitments and bounded, verifiable committee draws."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256, sha3_256
import re

from .codec import MAX_INT, canonical, digest


ROLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")
PIN = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
SEED = re.compile(r"[0-9a-f]{64}")
MEMBER_FIELDS = ("role", "signing_policy", "operator", "fault_domain", "transport", "enrollment")
MEMBER_DOMAIN = "native-validator-registry-member-v1"
BRANCH_DOMAIN = "native-validator-registry-branch-v1"
EMPTY = digest("native-validator-registry-empty-v1", {})
MAX_COMMITTEE_SIZE = 128


def _matches(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def member_commitment(record):
    if (type(record) is not dict or record.keys() != set(MEMBER_FIELDS)
            or not _matches(record["role"], ROLE)
            or any(not _matches(record[field], PIN) for field in MEMBER_FIELDS[1:])):
        raise ValueError("validator requires its exact role and reviewed commitments")
    return digest(MEMBER_DOMAIN, record)


def _slot(role):
    return int.from_bytes(sha256(role.encode("ascii")).digest(), "big")


@dataclass(frozen=True, slots=True)
class _Leaf:
    key: int
    fields: tuple[str, ...]
    commitment: str
    count: int = 1

    def record(self):
        return dict(zip(MEMBER_FIELDS, self.fields, strict=True))


@dataclass(frozen=True, slots=True)
class _Branch:
    key: int
    bit: int
    left: _Branch | _Leaf
    right: _Branch | _Leaf
    commitment: str
    count: int


def _branch_hash(bit, left_count, left, right_count, right):
    return digest(BRANCH_DOMAIN, [bit, left_count, left, right_count, right])


def _branch(bit, left, right):
    commitment = _branch_hash(bit, left.count, left.commitment, right.count, right.commitment)
    return _Branch(left.key, bit, left, right, commitment, left.count + right.count)


def _leaf(record):
    commitment = member_commitment(record)
    return _Leaf(_slot(record["role"]), tuple(record[field] for field in MEMBER_FIELDS), commitment)


def _insert(node, member):
    if node is None:
        return member
    split = (node.key ^ member.key).bit_length() - 1
    if isinstance(node, _Branch) and split <= node.bit:
        if member.key & (1 << node.bit):
            return _branch(node.bit, node.left, _insert(node.right, member))
        return _branch(node.bit, _insert(node.left, member), node.right)
    if split < 0:
        raise ValueError("validator role is already active or its registry slot collides")
    if member.key & (1 << split):
        return _branch(split, node, member)
    return _branch(split, member, node)


def _replace(node, role, key, previous, replacement):
    if node is None:
        raise ValueError("validator is absent from the active registry")
    if isinstance(node, _Leaf):
        if node.key != key or node.fields[0] != role or node.commitment != previous:
            raise ValueError("validator or its retained predecessor differs from the active registry")
        return replacement
    left, right = node.left, node.right
    if key & (1 << node.bit):
        right = _replace(right, role, key, previous, replacement)
    else:
        left = _replace(left, role, key, previous, replacement)
    if left is None or right is None:
        return left if right is None else right
    return _branch(node.bit, left, right)


@dataclass(frozen=True, slots=True)
class ValidatorRegistry:
    """Persistent hash-ordered registry. Each edit rebuilds a single compact path."""

    _root: _Branch | _Leaf | None = None

    @property
    def summary(self):
        node = self._root
        return {"count": 0, "root": EMPTY} if node is None else {"count": node.count, "root": node.commitment}

    def add(self, record):
        if self._root is not None and self._root.count >= MAX_INT:
            raise ValueError("validator population exceeds the registry wire bound")
        return ValidatorRegistry(_insert(self._root, _leaf(record)))

    def replace(self, record, previous):
        member = _leaf(record)
        if not _matches(previous, PIN):
            raise ValueError("expected the validator's retained predecessor commitment")
        return ValidatorRegistry(_replace(self._root, record["role"], member.key, previous, member))

    def retire(self, role, previous):
        if not _matches(role, ROLE) or not _matches(previous, PIN):
            raise ValueError("expected the validator role and retained predecessor commitment")
        return ValidatorRegistry(_replace(self._root, role, _slot(role), previous, None))

    def prove(self, ordinal):
        node = self._root
        if node is None or not _integer(ordinal, 0, node.count - 1):
            raise ValueError("validator ordinal falls outside the active population")
        path = []
        offset = ordinal
        while isinstance(node, _Branch):
            if offset < node.left.count:
                sibling, child = node.right, node.left
            else:
                offset -= node.left.count
                sibling, child = node.left, node.right
            path.append([node.bit, sibling.count, sibling.commitment])
            node = child
        return {"ordinal": ordinal, "member": node.record(), "path": path}

    def prove_role(self, role):
        """Prove the search result for an existing role or the leaf reached for an absent role."""
        if not _matches(role, ROLE):
            raise ValueError("invalid validator role")
        node, path, rank, slot = self._root, [], 0, _slot(role)
        if node is None:
            return None
        while isinstance(node, _Branch):
            if slot & (1 << node.bit):
                rank += node.left.count
                sibling, child = node.left, node.right
            else:
                sibling, child = node.right, node.left
            path.append([node.bit, sibling.count, sibling.commitment])
            node = child
        return {"ordinal": rank, "member": node.record(), "path": path}


def _population(summary):
    if (type(summary) is not dict or summary.keys() != {"count", "root"}
            or not _integer(summary["count"], 0, MAX_INT) or not _matches(summary["root"], PIN)
            or (summary["root"] == EMPTY) != (summary["count"] == 0)):
        raise ValueError("invalid active registry commitment")
    return summary["count"]


def verify_member(summary, proof, ordinal):
    population = _population(summary)
    if (type(proof) is not dict or proof.keys() != {"ordinal", "member", "path"}
            or not _integer(ordinal, 0, population - 1)
            or type(proof["ordinal"]) is not int or proof["ordinal"] != ordinal
            or type(proof["path"]) is not list or len(proof["path"]) > 256):
        raise ValueError("invalid active validator rank proof")
    member = _leaf(proof["member"])
    count, commitment, rank, previous_bit = 1, member.commitment, 0, -1
    for branch in reversed(proof["path"]):
        if type(branch) is not list or len(branch) != 3:
            raise ValueError("invalid registry proof branch")
        bit, sibling_count, sibling = branch
        if (not _integer(bit, previous_bit + 1, 255) or not _integer(sibling_count, 1, population - count)
                or not _matches(sibling, PIN)):
            raise ValueError("invalid registry split or sibling commitment")
        if member.key & (1 << bit):
            rank += sibling_count
            commitment = _branch_hash(bit, sibling_count, sibling, count, commitment)
        else:
            commitment = _branch_hash(bit, count, commitment, sibling_count, sibling)
        count += sibling_count
        previous_bit = bit
    if (count, commitment, rank) != (population, summary["root"], ordinal):
        raise ValueError("proof does not reproduce the active registry and selected ordinal")
    return member.record()


def _attach(bit, slot, local, sibling):
    left, right = (sibling, local) if slot & (1 << bit) else (local, sibling)
    return left[0] + right[0], _branch_hash(bit, *left, *right)


def update_commitment(summary, proof, *, role, previous, record):
    """Verify one edit from a pinned predecessor without reading the remaining registry."""
    population = _population(summary)
    if (not _matches(role, ROLE) or (previous is None and record is None)
            or (previous is not None and not _matches(previous, PIN))):
        raise ValueError("invalid registry mutation")
    incoming = None if record is None else _leaf(record)
    if incoming is not None and incoming.fields[0] != role:
        raise ValueError("registry mutation cannot substitute the selected role")
    if not population:
        if proof is not None or previous is not None or incoming is None:
            raise ValueError("an empty registry permits only its first enrollment")
        return {"count": 1, "root": incoming.commitment}
    if type(proof) is not dict:
        raise ValueError("registry mutation requires a predecessor path")
    reached = _leaf(verify_member(summary, proof, proof.get("ordinal")))
    path = proof["path"]
    if previous is None:
        if population == MAX_INT or reached.key == incoming.key:
            raise ValueError("registry rejects a duplicate enrollment or an overfull population")
        split = (reached.key ^ incoming.key).bit_length() - 1
        if any((reached.key ^ incoming.key) & (1 << bit) for bit, _, _ in path):
            raise ValueError("registry non-inclusion proof follows a different search path")
        local = reached.count, reached.commitment
        for bit, count, value in reversed(path):
            if split is not None and split < bit:
                local = _attach(split, reached.key, local, (1, incoming.commitment))
                split = None
            local = _attach(bit, reached.key, local, (count, value))
        if split is not None:
            local = _attach(split, reached.key, local, (1, incoming.commitment))
    else:
        if reached.fields[0] != role or reached.commitment != previous:
            raise ValueError("registry mutation differs from its exact predecessor")
        local = None if incoming is None else (1, incoming.commitment)
        for bit, count, value in reversed(path):
            sibling = count, value
            # Removing a leaf collapses its nearest branch in the compact tree.
            local = sibling if local is None else _attach(bit, reached.key, local, sibling)
        if local is None:
            return {"count": 0, "root": EMPTY}
    return {"count": local[0], "root": local[1]}


def _unbiased_draw(scope, draw, bound):
    maximum = 1 << 256
    upper = maximum - maximum % bound
    for attempt in range(8):
        key = scope + draw.to_bytes(2, "big") + attempt.to_bytes(1, "big")
        value = int.from_bytes(sha3_256(key).digest(), "big")
        if value < upper:
            return value % bound
    raise ValueError("committee sampling exceeded its deterministic rejection bound")


def outgoing_ordinals(summary, eligible, outgoing):
    """Convert the certified active seats to full-tree ranks in registry slot order."""
    slots = sorted((_slot(role), role) for role in eligible)
    blocked = set(outgoing)
    if (len(slots) != _population(summary) or len({k for k, _ in slots}) != len(slots)
            or not blocked or not blocked.issubset(role for _, role in slots)):
        raise ValueError("inconsistent eligible registry or outgoing committee")
    return tuple(i for i, (_, role) in enumerate(slots) if role in blocked)


def _lift(ordinal, excluded):
    """Order-preserving bijection from the compact sample to the unmodified registry."""
    for blocked in excluded:
        if ordinal < blocked:
            break
        ordinal += 1
    return ordinal


def committee_ordinals(summary, size, *, chain_id, parent, policy, epoch, seed, excluded=(), priority=()):
    """Draw without replacement. The caller supplies already authenticated entropy and anchors."""
    population = _population(summary)
    if (not _integer(size, 4, min(population, MAX_COMMITTEE_SIZE)) or not _integer(epoch, 1, MAX_INT)
            or any(not _matches(value, PIN) for value in (chain_id, parent, policy)) or not _matches(seed, SEED)):
        raise ValueError("invalid enrolled committee bounds, anchors or entropy")
    if (type(excluded) is not tuple or len(excluded) > MAX_COMMITTEE_SIZE
            or any(not _integer(i, 0, population - 1) for i in excluded)
            or tuple(sorted(set(excluded))) != excluded or population - len(excluded) < size):
        raise ValueError("invalid exclusions or insufficient eligible standby validators")
    # The old byte domain is unchanged when exclusion is not enrolled.
    inputs = {
        "chain_id": chain_id, "parent": parent, "policy": policy, "epoch": epoch,
        "seed": seed, "registry": summary, "size": size,
    }
    domain = b"CRYPTOGENESIS/validator-registry-draw/v1\x00"
    if excluded:
        domain = b"CRYPTOGENESIS/validator-registry-standby-draw/v1\x00"
        inputs["excluded"] = list(excluded)
        population -= len(excluded)
    scope = domain + canonical(inputs) + b"\x00"
    if (type(priority) is not tuple or (priority and excluded)
            or any(not _integer(i, 0, population - 1) for i in priority)
            or tuple(sorted(set(priority))) != priority):
        raise ValueError("invalid outstanding TEST duty population")
    if priority:
        # One sample. Finish a partial cohort with random seats from its
        # complement. All ranks still point to the original committed tree.
        scope = b"CRYPTOGENESIS/validator-registry-coverage/v1\x00" + canonical(
            {**inputs, "outstanding": list(priority)}) + b"\x00"
        if len(priority) >= size:
            return tuple(priority[i] for i in _sample(scope, len(priority), size))
        others = _sample(scope, population - len(priority), size - len(priority))
        return tuple(sorted((*priority, *(_lift(i, priority) for i in others))))
    return tuple(_lift(i, excluded) for i in _sample(scope, population, size))


def _sample(scope, population, size):
    selected = set()
    for draw, boundary in enumerate(range(population - size, population)):
        ordinal = _unbiased_draw(scope, draw, boundary + 1)
        selected.add(boundary if ordinal in selected else ordinal)
    return tuple(sorted(selected))


def verify_committee(summary, proofs, *, size, chain_id, parent, policy, epoch, seed, minimum_domains, excluded=(), priority=()):
    """Verify every sampled rank and reject committees outside the reviewed fault bound."""
    ordinals = committee_ordinals(summary, size, chain_id=chain_id, parent=parent, policy=policy,
                                  epoch=epoch, seed=seed, excluded=excluded, priority=priority)
    if type(proofs) not in (tuple, list) or len(proofs) != size or not _integer(minimum_domains, 1, size):
        raise ValueError("committee requires exact proofs and a reviewed domain bound")
    members = tuple(verify_member(summary, proof, ordinal) for proof, ordinal in zip(proofs, ordinals, strict=True))
    fault_budget = (size - 1) // 3
    domains = Counter(member["fault_domain"] for member in members)
    # Stable independently enrolled operator IDs can span multiple seat-specific enrollment records.
    operators = Counter(member["operator"] for member in members)
    if (len(domains) < minimum_domains or max(domains.values()) > fault_budget
            or max(operators.values()) > fault_budget):
        raise ValueError("sampled committee exceeds the reviewed fault concentration bound")
    return members
