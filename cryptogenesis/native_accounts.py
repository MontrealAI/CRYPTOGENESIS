"""Canonical, copy-on-write accounts for the governed valueless writer."""

from collections.abc import Mapping, MutableMapping
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256

from .codec import MAX_INT, digest


COMPONENT = "account-state"
IMPLEMENTATION = "radix-native-accounts-v1"
NODE_DOMAIN = "ledger-native-account-node-v1"
BUCKET = 16
DEPTH = 64


def reservation(state):
    installed = state.get("evolution_registry", {}).get("active", {}).get(COMPONENT)
    if installed is not None:
        terms = installed.get("reservation") if type(installed) is dict else None
        if (type(terms) is not dict or set(terms) != {"accounts"}
                or type(terms["accounts"]) is not int or not 1 <= terms["accounts"] <= MAX_INT
                or installed.get("implementation") != IMPLEMENTATION):
            raise ValueError("unsupported native account representation")
        return terms["accounts"]
    return None


def specification(terms):
    from .ledger import _integer, _object

    _object(terms, {"accounts"}, "native account reservation")
    _integer(terms["accounts"], 1, MAX_INT, "native account reservation")
    return digest("native-account-reservation-v1", {
        "implementation": IMPLEMENTATION, "path": "sha256-of-ascii-identity",
        "bucket": BUCKET, "depth": DEPTH, "commitment": NODE_DOMAIN, "reservation": terms,
    })


def validate_edge(prior, successor):
    from .evolution_transitions import STORAGE_V1, STORAGE_V2
    from .ledger import LedgerError

    terms = successor.get("reservation")
    if (prior["implementation"] not in (STORAGE_V1, STORAGE_V2, IMPLEMENTATION)
            or successor["implementation"] != IMPLEMENTATION or terms is None
            or successor["specification"] != specification(terms)):
        raise LedgerError("unsupported native account state transition")
    if prior["implementation"] == IMPLEMENTATION and terms["accounts"] <= prior["reservation"]["accounts"]:
        raise LedgerError("the native account reservation must grow")


def _path(name):
    return sha256(name.encode("ascii")).hexdigest()


def node_digest(document):
    return digest(NODE_DOMAIN, document)


@dataclass(frozen=True, slots=True)
class _Node:
    rows: tuple | None
    children: tuple | None
    count: int
    supply: int
    commitment: str | None

    def wire(self):
        if self.rows is not None:
            return {"rows": [[name, row] for name, row in self.rows]}
        return {"children": [[slot, child.commitment] for slot, child in enumerate(self.children)
                             if child is not None]}


def _leaf(rows, authenticated):
    node = _Node(tuple(sorted(rows.items())), None, len(rows),
                 sum(row["balance"] for row in rows.values()) if authenticated else 0, None)
    return _seal(node, authenticated)


def _branch(children, authenticated):
    live = [child for child in children if child is not None]
    node = _Node(None, tuple(children), sum(child.count for child in live),
                 sum(child.supply for child in live), None)
    return _seal(node, authenticated)


def _seal(node, authenticated):
    if not authenticated:
        return node
    return _Node(node.rows, node.children, node.count, node.supply, node_digest(node.wire()))


def _entries(node):
    if node is None:
        return
    if node.rows is not None:
        yield from node.rows
        return
    for child in node.children:
        yield from _entries(child)


def _group(changes, depth):
    groups = {}
    for key, row, path in changes:
        slot = int(path[depth], 16)
        groups.setdefault(slot, []).append((key, row, path))
    return groups


def _build(rows, depth, authenticated):
    if not rows:
        return None
    if len(rows) <= BUCKET:
        return _leaf({name: row for name, row, _ in rows}, authenticated)
    if depth == DEPTH:
        raise ValueError("native account path collision exhausts its bucket")
    children = [None] * BUCKET
    for slot, group in _group(rows, depth).items():
        children[slot] = _build(group, depth + 1, authenticated)
    return _branch(children, authenticated)


def _update(node, changes, depth, authenticated):
    if not changes:
        return node
    if node is None or node.rows is not None:
        rows = {key: (value, _path(key)) for key, value in (node.rows if node is not None else ())}
        for name, row, path in changes:
            if row is None:
                rows.pop(name, None)
            else:
                rows[name] = (row, path)
        return _build([(name, row, path) for name, (row, path) in rows.items()], depth, authenticated)
    children = list(node.children)
    for slot, group in _group(changes, depth).items():
        children[slot] = _update(children[slot], group, depth + 1, authenticated)
    count = sum(child.count for child in children if child is not None)
    if count <= BUCKET:
        rows = {key: row for child in children for key, row in _entries(child)}
        return _leaf(rows, authenticated) if rows else None
    return _branch(children, authenticated)


def _lookup(node, key):
    if type(key) is not str or not key.isascii():
        raise KeyError(key)
    path = _path(key)
    depth = 0
    while node is not None and node.children is not None:
        node = node.children[int(path[depth], 16)]
        depth += 1
    if node is not None:
        for name, row in node.rows:
            if name == key:
                return row
    raise KeyError(key)


def _credentials(row):
    if row is None:
        return
    for recovery, field in ((False, "policy"), (True, "recovery")):
        if field in row:
            for public in row[field]["keys"].values():
                yield public, recovery


class Accounts(Mapping):
    """Ledger-owned snapshots share records until a draft writes them."""

    def __init__(self, root, owners, compute_ids):
        self._root, self._owners, self._compute_ids = root, owners, compute_ids

    @classmethod
    def from_records(cls, accounts):
        rows = [(name, deepcopy(row), _path(name)) for name, row in accounts.items()]
        return cls.from_root(_build(rows, 0, True))

    @classmethod
    def from_root(cls, root):
        keys, compute_ids = {}, {}
        for name, row in _entries(root):
            for key, recovery in _credentials(row):
                if key in keys:
                    raise ValueError("duplicate native account credential")
                keys[key] = (name, recovery)
            if "compute_id" in row:
                identity = str(row["compute_id"])
                if identity in compute_ids:
                    raise ValueError("duplicate native Compute identity")
                compute_ids[identity] = name
        return cls(root, _build([(key, owner, _path(key)) for key, owner in keys.items()], 0, False),
                   _build([(key, name, _path(key)) for key, name in compute_ids.items()], 0, False))

    def __getitem__(self, key):
        return deepcopy(_lookup(self._root, key))

    def __contains__(self, key):
        try:
            _lookup(self._root, key)
            return True
        except KeyError:
            return False

    def __iter__(self):
        return (key for key, _ in _entries(self._root))

    def __len__(self):
        return self._root.count

    def credential(self, key):
        try:
            return _lookup(self._owners, key)
        except KeyError:
            return None

    def compute_name(self, identity):
        try:
            return _lookup(self._compute_ids, str(identity))
        except KeyError:
            return None

    @property
    def commitment(self):
        return self._root.commitment

    @property
    def supply(self):
        return self._root.supply

    def __deepcopy__(self, memo):
        return self

    def detached(self):
        return {key: deepcopy(row) for key, row in _entries(self._root)}

    def draft(self):
        return Draft(self)

    def objects(self):
        pending = [self._root]
        while pending:
            node = pending.pop()
            yield node.commitment, deepcopy(node.wire())
            if node.children is not None:
                pending.extend(child for child in node.children if child is not None)

    def proof(self, key):
        path, result, node = _path(key), [], self._root
        for slot in path:
            result.append(deepcopy(node.wire()))
            if node.rows is not None:
                return result
            node = node.children[int(slot, 16)]
            if node is None:
                return result
        result.append(deepcopy(node.wire()))
        return result


class Draft(MutableMapping):
    """A proposal copies a row before giving it to transaction execution."""

    def __init__(self, base):
        self.base, self.rows, self.added = base, {}, 0

    def __getitem__(self, key):
        if key not in self.rows:
            self.rows[key] = self.base[key]
        return self.rows[key]

    def __setitem__(self, key, row):
        if key not in self:
            self.added += 1
        self.rows[key] = row

    def __delitem__(self, key):
        raise TypeError("native account identities cannot be removed")

    def __contains__(self, key):
        return key in self.rows or key in self.base

    def __iter__(self):
        yield from self.base
        yield from (key for key in self.rows if key not in self.base)

    def __len__(self):
        return len(self.base) + self.added

    def __deepcopy__(self, memo):
        branch = self.base.draft()
        branch.rows, branch.added = deepcopy(self.rows, memo), self.added
        return branch

    def credential(self, key):
        owner = self.base.credential(key)
        if owner is not None and owner[0] not in self.rows:
            return owner
        for name, row in self.rows.items():
            for public, recovery in _credentials(row):
                if key == public:
                    return name, recovery
        return None

    def compute_name(self, identity):
        return self.base.compute_name(identity) or next(
            (name for name, row in self.rows.items() if row.get("compute_id") == identity), None)

    def freeze(self):
        changed, removed, added, new_ids = [], {}, {}, []
        for name, row in self.rows.items():
            before = self.base.get(name)
            if row == before:
                continue
            identity = row.get("compute_id")
            if identity is not None and before is None:
                key = str(identity)
                new_ids.append((key, name, _path(key)))
            changed.append((name, deepcopy(row), _path(name)))
            old_keys, next_keys = dict(_credentials(before)), dict(_credentials(row))
            for key in old_keys.keys() - next_keys.keys():
                removed[key] = None
            for key, recovery in next_keys.items():
                if key not in old_keys or old_keys[key] != recovery:
                    added[key] = (name, recovery)
        keys = removed | added
        owners = _update(self.base._owners, [(key, owner, _path(key)) for key, owner in keys.items()], 0, False)
        ids = _update(self.base._compute_ids, new_ids, 0, False)
        return Accounts(_update(self.base._root, changed, 0, True), owners, ids)


def compute_name(accounts, identity):
    if not 1 <= identity <= len(accounts):
        return None
    if isinstance(accounts, (Accounts, Draft)):
        return accounts.compute_name(identity)
    return next((name for name, row in accounts.items() if row.get("compute_id") == identity), None)


def indexed(accounts):
    if isinstance(accounts, Accounts):
        return accounts
    if isinstance(accounts, Draft):
        return accounts.freeze()
    return Accounts.from_records(accounts)


def _checked(document, commitment, prefix):
    from .ledger import _identifier

    if type(document) is not dict or node_digest(document) != commitment:
        raise ValueError("native account node differs from its authenticated commitment")
    if set(document) == {"rows"}:
        rows = document["rows"]
        if type(rows) is not list or not 1 <= len(rows) <= BUCKET:
            raise ValueError("invalid native account bucket")
        previous = ""
        for entry in rows:
            if type(entry) is not list or len(entry) != 2 or type(entry[1]) is not dict:
                raise ValueError("invalid native account row")
            name = _identifier(entry[0], "native account")
            if name <= previous or not _path(name).startswith(prefix):
                raise ValueError("native account row is misplaced or out of order")
            previous = name
        return rows, None
    if set(document) != {"children"} or len(prefix) >= DEPTH:
        raise ValueError("invalid native account branch")
    children = document["children"]
    if type(children) is not list or not 1 <= len(children) <= BUCKET:
        raise ValueError("invalid native account branch")
    previous = -1
    for entry in children:
        if (type(entry) is not list or len(entry) != 2 or type(entry[0]) is not int
                or not previous < entry[0] < BUCKET or type(entry[1]) is not str
                or len(entry[1]) != 193):
            raise ValueError("invalid native account child")
        previous = entry[0]
    return None, children


def buckets_from(root, start, fetch):
    """Yield authenticated leaves from a subtree cursor, keeping a single open path."""
    if type(start) is not str or len(start) > DEPTH or any(c not in "0123456789abcdef" for c in start):
        raise ValueError("invalid native account traversal prefix")

    def walk(commitment, prefix, following):
        rows, children = _checked(fetch(commitment), commitment, prefix)
        seeking = len(prefix) < len(start) and start.startswith(prefix)
        if rows is not None:
            if seeking:
                raise ValueError("native account cursor descends beyond a bucket")
            yield prefix, rows, following
            return
        offset = 0
        if seeking:
            required = int(start[len(prefix)], 16)
            for offset, (slot, _) in enumerate(children):
                if slot == required:
                    break
            else:
                raise ValueError("native account cursor refers to an absent subtree")
        for i in range(offset, len(children)):
            slot, child = children[i]
            successor = prefix + f"{children[i + 1][0]:x}" if i + 1 < len(children) else following
            yield from walk(child, prefix + f"{slot:x}", successor)

    yield from walk(root, "", None)


def restore(root, count, fetch):
    budget = count

    def collect(commitment, prefix):
        nonlocal budget
        rows, children = _checked(fetch(commitment), commitment, prefix)
        if rows is not None:
            budget -= len(rows)
            if budget < 0:
                raise ValueError("native account tree exceeds its committed population")
            return _leaf({key: deepcopy(value) for key, value in rows}, True)
        nodes = [None] * BUCKET
        for slot, child in children:
            nodes[slot] = collect(child, prefix + f"{slot:x}")
        branch = _branch(nodes, True)
        if branch.count <= BUCKET:
            raise ValueError("native account tree has an unnecessary branch")
        return branch

    node = collect(root, "")
    if budget or node.commitment != root:
        raise ValueError("native account tree differs from the committed population")
    return Accounts.from_root(node)


def verify_proof(root, key, nodes):
    if type(nodes) is not list or not 1 <= len(nodes) <= DEPTH + 1:
        raise ValueError("invalid native account proof length")
    path = _path(key)
    for depth, node in enumerate(nodes):
        rows, children = _checked(node, root, path[:depth])
        if rows is not None:
            value = dict(rows).get(key)
            break
        root = dict(children).get(int(path[depth], 16))
        if root is None:
            value = None
            break
    else:
        raise ValueError("incomplete native account proof")
    if depth + 1 != len(nodes):
        raise ValueError("unexpected trailing native account proof")
    return deepcopy(value)
