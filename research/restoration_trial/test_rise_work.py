"""Run python -B -m unittest test_rise_work from this directory."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

if __package__:
    from . import rise_work as work
else:
    import rise_work as work


class Workload(unittest.TestCase):
    def test_retained_subset_work(self):
        first = work.propose("40", 1, {})
        second = work.propose("40", 2, first)
        self.assertEqual(second["jobs"][:6], first["jobs"])
        self.assertNotEqual(first["input"], second["input"])
        self.assertEqual(second["retained"][:64], first["retained"])
        self.assertEqual(second["reused_states"], 63)
        self.assertEqual(first["transitions"] + second["transitions"], 1024)
        cold, order, count = work._solve(second["jobs"], [])
        self.assertEqual((cold, order, count),
                         (second["retained"], second["order"], second["cold_transitions"]))
        self.assertLess(second["transitions"], count)
        # The reviewer must work even if the proposer and its scoring code are absent.
        with patch.object(work, "_solve", None), patch.object(work, "_loss", None):
            self.assertTrue(work.verify("40", 1, {}, first))
            self.assertTrue(work.verify("40", 2, first, second))
        self.assertEqual(second["loss"], 263)
        self.assertEqual(second["alternative"]["loss"], 265)
        self.assertEqual(second["decision"], "refer")

    def test_ties_and_adverse_fallback(self):
        for origin in ("a", "b", "63"):
            item = work.propose(origin, 1, {})
            self.assertEqual(item["decision"], "refer" if origin == "63" else "retain")
            self.assertTrue(work.verify(origin, 1, {}, item))
            self.assertLessEqual(item["loss"], item["alternative"]["loss"])
            bad = item["adverse"]
            self.assertGreater(bad["loss"], bad["alternative_loss"])
            self.assertEqual(bad["decision"], "refuse")
            self.assertEqual(json.loads(json.dumps(item).encode("ascii")),
                             work.propose(origin, 1, {}))

    def test_refusal_and_staleness(self):
        first = work.propose("batch", 1, {})
        self.assertFalse(work.verify("other", 1, {}, first))
        for key, value in (("loss", -1), ("generation", True), ("order", [0]*6),
                           ("adverse", {}), ("alternative", {}), ("extra", True)):
            self.assertFalse(work.verify("batch", 1, {}, dict(first, **{key: value})))
        corrupt = deepcopy(first)
        corrupt["retained"][3] += 1
        for args in (("", 1, {}), ("batch", 2, corrupt), ("other", 2, first), ("batch", 2, {}),
                     ("batch", 3, first), ("batch", 1, first), ("batch", True, {})):
            with self.assertRaises(ValueError):
                work.propose(*args)
            self.assertFalse(work.verify(*args, first))

    def test_matched_protection_and_cost(self):
        result = work.comparison()
        self.assertEqual(result, json.loads(json.dumps(work.comparison()).encode("ascii")))
        arms = result["arms"]
        self.assertEqual(set(arms), {"unchanged", "reuse", "combined", "distinct"})
        for arm in arms.values():
            self.assertTrue(arm["safe"])
            self.assertEqual(arm["outcomes"], arms["unchanged"]["outcomes"])
            self.assertEqual(arm["ticks"], sum(arm["steps"].values()))
            self.assertEqual(arm["cost"], arm["ticks"] + arm["setup"] + arm["exit"])
            self.assertEqual(arm["funded"], arm["exit"] + 1)
            self.assertEqual((arm["coverage"], arm["independence"], arm["approvals"]), (8, 3, 0))
            self.assertEqual(arm["outcomes"]["lead_down"], "refer")
            self.assertEqual(arm["outcomes"]["common_control"], "recuse")
            self.assertEqual(arm["outcomes"]["backup_also_down"], "hold")
            self.assertEqual(arm["outcomes"]["exit_shortfall"], "hold")
            self.assertEqual(arm["outcomes"]["duplicate"], "refuse")
        self.assertEqual(result["recommendation"], "combined")
        self.assertLess(arms["reuse"]["cost"], arms["distinct"]["cost"])
        shortcut = result["without_review"]
        self.assertLess(shortcut["cost"], arms["combined"]["cost"])
        self.assertFalse(shortcut["safe"])
        self.assertEqual(set(shortcut["missed"]), {"common_control", "dissent"})


if __name__ == "__main__":
    unittest.main()
