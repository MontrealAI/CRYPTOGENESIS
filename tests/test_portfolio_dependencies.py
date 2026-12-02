from itertools import combinations
import tempfile
import unittest
from pathlib import Path

from cryptogenesis import crypto, ledger, wallet, portfolio_dependencies as model
from cryptogenesis.sovereign_portfolio import EDWARDS, HASH, LATTICE, RSA
from tests.test_sovereign_research import fixture


def policy(algorithms, minimum=2):
    return {"threshold": minimum, "keys": dict.fromkeys(algorithms), "version": 1}


class RoleDependenciesTests(unittest.TestCase):
    def setUp(self):
        self.pq = ("ml-dsa-65", "slh-dsa-sha2-128f")
        hybrid = policy(("ed25519", *self.pq))
        self.state = {"accounts": {
            "alice": {"balance": 1, "policy": hybrid, "recovery": policy(self.pq)},
            "bob": {"balance": 1, "policy": policy(("ed25519", "ml-dsa-65"))}},
            "validators": {name: hybrid for name in ("v1", "v2", "v3", "v4")}, "retired_families": []}
        self.faults = model.scenarios("alice", self.state["validators"], 3)

    def test_heterogeneous_enrollment_and_recovery_have_distinct_outcomes(self):
        alice = model.assess(self.state, 3, "alice", self.faults["shor"], "ledger")
        bob = model.assess(self.state, 3, "bob", self.faults["shor"], "ledger")
        self.assertTrue(alice["honest_transaction_authorization_and_quorum"])
        self.assertFalse(bob["honest_transaction_authorization_and_quorum"])
        self.assertIsNone(bob["honest_prepared_recovery_and_quorum"])
        lost = model.assess(self.state, 3, "alice", self.faults["one-owner-device-lost"], "ledger")
        self.assertFalse(lost["honest_transaction_authorization_and_quorum"])
        self.assertTrue(lost["honest_prepared_recovery_and_quorum"])
        captured = model.assess(self.state, 3, "alice", self.faults["one-owner-device-exposed"], "ledger")
        self.assertEqual(captured["funded_accounts_outside_ownership_safety"], ["alice"])
        self.assertTrue(captured["consensus_safety_from_honest_intersection"])

    def test_faulted_consensus_withholds_without_forged_certificate(self):
        for size in (4, 7):
            quorum = 2 * (size // 3) + 1
            self.state["validators"] = {str(i): policy(self.pq) for i in range(size)}
            faults = model.scenarios("alice", self.state["validators"], quorum)
            partition = model.assess(self.state, quorum, "alice", faults["shor-plus-byzantine-and-partition"], "ledger")
            self.assertTrue(partition["consensus_safety_from_honest_intersection"])
            self.assertFalse(partition["honest_governance_approval_quorum"])
            beyond = model.assess(self.state, quorum, "alice", faults["byzantine-budget-exceeded"], "ledger")
            self.assertFalse(beyond["consensus_safety_from_honest_intersection"])
            self.assertFalse(beyond["adversary_holds_governance_and_certificate_quorum"])

    def test_alternative_policy_cannot_count_two_classical_credentials_as_independent(self):
        self.assertTrue(model.authorize({EDWARDS, RSA}, {"threshold": 2}, "ledger"))
        self.assertFalse(model.authorize({EDWARDS, RSA}, {"threshold": 2}, "distinct-assumption-groups"))
        self.assertTrue(model.authorize({RSA, LATTICE}, {"threshold": 2}, "distinct-assumption-groups"))
        self.assertFalse(model.authorize({RSA, LATTICE}, {"threshold": 2}, "both-enrolled-pq"))
        self.assertTrue(model.authorize({HASH, LATTICE}, {"threshold": 2}, "both-enrolled-pq"))
        self.assertFalse(model.authorize({HASH, LATTICE}, {"threshold": 3}, "both-enrolled-pq"))

    def test_commitment_failure_and_shared_keygen_have_different_effects(self):
        integrity = model.assess(self.state, 3, "alice", self.faults["both-commitments-broken"], "ledger")
        self.assertFalse(integrity["consensus_safety_from_honest_intersection"])
        self.assertFalse(integrity["adversary_holds_governance_and_certificate_quorum"])
        entropy = model.assess(self.state, 3, "alice", self.faults["shared-keygen-entropy-exposed"], "ledger")
        self.assertEqual(entropy["funded_accounts_outside_ownership_safety"], ["alice", "bob"])
        self.assertTrue(entropy["adversary_holds_governance_and_certificate_quorum"])

    def test_algebra_agrees_with_native_spending_authorization_for_every_signature_subset(self):
        backend = crypto.OpenSSLCrypto()
        owners = wallet.new_keys(backend)
        validators = {str(i): ledger.make_policy(wallet.new_keys(backend).values()) for i in range(4)}
        message = b"CRYPTOGENESIS/Public-Qualification/portfolio"
        signed = wallet.sign_message(backend, owners, message)
        for threshold in (2, 3):
            rules = ledger.make_policy(owners.values(), threshold=threshold)
            genesis = ledger.make_genesis({"alice": {"balance": 1, "policy": rules}}, validators)
            chain = ledger.Ledger(genesis, backend)
            for size in range(4):
                for subset in combinations(signed, size):
                    bundle = {name: signed[name] for name in subset}
                    families = {crypto.SUPPORTED_ALGORITHMS[name].family for name in subset}
                    try:
                        chain.authorize_account_statement("alice", bundle, message)
                    except ledger.LedgerError:
                        accepted = False
                    else:
                        accepted = True
                    self.assertEqual(model.authorize(families, rules, "ledger"), accepted)

    def test_model_starts_from_actual_archived_policies_and_honors_tip(self):
        with tempfile.TemporaryDirectory() as folder:
            path, _, pin = fixture(Path(folder))
            result = model.replay(path, "alice", (0, 2), pin["block_id"])
            self.assertEqual(result["terminal_height"], 3)
            self.assertEqual([at["height"] for at in result["evaluations"]], [0, 2])
            for phase in result["evaluations"]:
                normal = phase["scenarios"]["normal"]["policies"]["ledger"]
                self.assertEqual(len(normal["available_validators"]), 4)
                self.assertTrue(normal["honest_transaction_authorization_and_quorum"])
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                model.replay(path, "alice", (0,), "wrong")
