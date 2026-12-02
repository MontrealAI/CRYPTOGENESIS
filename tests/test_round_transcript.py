from copy import deepcopy
import unittest

from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS
from qualification.round_transcript import exercise, verify_bundle


class RoundTranscriptTests(unittest.TestCase):
    def test_real_quorums_verify_after_sqlite_reopen_and_require_both_families(self):
        bundle, report = exercise()
        self.assertEqual(report["verified_quorums"], 4)
        self.assertTrue(report["sqlite_reopen_retained_lock_and_exact_vote"])
        self.assertTrue(report["missing_quorum_refused_after_reopen"])
        self.assertTrue(report["earlier_round_refused_after_reopen"])
        self.assertTrue(report["v1_finality_domain_rejected"])
        self.assertEqual(set(report["bound_fields"]),
                         {"chain_id", "height", "parent", "epoch", "roster", "round", "phase", "proposal"})
        verified = verify_bundle(bundle)
        self.assertEqual(verified["transcript_sha384_sha3_384"], report["transcript_sha384_sha3_384"])

        one_family = deepcopy(bundle)
        signer_approvals = next(iter(one_family["quorums"][0]["signatures"].values()))
        signer_approvals.pop(PQ_ONLY_ALGORITHMS[1])
        with self.assertRaisesRegex(LedgerError, "insufficient distinct active signature families"):
            verify_bundle(one_family)
