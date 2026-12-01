import time
from types import SimpleNamespace
import unittest

from cryptogenesis.ledger import Ledger, LedgerError, VALIDATOR_REPLACEMENT_PROFILE
from qualification.distributed_peer import Peer
from qualification.prepared_pq import PreparedLedger, genesis
from qualification.restored_pq import RestoredCrypto, RestoredLedger
from qualification.unified_rules import PROFILE, UnifiedLedger


class UnifiedRoundPolicyTests(unittest.TestCase):
    def test_existing_entry_points_decline_the_membership_enabled_research_profile(self):
        initial = genesis({}, {}, "disposable unified round", profile=PROFILE)
        initial["validator_membership"] = VALIDATOR_REPLACEMENT_PROFILE
        for ledger in (Ledger, PreparedLedger, RestoredLedger):
            with self.subTest(ledger=ledger.__name__), self.assertRaises(LedgerError):
                ledger(initial, crypto=RestoredCrypto(None, None))
        del initial["validator_membership"]
        with self.assertRaisesRegex(LedgerError, "fixed valueless profile"):
            UnifiedLedger(initial, crypto=RestoredCrypto(None, None))

    def proposal_after_timeout(self, prior):
        peer = object.__new__(Peer)
        peer.identity, peer.roster = "v2", ("v1", "v2", "v3", "v4")
        peer.finality, peer.number = None, 1
        peer.started, peer.round_wait = time.monotonic() - 1, 7
        peer.own, peer.inbox, peer.keys = {}, {}, {}
        peer.rules = SimpleNamespace(
            proposals=("retirement", "ordinary"), anchor={"height": 1},
            can_sign_proposal=lambda _keys, candidate: candidate == "retirement",
        )
        peer.proof = lambda *_: None
        peer.quorum = lambda *_: []
        peer.highest_prevote = lambda _: prior
        proposals = []
        peer.send = lambda kind, **fields: proposals.append((kind, fields))
        peer.consensus()
        self.assertEqual(len(proposals), 1)
        return proposals[0]

    def test_timeout_without_a_prior_proof_chooses_an_available_route(self):
        self.assertEqual(self.proposal_after_timeout(None),
                         ("proposal", {"round": 1, "proposal": "retirement", "prior": -1}))

    def test_timeout_never_replaces_an_existing_proof_to_restore_availability(self):
        prior = {"proposal": "ordinary", "round": 0}
        self.assertEqual(self.proposal_after_timeout(prior),
                         ("proposal", {"round": 1, "proposal": "ordinary", "prior": 0}))
