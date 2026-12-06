"""Protocol acceptance and failure controls using actual OpenSSL signatures."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from cryptogenesis.codec import CodecError, MAX_BYTES, MAX_INT, canonical, digest, loads
from cryptogenesis.crypto import ALGORITHMS, DEFAULT_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, block_id, block_message, envelope, make_genesis,
    make_policy, proof_message, tx_message,
)


class CodecTests(unittest.TestCase):
    def test_canonical_order_and_roundtrip(self):
        self.assertEqual(canonical({"z": [1, True, None], "a": "value"}), b'{"a":"value","z":[1,true,null]}')
        self.assertEqual(loads(b' { "a": 4 } '), {"a": 4})
        self.assertEqual(digest("state", {"a": 1, "b": 2}), digest("state", {"b": 2, "a": 1}))
        self.assertNotEqual(digest("state", {"a": 1}), digest("block", {"a": 1}))

    def test_duplicate_fields_float_nonfinite_and_bigint_rejected(self):
        for document in ('{"a":1,"a":2}', '{"a":1.0}', '[NaN]', '[Infinity]', str(MAX_INT + 1)):
            with self.subTest(document=document), self.assertRaises(CodecError):
                loads(document)

    def test_bounded_types_depth_bytes_and_ascii(self):
        for value in (b"raw bytes", 1.5, {1: "value"}, {"name": "\u03a9"}, MAX_INT + 1):
            with self.subTest(value=value), self.assertRaises(CodecError):
                canonical(value)
        value = 0
        for _ in range(30):
            value = [value]
        with self.assertRaises(CodecError):
            canonical(value)
        with self.assertRaises(CodecError):
            loads(b" " * (MAX_BYTES + 1))
        with self.assertRaises(CodecError):
            digest("invalid\x00domain", {})


class ForgingVerifier:
    """Test-only oracle modeling complete signature-family forgery capability.

    It does not break an algorithm or alter the production backend. The oracle
    intentionally accepts arbitrary signatures for the named families.
    """

    def __init__(self, backend, families):
        self.backend, self.families = backend, set(families)

    def validate_public_key(self, algorithm, public_key):
        return self.backend.validate_public_key(algorithm, public_key)

    def verify(self, algorithm, public_key, signature, message):
        if ALGORITHMS[algorithm].family in self.families:
            return True
        return self.backend.verify(algorithm, public_key, signature, message)


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.wallets = {
            identity: {algorithm: cls.crypto.generate(algorithm) for algorithm in DEFAULT_ALGORITHMS}
            for identity in ("alice", "bob", "v1", "v2", "v3", "v4", "new", "replacement")
        }
        cls.genesis = make_genesis(
            {name: {"balance": 1000 if name == "alice" else 0, "policy": make_policy(cls.wallets[name].values())}
             for name in ("alice", "bob")},
            {name: make_policy(cls.wallets[name].values()) for name in ("v1", "v2", "v3", "v4")},
        )

    def setUp(self):
        self.ledger = Ledger(self.genesis, self.crypto)

    def sign(self, identity, message, algorithms=None):
        wallet = self.wallets[identity]
        algorithms = tuple(wallet) if algorithms is None else algorithms
        return {algorithm: self.crypto.sign(wallet[algorithm], message) for algorithm in algorithms}

    def transfer(self, amount=10, ledger=None, **kwargs):
        ledger = ledger or self.ledger
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount}, **kwargs)
        return envelope(body, self.sign("alice", tx_message(body)))

    def approvals(self, body, validators=("v1", "v2", "v3")):
        return {name: self.sign(name, tx_message(body)) for name in validators}

    def certify(self, body, validators=("v1", "v2", "v3")):
        return {"body": body, "certificate": {name: self.sign(name, block_message(body)) for name in validators}}

    def commit(self, items, ledger=None):
        ledger = ledger or self.ledger
        block = self.certify(ledger.prepare_block(items))
        return ledger.commit(block)

    def retire(self, family="elliptic-curve", ledger=None):
        ledger = ledger or self.ledger
        body = ledger.transaction("retire_family", "governance", {"family": family})
        item = envelope(body, approvals=self.approvals(body))
        self.commit([item], ledger)

    def test_transfer_real_signatures_supply_and_commitment(self):
        receipt = self.commit([self.transfer(41)])
        self.assertEqual(self.ledger.state["accounts"]["alice"]["balance"], 959)
        self.assertEqual(self.ledger.state["accounts"]["bob"]["balance"], 41)
        self.assertEqual(self.ledger.state["accounts"]["alice"]["nonce"], 1)
        self.assertEqual(self.ledger.tip, receipt["block_hash"])
        self.assertEqual(receipt["state_root"], digest("state", self.ledger.state))

    def test_state_and_genesis_accessors_are_defensive_copies(self):
        state, genesis = self.ledger.state, self.ledger.genesis
        state["accounts"]["alice"]["balance"] = 0
        genesis["accounts"]["alice"]["balance"] = 0
        self.assertEqual(self.ledger.state["accounts"]["alice"]["balance"], 1000)
        self.assertEqual(self.ledger.genesis["accounts"]["alice"]["balance"], 1000)

    def test_fork_does_not_advance_original(self):
        fork = self.ledger.fork()
        self.commit([self.transfer(21, ledger=fork)], fork)
        self.assertEqual(self.ledger.height, 0)
        self.assertEqual(fork.height, 1)
        self.assertEqual(fork.chain_id, self.ledger.chain_id)

    def test_reused_execution_requires_the_exact_proposal_and_certificate(self):
        parent = self.ledger
        body = parent.prepare_block([self.transfer(21)])
        certified = self.certify(body)
        expected = parent.fork(reuse_proposal=False)
        cold_receipt = expected.commit(certified)
        invalid = deepcopy(certified)
        invalid["certificate"].pop("v3")
        changed = deepcopy(body)
        changed["transactions"][0]["body"]["payload"]["amount"] = 22

        with self.assertRaises(LedgerError):
            parent.validate_proposal(changed)
        with patch.object(parent, "_execute", side_effect=AssertionError("duplicate execution")):
            self.assertEqual(parent.validate_proposal(deepcopy(body)), cold_receipt)
            with self.assertRaises(LedgerError):
                parent.commit(invalid)
        self.assertEqual(parent.height, 0)

        resumed = parent.fork()
        with patch.object(resumed, "_execute", side_effect=AssertionError("duplicate fork execution")):
            self.assertEqual(resumed.commit(certified), cold_receipt)
        self.assertEqual(resumed.state, expected.state)
        self.assertEqual(parent.height, 0)
        self.assertEqual(parent.state["accounts"]["bob"]["balance"], 0)
        with self.assertRaises(LedgerError):
            resumed.commit(certified)

    def test_transaction_and_block_replay_rejected(self):
        item = self.transfer()
        body = self.ledger.prepare_block([item])
        block = self.certify(body)
        self.ledger.commit(block)
        with self.assertRaises(LedgerError):
            self.ledger.commit(block)
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_cross_chain_replay_rejected(self):
        other = deepcopy(self.genesis)
        other["name"] = "different trusted genesis"
        ledger = Ledger(other, self.crypto)
        with self.assertRaises(LedgerError):
            ledger.prepare_block([self.transfer()])

    def test_payload_tampering_and_boolean_amount_rejected(self):
        item = self.transfer()
        item["body"]["payload"]["amount"] = 900
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([self.transfer(True)])

    def test_expiry_and_unexpected_fields_rejected(self):
        item = self.transfer(valid_for=1)
        self.commit([])
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])
        item = self.transfer()
        item["body"]["unexpected"] = 1
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_single_family_cannot_authorize_transfer(self):
        item = self.transfer()
        item["signatures"] = {"ed25519": item["signatures"]["ed25519"]}
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_one_compromised_family_cannot_authorize_theft(self):
        for algorithm in DEFAULT_ALGORITHMS:
            with self.subTest(algorithm=algorithm):
                ledger = Ledger(self.genesis, ForgingVerifier(self.crypto, {ALGORITHMS[algorithm].family}))
                body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1000})
                with self.assertRaises(LedgerError):
                    ledger.prepare_block([envelope(body, {algorithm: "simulated-forgery"})])
                self.assertEqual(ledger.state["accounts"]["alice"]["balance"], 1000)
                survivors = tuple(name for name in DEFAULT_ALGORITHMS if name != algorithm)
                # The actual surviving keys still authorize a legitimate transaction.
                authorized = envelope(body, self.sign("alice", tx_message(body), survivors))
                self.assertEqual(ledger.prepare_block([authorized])["height"], 1)

    def test_two_compromised_families_are_a_known_failure_control(self):
        ledger = Ledger(self.genesis, ForgingVerifier(self.crypto, {"elliptic-curve", "lattice"}))
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1000})
        attack = envelope(body, {"ed25519": "simulated-forgery", "ml-dsa-65": "simulated-forgery"})
        candidate = ledger.prepare_block([attack])
        self.assertEqual(candidate["height"], 1)
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([attack])

    def test_family_retirement_restores_two_active_family_requirement(self):
        # Before retirement, the two-family oracle defeats 2-of-3. After
        # retirement, forged retired signatures contribute zero to the count.
        ledger = Ledger(self.genesis, ForgingVerifier(self.crypto, {"elliptic-curve", "lattice"}))
        self.retire(ledger=ledger)
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1000})
        with self.assertRaises(LedgerError):
            ledger.prepare_block([envelope(body, {"ed25519": "simulated-forgery", "ml-dsa-65": "simulated-forgery"})])
        self.assertEqual(ledger.state["retired_families"], ["elliptic-curve"])

    def test_surviving_keys_migrate_with_full_new_key_possession(self):
        self.retire()
        surviving = [name for name in DEFAULT_ALGORITHMS if name != "ed25519"]
        policy = make_policy({name: self.wallets["new"][name].public_key for name in surviving}, version=2)
        body = self.ledger.transaction("rotate", "alice", {"policy": policy})
        item = envelope(body, self.sign("alice", tx_message(body), surviving), self.sign("new", proof_message(body), surviving))
        self.commit([item])
        self.assertEqual(self.ledger.state["accounts"]["alice"]["policy"], policy)
        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 23})
        self.commit([envelope(body, self.sign("new", tx_message(body), surviving))])
        self.assertEqual(self.ledger.state["accounts"]["bob"]["balance"], 23)

    def test_retired_family_cannot_be_reintroduced_by_rekeying(self):
        self.retire()
        policy = make_policy(self.wallets["new"].values(), version=2)
        body = self.ledger.transaction("rotate", "alice", {"policy": policy})
        item = envelope(body, self.sign("alice", tx_message(body)), self.sign("new", proof_message(body)))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_loss_of_a_surviving_key_prevents_migration(self):
        self.retire()
        surviving = ("ml-dsa-65", "slh-dsa-sha2-128f")
        policy = make_policy({name: self.wallets["new"][name].public_key for name in surviving}, version=2)
        body = self.ledger.transaction("rotate", "alice", {"policy": policy})
        item = envelope(body, self.sign("alice", tx_message(body), ("ml-dsa-65",)), self.sign("new", proof_message(body), surviving))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_substituted_new_keys_and_cross_domain_proofs_rejected(self):
        policy = make_policy(self.wallets["new"].values(), version=2)
        body = self.ledger.transaction("rotate", "alice", {"policy": policy})
        item = envelope(body, self.sign("alice", tx_message(body)), self.sign("new", tx_message(body)))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])
        item["proof"] = self.sign("replacement", proof_message(body))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_partial_possession_proof_rejected_even_at_threshold(self):
        body = self.ledger.transaction("rotate", "alice", {"policy": make_policy(self.wallets["new"].values(), version=2)})
        proof = self.sign("new", proof_message(body), ("ed25519", "ml-dsa-65"))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([envelope(body, self.sign("alice", tx_message(body)), proof)])

    def test_threshold_downgrade_and_algorithm_relabeling_rejected(self):
        genesis = deepcopy(self.genesis)
        genesis["accounts"]["alice"]["policy"]["threshold"] = 3
        ledger = Ledger(genesis, self.crypto)
        body = ledger.transaction("rotate", "alice", {"policy": make_policy(self.wallets["new"].values(), version=2, threshold=2)})
        with self.assertRaises(LedgerError):
            ledger.prepare_block([envelope(body, self.sign("alice", tx_message(body)), self.sign("new", proof_message(body)))])
        bad = deepcopy(self.genesis)
        bad["accounts"]["alice"]["policy"]["keys"]["ml-dsa-65"] = self.wallets["alice"]["ed25519"].public_key
        with self.assertRaises(LedgerError):
            Ledger(bad, self.crypto)

    def test_genesis_rejects_key_reuse_and_bad_validator_counts(self):
        bad = deepcopy(self.genesis)
        bad["validators"]["v4"] = deepcopy(bad["validators"]["v3"])
        with self.assertRaises(LedgerError):
            Ledger(bad, self.crypto)
        del bad["validators"]["v4"]
        with self.assertRaises(LedgerError):
            Ledger(bad, self.crypto)

    def test_quorum_missing_unknown_validator_and_family_shortfall(self):
        body = self.ledger.prepare_block([self.transfer()])
        with self.assertRaises(LedgerError):
            self.ledger.commit(self.certify(body, ("v1", "v2")))
        block = self.certify(body)
        block["certificate"]["unknown"] = block["certificate"].pop("v3")
        with self.assertRaises(LedgerError):
            self.ledger.commit(block)
        block = self.certify(body)
        block["certificate"]["v3"] = {"ed25519": block["certificate"]["v3"]["ed25519"]}
        with self.assertRaises(LedgerError):
            self.ledger.commit(block)
        self.assertEqual(self.ledger.height, 0)

    def test_governance_requires_quorum_and_correct_epoch(self):
        body = self.ledger.transaction("retire_family", "governance", {"family": "elliptic-curve"})
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([envelope(body, approvals=self.approvals(body, ("v1", "v2")))])
        item = envelope(body, approvals=self.approvals(body))
        self.commit([item])
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_validator_rotation_certificate_uses_previous_validator_keys(self):
        policy = make_policy(self.wallets["replacement"].values(), version=2)
        body = self.ledger.transaction("rotate_validator", "governance", {"validator": "v1", "policy": policy})
        item = envelope(body, proof=self.sign("replacement", proof_message(body)), approvals=self.approvals(body))
        self.commit([item])
        self.assertEqual(self.ledger.state["validators"]["v1"], policy)
        candidate = self.ledger.prepare_block([])
        stale = self.certify(candidate)
        with self.assertRaises(LedgerError):
            self.ledger.commit(stale)
        stale["certificate"]["v1"] = self.sign("replacement", block_message(candidate))
        self.ledger.commit(stale)
        self.assertEqual(self.ledger.height, 2)

    def test_registration_and_funding(self):
        body = self.ledger.transaction("register", "carol", {"policy": make_policy(self.wallets["new"].values())})
        item = envelope(body, self.sign("new", tx_message(body)))
        self.commit([item])
        self.assertEqual(self.ledger.state["accounts"]["carol"]["nonce"], 1)
        body = self.ledger.transaction("transfer", "alice", {"to": "carol", "amount": 27})
        self.commit([envelope(body, self.sign("alice", tx_message(body)))])
        self.assertEqual(self.ledger.state["accounts"]["carol"]["balance"], 27)

    def test_registration_rejects_another_owners_keys(self):
        body = self.ledger.transaction("register", "carol", {"policy": make_policy(self.wallets["alice"].values())})
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([envelope(body, self.sign("alice", tx_message(body)))])

    def test_block_parent_state_root_and_height_tampering_rejected(self):
        body = self.ledger.prepare_block([self.transfer()])
        for field, value in (("parent_hash", "wrong"), ("height", True), ("epoch", 99), ("state_root", "wrong")):
            bad = deepcopy(body)
            bad[field] = value
            with self.subTest(field=field), self.assertRaises(LedgerError):
                self.ledger.commit(self.certify(bad))
        self.assertEqual(self.ledger.height, 0)
        self.assertEqual(self.ledger.state["accounts"]["alice"]["balance"], 1000)

    def test_failure_of_later_transaction_does_not_mutate_state(self):
        first = self.transfer(950)
        second = self.transfer(100)
        second["body"]["nonce"] = 1
        second["signatures"] = self.sign("alice", tx_message(second["body"]))
        before = self.ledger.state
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([first, second])
        self.assertEqual(before, self.ledger.state)
        self.assertEqual(self.ledger.height, 0)

    def test_proposal_validation_does_not_commit(self):
        body = self.ledger.prepare_block([self.transfer()])
        receipt = self.ledger.validate_proposal(body)
        self.assertEqual(receipt["block_hash"], block_id(body))
        self.assertEqual(self.ledger.height, 0)

    def test_signature_domain_separation(self):
        body = self.ledger.prepare_block([])
        wrong = {name: self.sign(name, tx_message(body)) for name in ("v1", "v2", "v3")}
        with self.assertRaises(LedgerError):
            self.ledger.commit({"body": body, "certificate": wrong})

    def test_malformed_public_inputs_fail_closed(self):
        for value in (None, [], "text", 1, True):
            with self.subTest(value=value), self.assertRaises(LedgerError):
                self.ledger.commit(value)
            with self.subTest(value=value), self.assertRaises(LedgerError):
                self.ledger.validate_proposal(value)
        with self.assertRaises(LedgerError):
            self.ledger.transaction([], "alice", {})
        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        item = envelope(body, signatures=[])
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

    def test_state_root_validation_is_independent_of_quorum(self):
        body = self.ledger.prepare_block([self.transfer(10)])
        # Even a certificate with three genuine signatures cannot mint value by
        # supplying a state root inconsistent with deterministic execution.
        changed = self.ledger.state
        changed["accounts"]["bob"]["balance"] = 1_000_000
        body["state_root"] = digest("state", changed)
        with self.assertRaises(LedgerError):
            self.ledger.commit(self.certify(body))
        self.assertEqual(self.ledger.height, 0)

    def test_single_vote_requires_current_policy_and_exact_proposal(self):
        body = self.ledger.prepare_block([])
        vote = {"validator": "v1", "block_id": block_id(body),
                "signatures": self.sign("v1", block_message(body))}
        self.assertIsNone(self.ledger.validate_vote(body, vote))
        for field, value in (("validator", "v2"), ("block_id", "wrong"), ("signatures", {"ed25519": "forged"})):
            bad = deepcopy(vote)
            bad[field] = value
            with self.subTest(field=field), self.assertRaises(LedgerError):
                self.ledger.validate_vote(body, bad)
        vote["unexpected"] = True
        with self.assertRaises(LedgerError):
            self.ledger.validate_vote(body, vote)
        self.assertEqual(self.ledger.height, 0)

    def test_proposals_reserve_capacity_for_finality_certificate(self):
        body = self.ledger.prepare_block([])
        body["transactions"] = ["x" * 250_000 for _ in range(8)]
        # It fits the generic2MiB decoder, but cannot safely be offered for a
        # durable vote because adding a certificate would exceed that limit.
        canonical(body)
        with self.assertRaisesRegex(LedgerError, "certificate"):
            self.ledger.validate_proposal(body)


if __name__ == "__main__":
    unittest.main()
