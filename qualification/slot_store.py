"""Atomically advance a packed slot checkpoint to an independently supplied root."""

from pathlib import Path
import sqlite3

from cryptogenesis.evm_storage_tree import LEAF_KIND
from . import slot_snapshot


class _Rows:
    def __init__(self, rows):
        self.rows = iter(rows)

    def read(self, size):
        if size not in (1, slot_snapshot.ENTRY_BYTES):
            raise ValueError("unexpected packed slot read width")
        row = next(self.rows, None)
        if row is None:
            return b""
        key, value = row
        if type(key) is not bytes or type(value) is not bytes or len(key) != 32 or len(value) != 32:
            raise ValueError("invalid checkpoint slot width")
        return (key + value)[:size]


class SlotStore:
    """A single writer with retained roots and recovery against an external pin.

    The store owns a durable copy of one contract's live slots. Authorization,
    operation limits and selection of canonical checkpoints belong to its caller.
    """

    @classmethod
    def create(cls, path, packed, *, root, words, maximum_words):
        tree = slot_snapshot.restore(packed, root=root, words=words, maximum_words=maximum_words)
        with Path(path).open("xb"):
            pass
        store = cls.__new__(cls)
        store.db = sqlite3.connect(path)
        try:
            if store.db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
                raise ValueError("SQLite could not establish WAL durability")
            store.db.execute("PRAGMA synchronous=FULL")
            store.db.execute("BEGIN IMMEDIATE")
            store.db.execute("CREATE TABLE head (id INTEGER PRIMARY KEY CHECK(id=1), root TEXT NOT NULL, words INTEGER NOT NULL)")
            store.db.execute("""CREATE TABLE slots (
                slot BLOB PRIMARY KEY CHECK(length(slot)=32),
                value BLOB NOT NULL CHECK(length(value)=32)
            ) WITHOUT ROWID""")
            records = ((bytes.fromhex(row["slot"]), bytes.fromhex(row["value"]))
                       for _, row in tree.objects() if row["kind"] == LEAF_KIND)
            store.db.executemany("INSERT INTO slots VALUES (?, ?)", records)
            store.db.execute("INSERT INTO head VALUES (1, ?, ?)", (root, words))
            store.db.commit()
            store.tree, store.maximum_words = tree, maximum_words
            return store
        except BaseException:
            store.close()
            raise

    def __init__(self, path, *, root, words, maximum_words):
        # Opening an absent store is a refusal, even if its parent exists.
        location = Path(path).resolve().as_uri() + "?mode=rw"
        self.db = sqlite3.connect(location, uri=True)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("BEGIN")
            self._require_head(root, words)
            rows = _Rows(self.db.execute("SELECT slot, value FROM slots ORDER BY slot"))
            self.tree = slot_snapshot.restore(rows, root=root, words=words, maximum_words=maximum_words)
            self.maximum_words = maximum_words
            self.db.commit()
        except BaseException:
            self.close()
            raise

    def _require_head(self, root, words):
        if self.db.execute("SELECT root, words FROM head WHERE id=1").fetchone() != (root, words):
            raise ValueError("checkpoint head differs from the retained predecessor")

    def advance(self, updates, *, parent, root, maximum_updates):
        """Apply one bounded batch atomically and verify its exact next root."""
        if type(updates) is not dict or type(maximum_updates) is not int or not 0 <= len(updates) <= maximum_updates:
            raise ValueError("checkpoint update exceeds its operation budget")
        if parent != self.tree.root:
            raise ValueError("checkpoint update does not extend the verified in-memory parent")
        updated = self.tree
        changes = tuple(sorted(updates.items()))
        if len(changes) > maximum_updates:
            raise ValueError("checkpoint update exceeds its operation budget")
        for slot, value in changes:
            updated = updated.write(slot, value)
        if updated.root != root or len(updated) > self.maximum_words:
            raise ValueError("checkpoint update differs from its authorized root or exceeds its word budget")

        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._require_head(parent, len(self.tree))
            for slot, value in changes:
                key = bytes.fromhex(slot)
                previous = self.tree.get(slot)
                stored = self.db.execute("SELECT value FROM slots WHERE slot=?", (key,)).fetchone()
                expected = (bytes.fromhex(previous),) if previous is not None else None
                if stored != expected:
                    raise ValueError("checkpoint slot differs from the verified parent")
                if value is None:
                    self.db.execute("DELETE FROM slots WHERE slot=?", (key,))
                elif value != previous:
                    self.db.execute("INSERT INTO slots VALUES (?, ?) ON CONFLICT(slot) DO UPDATE SET value=excluded.value",
                                    (key, bytes.fromhex(value)))
            self.db.execute("UPDATE head SET root=?, words=? WHERE id=1", (root, len(updated)))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        self.tree = updated

    def close(self):
        self.db.close()
