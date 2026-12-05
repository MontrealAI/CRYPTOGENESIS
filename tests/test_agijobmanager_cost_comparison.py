from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from qualification import agijobmanager_cost_comparison as audit


class AGIJobManagerCostComparisonTests(unittest.TestCase):
    def test_independent_warm_cost_queries_reconcile_with_prefix(self):
        plan = audit.freeze("a" * 64, 24)
        self.assertEqual(len(plan["held_out"]), 128)
        self.assertTrue({tuple(window) for window in plan["development"]}.isdisjoint(
                        tuple(window) for window in plan["held_out"]))
        rows = [(1, 1, 9, 9, 7, 99, 5, 6), (1, 0, 12, 0, 7, 100, 0, 0)]
        windows = [(0, 2), (0, 1), (1, 2)]
        exact = [(2, 1, 21, 9, 14, 199, 5, 6), rows[0], rows[1]]
        self.assertEqual(audit.incremental(audit.prefix(rows), windows), exact)
        self.assertEqual(audit.conventional(rows, windows), exact)
        with closing(sqlite3.connect(":memory:")) as db:
            audit.sqlite_setup(db, rows)
            self.assertEqual(audit.sqlite_lookup(db, windows), exact)

    def test_unbound_archive_and_unreconciled_liabilities_are_refused(self):
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "history.tar.gz"
            path.write_bytes(b"An archive from a different campaign.")
            with self.assertRaisesRegex(ValueError, "separately retained"):
                audit.read_overlap(path, "a" * 64)
        state = {"liabilities": dict.fromkeys(audit.LIABILITIES, "0"), "balances": {"manager": "1"}}
        with self.assertRaisesRegex(ValueError, "custody"):
            audit.position(state, False, 1, 1, 1)
