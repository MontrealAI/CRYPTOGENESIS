import unittest
from unittest.mock import patch

from cryptogenesis.round_handover import _may_prevote, _profile, run_model


class RoundHandoverTests(unittest.TestCase):
    def test_other_proposal_requires_its_own_proof_at_or_above_the_lock(self):
        lock = (1, "B")
        self.assertTrue(_may_prevote(lock, "B", ("", "B")))
        self.assertFalse(_may_prevote(lock, "A", ("A", "B")))
        self.assertFalse(_may_prevote(lock, "A", ("", "B", "B")))
        self.assertTrue(_may_prevote(lock, "A", ("", "B", "A")))

    def test_exhausts_all_declared_profiles_and_exercises_a_recovery_gain(self):
        report = run_model()
        self.assertTrue(report["passed"], report["checks"])
        profiles = {(result["validators"], result["faults"]): result for result in report["profiles"]}
        self.assertEqual(set(profiles), {(4, 0), (4, 1), (7, 0), (7, 1), (7, 2)})
        self.assertEqual(report["round_bound"], 3)
        for profile, expected in (((4, 1), 24), ((7, 2), 112)):
            result = profiles[profile]["stable_round_recovery"]
            self.assertEqual(result["round_handover_only"], expected)
            self.assertEqual(result["split_lock_states"], expected)
            self.assertEqual(result["fixed_locks_recover"], 0)

    def test_monitor_detects_allowing_lock_changes_without_prior_quorum(self):
        with patch("cryptogenesis.round_handover._may_prevote", return_value=True):
            result = _profile(4, 3, 1)
        self.assertGreater(result["rounds"][1]["conflicting_finality_states"], 0)
