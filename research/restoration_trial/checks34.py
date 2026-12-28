"""Standalone synthetic checks. No external system or reserved decision."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from ordering34 import admission, audit, order, workload
from shadow34 import Event, open_book, apply, enroll, contain


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"fixture.sqlite"
        open_book(self.path, "test", 100)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        for name in ("one", "two"):
            enroll(self.db, name, 1, "holder", ["ai", "human"], 110, 12, "reader")
        self.event = Event("test", 1, "one", 1, "ai", "issue", "holder", 60, 2, 10)

    def submit(self, **changes):
        e = replace(self.event, **changes)
        apply(self.db, e, 7, {e.sequence: e})

    def test_contention(self):
        def spend(i):
            e = replace(self.event, sequence=i, delegate="ai" if i < 3 else "human")
            with closing(sqlite3.connect(self.path)) as db:
                try:
                    apply(db, e, 1, {i:e})
                    return True
                except ValueError:
                    return False
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(spend, range(1, 5))), 1)
        self.assertEqual(self.db.execute("SELECT remaining FROM scopes WHERE name='one'").fetchone(), (48,))

    def test_claims(self):
        self.submit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.submit(units=4)
        for change in [dict(capability="two", units=41), dict(capability="two", method="redeem"),
                       dict(origin="other"), dict(expiry=6), dict(units=47), dict(delegate="clone"),
                       dict(owner="other"), dict(method="downstream"), dict(units=True)]:
            with self.assertRaises(ValueError):
                self.submit(sequence=2, **change)
        with self.assertRaises(ValueError):
            apply(self.db, replace(self.event, fee=3), 1, {1:self.event})
        with self.assertRaises(ValueError):
            apply(self.db, self.event, 1, {})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT free FROM pool").fetchone(), (40,))
            self.assertEqual(db.execute("SELECT remaining FROM scopes WHERE name='one'").fetchone(), (48,))

    def test_scoped_recovery(self):
        self.submit()
        contain(self.db, "one")
        with self.assertRaises(ValueError):
            self.submit(sequence=2, units=1)
        self.submit(sequence=2, capability="two", units=40)
        for ceiling, reviewer in [(49, "reader"), (48, "ai")]:
            with self.assertRaises(ValueError):
                enroll(self.db, "one", 2, "holder", ["ai"], ceiling, 12, reviewer)
        enroll(self.db, "one", 2, "holder", ["human"], 48, 12, "reader")
        with self.assertRaises(ValueError):
            self.submit(sequence=3, method="redeem", units=20)
        self.submit(sequence=3, version=2, delegate="human", method="redeem", units=20)
        self.assertEqual(self.db.execute("SELECT count(*),sum(delta),sum(fee) FROM receipts").fetchone(), (3,80,6))
        self.assertEqual(self.db.execute("SELECT free FROM pool").fetchone(), (20,))

    def test_order(self):
        rows = workload(17, 32, 1)
        self.assertTrue(all(admission(r) < float("inf") for r in rows))
        failed = workload(17, 32, 2)
        self.assertTrue(any(admission(r) == float("inf") for r in failed))
        for first, second in zip(rows, failed, strict=True):
            self.assertEqual(first._replace(seen=second.seen), second)
        ready = [r for r in rows if admission(r) <= 5]
        chosen = order(ready, "batch", 17)[:32]
        audit(ready[::-1], chosen, 32, 17)
        for bad in (chosen[1:], chosen[::-1], chosen[:1]*32):
            with self.assertRaises(ValueError):
                audit(ready, bad, 32, 17)


if __name__ == "__main__":
    unittest.main(verbosity=2)
