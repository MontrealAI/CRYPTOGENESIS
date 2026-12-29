"""Run python -B -m unittest test_rise_causal from this directory."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

if __package__:
    from . import rise_causal as causal
else:
    import rise_causal as causal

work = causal.work


class CausalControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin = "40"
        cls.first = work.propose(cls.origin, 1, {})
        cls.second = work.propose(cls.origin, 2, cls.first)
        cls.study = causal.study(cls.origin, cls.first, cls.second)

    def test_matched_controls_and_attribution(self):
        arms, delta = self.study["arms"], self.study["delta"]
        self.assertEqual(arms["retained"], arms["ordinary"])
        self.assertEqual(delta["ordinary_saved"], 0)
        self.assertEqual(delta["ordinary_loss_gain"], 0)
        self.assertEqual(delta["cold_saved"], 192)
        self.assertEqual(delta["dispatch_loss_gain"], 2)
        self.assertGreaterEqual(arms["dispatch"]["schedule_evaluations"], 56)
        self.assertLessEqual(arms["dispatch"]["loss"], self.second["alternative"]["loss"])
        for row in arms.values():
            if row["exact"]:
                self.assertEqual(row["order"], self.second["order"])
                self.assertEqual(row["loss"], self.second["loss"])
                self.assertEqual(row["units"], row["transitions"] + 5*row["evaluated"] + row["checks"])
        self.assertGreater(delta["filter_saved"], 0)
        self.assertLess(delta["net_saved"], 0)  # The extra tests exceed these local savings.
        self.assertEqual(delta["interaction"], delta["net_saved"] - delta["cold_filter_saved"])
        self.assertFalse(self.study["external_value"] or self.study["rsi"])
        self.assertEqual(self.study["recommendation"], "hold")

    def test_filter_correctness_including_ties(self):
        for jobs in ([[1, 99, 2]] * 6, [[1, 1, 1]] * 6, self.first["jobs"]):
            table, order = work._enumerate(jobs)
            for cache in ([], table[:8]):
                for filtered in (False, True):
                    self.assertEqual(causal._kernel(jobs, cache, filtered)[:2], (table, order))
        self.assertEqual(causal._kernel([[1, 99, 1]] * 6, [], True)[2], 63)

    def test_once_only_costs_and_stop(self):
        costs = self.study["costs"]
        self.assertEqual(sum(costs["gross"]) - sum(costs["charges"]), costs["aggregate_net"])
        self.assertEqual(costs["aggregate_net"], 10)
        self.assertEqual(costs["reinvested"], costs["charges"][1])
        self.assertEqual(costs["charges"], [4, 5])
        self.assertEqual(costs["rejected_extra_TEST"], 0)
        self.assertEqual(costs["prefixes_per_review"], [1956, 109600])
        self.assertEqual(costs["reserved_before"], [[19, 4], [10, 5]])
        self.assertEqual(costs["reserved_after"], [0, 0])
        stop = self.study["no_demand"]
        self.assertEqual(stop["new_TEST"], 0)
        self.assertEqual(stop["after_first"], dict(accrued=9, costs=4, release=[10, 0], reinvested=0))
        self.assertEqual(self.study["adverse"]["decision"], "use fallback")

    def test_stale_or_mismatched_evidence(self):
        bad = deepcopy(self.first)
        bad["retained"][3] += 1
        with self.assertRaises(ValueError):
            causal.study(self.origin, bad, self.second)
        with self.assertRaises(ValueError):
            causal.study("other", self.first, self.second)
        with patch.object(causal, "_kernel", return_value=([0], [], 0, 0, 0)):
            with self.assertRaisesRegex(ValueError, "exact control"):
                causal.study(self.origin, self.first, self.second)

    def test_repeatable_without_wall_clock(self):
        with patch.object(causal, "perf_counter_ns", None):
            fresh = causal.study(self.origin, self.first, self.second)
        self.assertEqual(self.study, json.loads(json.dumps(fresh).encode("ascii")))


if __name__ == "__main__":
    unittest.main()
