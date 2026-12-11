"""Check that native committee entropy review and checkpoint witnessing use separate keys."""

from contextlib import closing
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import codec, history, history_renewal, ledger
from qualification.native_history import NativeHistory
from tests import test_native_committee_handoff


class CommitteeWitnessIndependenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_committee_handoff.NativeCommitteeHandoffTests.setUpClass()

    def test_keyless_observation_requires_keys_separate_from_entropy_review(self):
        case = test_native_committee_handoff.NativeCommitteeHandoffTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        roster, chain = case.roster, case.chain
        backend = roster.fixture.crypto
        body = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 1})
        roster.certify(ledger.envelope(body, signatures=roster.sign("founder", ledger.tx_message(body))))
        witness, _ = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, backend)

        def reader(policy):
            history.require_dual_family_witnesses(policy)
            keys = history.validate_policy(policy, history.policy_digest(policy), backend)
            return NativeHistory(roster.genesis, chain.chain_id, lambda height: codec.loads(roster.seals[height - 1]),
                                 retain_blocks=False, backend=backend, witness_keys=keys)

        with closing(reader(witness)) as observer:
            restored, _ = observer.advance(chain.height, chain.tip)
            self.assertEqual(chain.state_commitment(), restored.state_commitment())

        witness_name = next(iter(witness["witnesses"]))
        entropy_keys = roster.policy(case.reviewers[0])["keys"]
        for family in ledger.PQ_ONLY_ALGORITHMS:
            with self.subTest(family=family):
                overlapping = deepcopy(witness)
                overlapping["witnesses"][witness_name]["keys"][family] = entropy_keys[family]
                with self.assertRaisesRegex(history.HistoryError, "witness key is reused by a ledger role"):
                    reader(overlapping)

    def test_retained_registry_credentials_remain_separate_after_permanent_exit(self):
        reserved = "disposable-validator-public-key"
        unrelated = "disposable-witness-public-key"
        reservation = {"key_fingerprints": [codec.digest("revoked-validator-key", reserved)]}
        state = {"accounts": {}, "validators": {}}
        for exited in (False, True):
            with self.subTest(exited=exited):
                state["validator_registry_reservations"] = {"eligible-seat": {**reservation, "exited": exited}}
                history._check_no_role_overlap(state, {unrelated})
                with self.assertRaisesRegex(history.HistoryError, "witness key is reserved by the validator registry"):
                    history._check_no_role_overlap(state, {reserved})
