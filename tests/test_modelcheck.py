"""Check model coverage, witnesses, and the checker's detection of weaker rules."""

from unittest import TestCase, mock

from cryptogenesis.modelcheck import (
    FAMILIES, Policy, authorization_accepts, conflicting_quorums_possible, run_modelcheck,
)


class ModelCheckTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_modelcheck()

    def test_exhaustive_coverage_and_all_invariants(self):
        self.assertTrue(self.result["all_passed"])
        self.assertEqual(self.result["counts"], {
            "policies": 5, "family_configurations": 2560, "signature_candidates": 20480,
            "ordered_quorum_pairs_at_most_one_byzantine": 80,
            "ordered_quorum_pairs_exactly_two_byzantine": 96,
            "two_byzantine_counterexamples": 12,
        })
        self.assertEqual(self.result["minimum_honest_quorum_intersection"], 1)
        self.assertEqual(len(self.result["checks"]), 10)
        for check in self.result["checks"]:
            with self.subTest(check=check["name"]):
                self.assertGreater(check["applicable"], 0)
                self.assertEqual(check["failures"], 0)
                self.assertIsNone(check["counterexample"])

    def test_one_forged_family_cannot_satisfy_a_two_family_policy(self):
        policy = Policy(frozenset(FAMILIES), 2)
        self.assertFalse(authorization_accepts(policy, frozenset({FAMILIES[0]}), frozenset()))
        self.assertTrue(authorization_accepts(policy, frozenset(FAMILIES[:2]), frozenset()))
        self.assertFalse(authorization_accepts(policy, frozenset(FAMILIES[:2]), frozenset({FAMILIES[0]})))

    def test_negative_controls_contain_actual_counterexamples(self):
        controls = {item["name"]: item for item in self.result["expected_negative_controls"]}
        self.assertEqual(len(controls), 5)
        self.assertTrue(all(item["found"] for item in controls.values()))
        theft = controls["two_active_family_compromises"]["counterexample"]
        self.assertTrue(theft["attacker_can_authorize"])
        self.assertEqual(len(theft["attacker_witness"]), 2)
        unavailable = controls["retirement_removes_key_loss_tolerance"]["counterexample"]
        self.assertFalse(unavailable["owner_can_authorize"])
        self.assertTrue(unavailable["owner_without_retirement"])
        self.assertEqual(len(unavailable["owner_without_retirement_witness"]), 2)
        self.assertEqual(len(unavailable["retired"]), 1)
        self.assertEqual(len(unavailable["lost_owner_keys"]), 1)
        self.assertFalse(controls["second_retirement_halts_default_policy"]["counterexample"]["owner_can_authorize"])
        self.assertFalse(controls["threshold_three_retirement_halts"]["counterexample"]["owner_can_authorize"])

    def test_two_byzantine_counterexample_has_no_shared_honest_voter(self):
        control = next(item for item in self.result["expected_negative_controls"]
                       if item["name"] == "two_byzantine_validators_can_conflict")
        case = control["counterexample"]
        first, second, byzantine = map(frozenset, (case["first_quorum"], case["second_quorum"], case["byzantine"]))
        self.assertEqual((len(first), len(second), len(byzantine)), (3, 3, 2))
        self.assertEqual(first & second, byzantine)
        self.assertTrue(conflicting_quorums_possible(first, second, byzantine))
        self.assertFalse(conflicting_quorums_possible(first, second, frozenset({next(iter(byzantine))})))

    def test_checker_detects_a_weakened_authorization_threshold(self):
        def weak(policy, signatures, retired):
            return signatures <= policy.families and bool(signatures - retired)
        with mock.patch("cryptogenesis.modelcheck.authorization_accepts", side_effect=weak):
            result = run_modelcheck()
        self.assertFalse(result["all_passed"])
        check = next(item for item in result["checks"] if item["name"] == "single_active_family_rejected")
        self.assertGreater(check["failures"], 0)
        self.assertIsNotNone(check["counterexample"])

    def test_checker_detects_ignored_retirement(self):
        def ignores_retirement(policy, signatures, retired):
            return signatures <= policy.families and len(signatures) >= policy.threshold
        with mock.patch("cryptogenesis.modelcheck.authorization_accepts", side_effect=ignores_retirement):
            result = run_modelcheck()
        self.assertFalse(result["all_passed"])
        check = next(item for item in result["checks"] if item["name"] == "attacker_characterization")
        self.assertGreater(check["failures"], 0)

    def test_negative_quorum_control_detects_an_overclaim(self):
        with mock.patch("cryptogenesis.modelcheck.conflicting_quorums_possible", return_value=False):
            result = run_modelcheck()
        self.assertFalse(result["all_passed"])
        control = next(item for item in result["expected_negative_controls"]
                       if item["name"] == "two_byzantine_validators_can_conflict")
        self.assertFalse(control["found"])

    def test_result_is_deterministic_and_limits_are_explicit(self):
        self.assertEqual(self.result, run_modelcheck())
        self.assertIn("not cryptographic or implementation proof", self.result["scope"])
        self.assertTrue(any("rollback" in item for item in self.result["assumptions"]))

    def test_out_of_model_policies_are_rejected(self):
        for families, threshold in [(frozenset(FAMILIES), 1), (frozenset(FAMILIES), True),
                                    (frozenset({"invented", "lattice"}), 2),
                                    (frozenset({"lattice"}), 2), (frozenset(FAMILIES), 4)]:
            with self.subTest(families=families, threshold=threshold), self.assertRaises(ValueError):
                Policy(families, threshold)
