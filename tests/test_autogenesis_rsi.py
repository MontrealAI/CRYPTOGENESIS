"""Regression checks for protected passive evidence acquisition."""

import unittest

from qualification.autogenesis_rsi import fixtures, followup_fixtures, inventor, review
from qualification.autogenesis_rsi.barriers import extreme_truths, reachable_observations


class AutogenesisRSITest(unittest.TestCase):
    def test_preregistered_source_and_transfer_holdouts(self):
        first, _ = fixtures.prepare()
        second, _ = followup_fixtures.prepare()
        self.assertEqual((len(first), len(second)), (40, 16))
        for task, withheld in first + second:
            self.assertEqual(len(withheld), 16)
            self.assertTrue({x["receipt"] for x in task["development"]}.isdisjoint(
                x["receipt"] for x in withheld))
            self.assertNotIn("withheld", task)

    def test_producer_choice_excludes_evaluation_only_evidence(self):
        task = fixtures.schedule("delayed")
        path = inventor.route(task, ("binding", "replay", "controls"))
        self.assertEqual(path[0], 3)
        self.assertEqual(set(path[1]), {"public-binding", "public-replay", "public-controls"})
        self.assertEqual(review.controls(task), 4)

    def test_reachable_sets_charge_shared_preparation_once(self):
        task = fixtures.schedule("shared")
        plan = inventor.route(task, ("binding", "replay", "scope"))
        self.assertEqual(plan[0], 4)
        self.assertEqual(plan[1].count("decode-archived-packet"), 1)
        self.assertIn(("binding", "replay", "scope"), reachable_observations(task))
        self.assertNotIn(("binding", "controls", "replay", "scope"), reachable_observations(task))

    def test_monotone_reasoning_preserves_unknowns_on_transfer(self):
        tasks, _ = followup_fixtures.prepare()
        for task, _ in tasks:
            guarded = inventor.completions(task["development"], "monotone")
            reference = extreme_truths(task)
            self.assertEqual(guarded, [{"facts": facts, "label": lower if lower == upper else None}
                                       for facts, lower, upper in reference])
            self.assertTrue(any(row["label"] is None for row in guarded))

    def test_policy_cannot_supply_an_evaluator_callback(self):
        task = {"policy": {"assumption": "monotone", "search": "exhaustive",
                           "acquisition": "contingent", "callback": "promotion-label"}}
        with self.assertRaisesRegex(ValueError, "unsupported passive inventor policy"):
            inventor.compile_policy(task)
