"""Independent local cross-checks. Python 3.12, standard library."""
import itertools
import json
import math
import tempfile
import unittest
from pathlib import Path

from extract import checked
from service import Coverage, Duty, example
from study import BASE, demand, exceed, load, report, risk, schedule


class InputTests(unittest.TestCase):
    def test_reproduction(self):
        self.assertEqual(report(load()), json.loads((BASE / "results.json").read_bytes()))

    def test_changed_bytes(self):
        with tempfile.TemporaryDirectory() as path:
            p = Path(path) / "inputs.json"
            p.write_bytes((BASE / p.name).read_bytes()+b" ")
            self.assertRaises(ValueError, load, p.parent)
            pin = json.loads((BASE / "sources.json").read_bytes())["batch.json"]
            self.assertRaises(ValueError, checked, p, pin)

    def test_native_denominator(self):
        d = load()["native"]
        self.assertEqual(d["quorum"], 77)
        self.assertEqual(sum(sum(h) for h in d["frames"]), 15083607)
        self.assertEqual(d["recovery"]["receipt_count"], 12)
        self.assertEqual(d["recovery"]["total_replicas"]+d["quorum"], d["roster"])

    def test_horizon_is_not_added_twice(self):
        f = demand(load()["fast"], 9)
        self.assertEqual(f["H5"]["millennium"]["same_size_min_blocks"], 16044339509)
        self.assertEqual(f["H6"]["tail"]["quote_gap_at_1pct"], 3450685564420)
        self.assertEqual(f["F2"]["tail"]["uncovered_service_months"], 30)
        self.assertTrue(all(r["tail"]["quote_gap_at_all"] == 0 for r in f.values()))


class AccountingTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = [Duty("history", "original", 1, i, 10, 3, 7) for i in (1, 2)]
        self.book = Coverage(40, [self.a, self.b])
        self.assertEqual(self.book.reserve(self.a.key), "reserved")
        self.assertEqual(self.book.reserve(self.b.key), "reserved")

    def test_relabelled_receipt_does_not_create_copy(self):
        c = Duty("history", "another", 1, 1, 10, 3, 7)
        self.assertRaises(ValueError, Coverage, 60, [self.a, c])

    def test_observer_not_an_adjudicator(self):
        for signal in [None, 1, False, "yes"]:
            self.assertEqual(self.book.examine(self.a.key, "original", "x", "a", "d", "r",
                                               signal), "unresolved")
        self.assertEqual(self.book.examine(self.a.key, "original", "x", "a", "d", "a", True),
                         "unresolved")
        self.assertEqual(self.book.statement()["balances"]["unresolved"], 20)

    def test_no_double_credit(self):
        self.assertEqual(self.book.examine(self.a.key, "original", "x", "a", "d", "r", True),
                         "earned")
        for args in [("x", "b", "e"), ("y", "a", "e"), ("z", "b", "d")]:
            self.assertEqual(self.book.examine(self.b.key, "original", *args, "r", True),
                             "reused_evidence_or_control")
        self.assertEqual(self.book.statement()["balances"]["earned"], 10)

    def test_shortfall_and_earned_claims(self):
        r = example()
        self.assertEqual(r["decisions"][3], "underfunded")
        self.assertEqual(r["balances"], dict(earned=20, appeal=9, restoration=21,
                                             unresolved=10, free=10))
        self.assertEqual(sum(r["balances"].values()), r["opening"])

    def test_missing_quote(self):
        for value in [-1, None, True, 0, 1.5]:
            d = Duty("history", "original", 1, 4, 10, 3, value)
            self.assertRaises(ValueError, Coverage, 90, [d])


class ModelTests(unittest.TestCase):
    def test_closed_form_daily_redraw(self):
        p = risk(20, .1, .35, 0, 1)
        loss = .99*exceed(20, .118, 7) + .01*exceed(20, 1-.9*.65*.98, 7)
        self.assertAlmostEqual(p["horizon_shortfall"], 1-(1-loss)**360, places=10)
        self.assertAlmostEqual(p["horizon_intersection_exposed"],
                               1-(1-exceed(20, .1, 8))**360, places=10)

    def test_term_tradeoff(self):
        daily, fixed = [risk(20, .1, .05, 0, d) for d in (1, 360)]
        self.assertEqual(daily["mean_days_short"], fixed["mean_days_short"])
        self.assertLess(fixed["horizon_shortfall"], daily["horizon_shortfall"])
        self.assertGreater(fixed["mean_days_given_shortfall"], daily["mean_days_given_shortfall"])

    def test_persistent_common_exposure(self):
        # A single shared dependency, no other failures.
        r = risk(20, 0, 1, 0, 30, down=0)
        self.assertAlmostEqual(r["horizon_shortfall"], 1-.99**360)
        self.assertEqual(r["horizon_intersection_exposed"], 0)
        s = risk(20, .10, 0, 0, 360, down=0)
        self.assertAlmostEqual(s["horizon_shortfall"], exceed(20, .1, 7))

    def test_independent_bruteforce(self):
        # Enumerate schedules on a separate small fixture without dynamic programming.
        for counts in itertools.product(range(3), repeat=3):
            arrivals = [t for t, count in enumerate(counts) for _ in range(count)]
            opt = math.inf
            for run in itertools.product((0, 1), repeat=5):
                if run[1]:
                    continue
                remaining = arrivals[:]
                cost = 0
                for t, active in enumerate(run):
                    ready = sum(at <= t for at in remaining)
                    if active and ready:
                        take = min(ready, 2)
                        cost += 8 + sum(t-at for at in remaining[:take])
                        remaining = remaining[take:]
                    elif ready and remaining[0] < t and t != 1:
                        break
                if not remaining:
                    opt = min(opt, cost)
            b, w = schedule(counts, "lookahead", 2, (1,))
            self.assertEqual(8*b+sum(map(sum, w)), opt)

    def test_overload_conserves_demand(self):
        for mode in ["immediate", "deadline", "lookahead", "full_or_due", "adaptive"]:
            b, w = schedule([0, 32, 1], mode, 9, (2, 3))
            self.assertEqual(b, len(w))
            self.assertTrue(all(0 < len(batch) <= 9 for batch in w))
            self.assertEqual(sum(map(len, w)), 33)
            self.assertTrue(max(map(max, w)) > 1)


if __name__ == "__main__":
    unittest.main()
