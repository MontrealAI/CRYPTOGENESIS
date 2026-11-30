import unittest

from cryptogenesis.sovereign_portfolio import EDWARDS, HASH, LATTICE, POST_QUANTUM, RSA, SHOR, evaluate, run


class SovereignPortfolioTests(unittest.TestCase):
    def test_shared_quantum_capability_counts_both_eligible_classical_families(self):
        coupled = evaluate(POST_QUANTUM | {EDWARDS, RSA}, 2, SHOR)
        self.assertEqual(coupled["compromised_eligible"], [EDWARDS, RSA])
        self.assertTrue(coupled["threshold_compromised"])
        gated = evaluate(POST_QUANTUM | {RSA}, 2, SHOR)
        self.assertFalse(gated["threshold_compromised"])
        self.assertTrue(gated["trusted_threshold_available"])
        self.assertEqual(gated["remaining_loss_margin"], 0)

    def test_signer_unavailability_differs_from_cryptographic_capability(self):
        eligible = POST_QUANTUM | {RSA}
        for family in POST_QUANTUM:
            with self.subTest(family=family):
                unavailable = evaluate(eligible, 2, SHOR, {family})
                compromised = evaluate(eligible, 2, SHOR | {family})
                self.assertFalse(unavailable["trusted_threshold_available"])
                self.assertFalse(unavailable["threshold_compromised"])
                self.assertFalse(compromised["trusted_threshold_available"])
                self.assertTrue(compromised["threshold_compromised"])

    def test_no_third_post_quantum_family_is_claimed(self):
        report = run()
        self.assertTrue(report["passed"])
        self.assertFalse(report["qualified_additional_post_quantum_family"])
        self.assertEqual(report["portfolio_scenarios"]["two_post_quantum_families"]["eligible_families"], [HASH, LATTICE])
        self.assertEqual([item["minimum_honest_intersection"] for item in report["quorum_bounds"]], [1, 1])
