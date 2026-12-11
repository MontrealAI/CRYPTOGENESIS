"""The installed local TEST pool and its duty committee have distinct bounds."""
from unittest import TestCase

from cryptogenesis import ledger
from qualification.committee_rotation_campaign import configured_duty_size, draw_size, final_outage


class CommitteeSizingTests(TestCase):
    def test_unchanged_legacy_drills(self):
        self.assertEqual(configured_duty_size(7, None, None), 5)
        self.assertEqual([draw_size(epoch, 5) for epoch in range(1, 6)], [5, 4, 5, 5, 5])

    def test_duty_size_independent_from_the_pool(self):
        for population in (17, 113, 1201):
            for size in range(ledger.VALIDATORS, ledger.SOV_DYNAMIC_ROSTER_LIMIT + 1):
                self.assertEqual(configured_duty_size(population, size, 16), size)
                self.assertEqual([draw_size(epoch, size) for epoch in range(1, 5)], [5, 4, size, size])

    def test_refuse_no_window_no_parked_role_and_unenrolled_sizes(self):
        for request in [(8, 6, None), (8, 8, 10), (9, 10, 10), (8, True, 10),
                        (8, 5.0, 10), (8, ledger.VALIDATORS - 1, 10),
                        (17, ledger.SOV_DYNAMIC_ROSTER_LIMIT + 1, 10)]:
            with self.subTest(request=request), self.assertRaises(ledger.LedgerError):
                configured_duty_size(*request)

    def test_exact_quorum_requires_final_rotated_signer_for_all_sizes(self):
        for size in range(ledger.VALIDATORS, ledger.SOV_DYNAMIC_ROSTER_LIMIT + 1):
            active = tuple(range(size))
            quorum = 2 * size // 3 + 1
            for proposer in active:
                offline = final_outage(active, quorum, 0, proposer)
                self.assertEqual(len(set(active) - set(offline)), quorum)
                self.assertTrue(set(offline).isdisjoint({0, proposer}))

    def test_wrong_quorum_absent_rotated_role_and_absent_proposer_refused(self):
        for quorum, signer, proposer in [(4, 0, 1), (5, 7, 0), (5, 1, 7)]:
            with self.assertRaises(ledger.LedgerError):
                final_outage(tuple(range(7)), quorum, signer, proposer)
