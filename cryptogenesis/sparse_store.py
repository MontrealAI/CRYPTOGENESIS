"""SQLite Patricia storage for a fixed-width sparse Merkle commitment.

Only leaves and binary forks occupy rows. Unary edges expand using the
profile's empty roots, yielding ordinary 256-level compressed sibling proofs.
Callers own SQLite transactions and must authenticate their expected root.
"""

from typing import NamedTuple


class _Node(NamedTuple):
    id: int
    key: bytes
    height: int
    digest: bytes
    left: int | None
    right: int | None


class SparseStore:
    """One sparse tree per connection/database. Values and hashes are bytes."""

    def __init__(self, connection, branch, empty, *, schema="main", initialize=True):
        if schema not in ("main", *(f"shard{i}" for i in range(8))):
            raise ValueError("unsupported sparse database alias")
        self.nodes, self.head = schema + ".sparse_nodes", schema + ".sparse_head"
        self.db, self.branch, self.empty = connection, branch, empty
        if len(empty) != 257 or any(type(h) is not bytes or len(h) != 32 for h in empty):
            raise ValueError("expected 257 SHA-256-sized empty subtree hashes")
        if not initialize:
            return
        self.db.execute(f"""CREATE TABLE IF NOT EXISTS {self.nodes} (
            id INTEGER PRIMARY KEY, key BLOB NOT NULL, height INTEGER NOT NULL,
            digest BLOB NOT NULL, l INTEGER, r INTEGER, value BLOB)""")
        self.db.execute(f"""CREATE TABLE IF NOT EXISTS {self.head} (
            singleton INTEGER PRIMARY KEY CHECK(singleton=1), id INTEGER NOT NULL)""")

    def _node(self, identity):
        row = self.db.execute(
            f"SELECT id,key,height,digest,l,r FROM {self.nodes} WHERE id=?", (identity,)
        ).fetchone()
        if row is None:
            raise ValueError("sparse tree contains a missing node")
        return _Node(*row)

    def _head(self):
        row = self.db.execute(f"SELECT id FROM {self.head} WHERE singleton=1").fetchone()
        return None if row is None else self._node(row[0])

    @staticmethod
    def _number(key):
        if type(key) is not bytes or len(key) != 32:
            raise ValueError("sparse path must be exactly 32 bytes")
        return int.from_bytes(key, "big")

    def _lift(self, node, height):
        if not 0 <= node.height <= height <= 256:
            raise ValueError("invalid compressed sparse edge")
        digest = node.digest
        position = self._number(node.key) >> node.height
        for level in range(node.height, height):
            sibling = self.empty[level]
            digest = self.branch(sibling, digest) if position & 1 else self.branch(digest, sibling)
            position >>= 1
        return digest

    def subtree(self, height):
        """Root at a physical prefix boundary; all rows must share that prefix."""
        if type(height) is not int or not 0 <= height <= 256:
            raise ValueError("invalid sparse subtree height")
        head = self._head()
        return self.empty[height] if head is None else self._lift(head, height)

    def root(self):
        return self.subtree(256)

    def _locate(self, key):
        position = self._number(key)
        node = self._head()
        parents = []
        # Each visited fork strictly decreases the remaining height.
        ceiling = 257
        while node is not None:
            if not 0 <= node.height < ceiling:
                raise ValueError("sparse tree has an invalid fork")
            divergence = (position ^ self._number(node.key)).bit_length()
            if divergence > node.height or node.height == 0:
                break
            right = bool((position >> (node.height - 1)) & 1)
            parents.append((node, right))
            ceiling = node.height
            node = self._node(node.right if right else node.left)
        return node, parents

    def get(self, key):
        """Return the stored value or None. Authenticate returned values via path()."""
        node, _ = self._locate(key)
        if node is None or node.height or node.key != key:
            return None
        return self.db.execute(f"SELECT value FROM {self.nodes} WHERE id=?", (node.id,)).fetchone()[0]

    def path(self, key):
        """Return ascending [level, hex digest] siblings for inclusion or absence."""
        node, parents = self._locate(key)
        path = []
        if node is not None and node.key != key:
            level = (self._number(key) ^ self._number(node.key)).bit_length() - 1
            path.append([level, self._lift(node, level).hex()])
        for parent, right in reversed(parents):
            level = parent.height - 1
            sibling = self._node(parent.left if right else parent.right)
            path.append([level, self._lift(sibling, level).hex()])
        return path

    def _new(self, key, height, digest, left=None, right=None, value=None):
        cursor = self.db.execute(
            f"INSERT INTO {self.nodes}(key,height,digest,l,r,value) VALUES(?,?,?,?,?,?)",
            (key, height, digest, left, right, value)
        )
        return _Node(cursor.lastrowid, key, height, digest, left, right)

    def put(self, key, value_bytes, leaf_hash, *, replace=False):
        """Insert a unique leaf. Updates require replace=True and an outer transaction."""
        if not self.db.in_transaction:
            raise ValueError("sparse writes require a caller-owned database transaction")
        if type(value_bytes) is not bytes or type(leaf_hash) is not bytes or len(leaf_hash) != 32:
            raise ValueError("invalid sparse leaf")
        node, parents = self._locate(key)
        existing = node is not None and node.height == 0 and node.key == key
        if existing and not replace:
            raise ValueError("sparse identity already exists")
        self.db.execute("SAVEPOINT sparse_put")
        try:
            if existing:
                self.db.execute(f"UPDATE {self.nodes} SET digest=?,value=? WHERE id=?",
                                (leaf_hash, value_bytes, node.id))
                child = node._replace(digest=leaf_hash)
            else:
                child = self._new(key, 0, leaf_hash, value=value_bytes)
                if node is not None:
                    fork = (self._number(key) ^ self._number(node.key)).bit_length()
                    left, right = (node, child) if self._number(key) >> (fork - 1) & 1 else (child, node)
                    digest = self.branch(self._lift(left, fork - 1), self._lift(right, fork - 1))
                    child = self._new(left.key, fork, digest, left.id, right.id)
            for parent, went_right in reversed(parents):
                sibling = self._node(parent.left if went_right else parent.right)
                left, right = (sibling, child) if went_right else (child, sibling)
                level = parent.height - 1
                digest = self.branch(self._lift(left, level), self._lift(right, level))
                self.db.execute(f"UPDATE {self.nodes} SET digest=?,l=?,r=? WHERE id=?",
                                (digest, left.id, right.id, parent.id))
                child = parent._replace(digest=digest, left=left.id, right=right.id)
            self.db.execute(f"INSERT OR REPLACE INTO {self.head} VALUES(1,?)", (child.id,))
        except BaseException:
            self.db.execute("ROLLBACK TO sparse_put")
            raise
        finally:
            self.db.execute("RELEASE sparse_put")
