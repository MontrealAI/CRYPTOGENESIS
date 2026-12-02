import sqlite3
import unittest

from cryptogenesis import commission_archive as archive
from cryptogenesis.codec import canonical
from cryptogenesis.sparse_store import SparseStore


class SparseStoreTests(unittest.TestCase):
    def test_reference_proofs_absence_insertion_order_rollback_and_updates(self):
        orders = [("work", str(i), {"number": i}) for i in range(30)]
        orders = orders[::2] + orders[1::2]
        reference = archive.Index()
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        store = SparseStore(db, archive.branch, archive.EMPTY)
        self.assertEqual(store.root().hex(), reference.root)
        for record in orders:
            key = archive.key(*record[:2])
            self.assertIsNone(store.get(key))
            self.assertEqual(store.path(key), reference.path(key))
            db.execute("BEGIN IMMEDIATE")
            store.put(key, canonical(record[2]), archive.leaf(key, record[2]))
            db.commit()
            reference._write([record])
            self.assertEqual(store.root().hex(), reference.root)
        self.assertEqual(db.execute("SELECT count(*) FROM sparse_nodes").fetchone()[0], 2 * len(orders) - 1)
        for kind, identity, value in orders:
            key = archive.key(kind, identity)
            self.assertEqual(store.get(key), canonical(value))
            self.assertEqual(store.path(key), reference.path(key))
        db.execute("BEGIN IMMEDIATE")
        with self.assertRaisesRegex(ValueError, "already exists"):
            store.put(key, b"duplicate", archive.EMPTY[0])
        store.put(key, b"different", archive.leaf(key, "different"), replace=True)
        self.assertNotEqual(store.root().hex(), reference.root)
        db.rollback()
        self.assertEqual(store.root().hex(), reference.root)
        with self.assertRaisesRegex(ValueError, "transaction"):
            store.put(key, b"outside", archive.EMPTY[0])
