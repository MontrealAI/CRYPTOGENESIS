"""Regression checks for the Frontier Capture assurance harness."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import frontier_capture_model as model


class FrontierCaptureAssuranceTest(unittest.TestCase):
    def test_model_checks_frozen_native_obligation_and_rejected_branches(self):
        checked = model.explore()
        self.assertEqual(checked["candidate_transitions"], checked["permitted"] + checked["refused"])
        self.assertGreater(checked["candidate_transitions"], 50_000)
        self.assertGreater(checked["coverage"]["acceptance-survives-expiry"], 0)
        self.assertGreater(checked["coverage"]["disputed/refund/refunded"], 0)
        self.assertGreater(checked["coverage"]["rejected/dispute/disputed"], 0)

    def test_adverse_controls_remain_possible_outside_the_prospective_funding_rail(self):
        findings = model.counterexamples()
        self.assertEqual(findings["same_spec_under_two_native_job_ids"],
                         {"settled": 2, "total_payout": 10, "conserved": 13})
        self.assertEqual(findings["distinct_keys_can_share_control"], {"keys": 4, "administrators": 1})

    def test_fixed_shares_allocate_every_indivisible_unit_with_an_explicit_tie_rule(self):
        shares = [("b", 1), ("a", 1), ("c", 1)]
        self.assertEqual(model.apportion(5, shares), {"a": 2, "b": 2, "c": 1})
        self.assertEqual(model.apportion(5, [("a", 18), ("b", 1)]), {"a": 5, "b": 0})
        for malformed in ((-1, shares), (True, shares), (5, []), (5, [("a", 1), ("a", 2)]),
                          (5, [("a", True)]), (5, [("a", 0)])):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                model.apportion(*malformed)
        checked = model.check_allocations()
        self.assertEqual(checked["cases"], 2_520)
        self.assertEqual(checked["identity_fragmentation_counterexample"]["fragmented"]["independent"], 0)

    def test_sqlite_rolls_back_then_one_writer_wins_and_exact_retry_is_idempotent(self):
        with TemporaryDirectory() as directory:
            receipt = model.check_race(Path(directory) / "baseline.db")
        self.assertEqual(receipt["concurrent_decisions"], ["refused", "settled"])
        self.assertTrue(receipt["interruption_rolled_back"])
        self.assertTrue(receipt["reopened"])
        self.assertEqual(receipt["exact_retry"], "replay")
        self.assertEqual(receipt["changed_retry"], "request-conflict")
