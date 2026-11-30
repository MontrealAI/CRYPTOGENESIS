from copy import deepcopy
import unittest

from cryptogenesis.crypto import DEFAULT_ALGORITHMS, SUPPORTED_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, RESEARCH_RESERVE_ALGORITHM, block_message, envelope,
    make_genesis, make_policy, proof_message, tx_message,
)
from cryptogenesis.wallet import new_keys, sign_message


class ReserveProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.validators = tuple(f"validator-{number}" for number in range(1, 5))
        cls.identities = ("alice", "bob", *cls.validators)
        cls.original = {identity: new_keys(cls.crypto) for identity in cls.identities}
        cls.replacement = {
            identity: new_keys(cls.crypto, ("ml-dsa-65", "slh-dsa-sha2-128f", RESEARCH_RESERVE_ALGORITHM))
            for identity in cls.identities
        }
        cls.accounts = {identity: {"balance": 1000 if identity == "alice" else 0,
                                   "policy": make_policy(cls.original[identity].values())}
                        for identity in ("alice", "bob")}
        cls.policies = {name: make_policy(cls.original[name].values()) for name in cls.validators}

    def setUp(self):
        self.genesis = make_genesis(self.accounts, self.policies, research_reserve=True)
        self.ledger = Ledger(self.genesis, self.crypto)
        self.keys = dict(self.original)
        self.blocks = []

    def sign(self, identity, message, retired=()):
        return sign_message(self.crypto, self.keys[identity], message, retired=retired)

    def quorum_sign(self, message, retired=()):
        return {identity: self.sign(identity, message, retired) for identity in self.validators[:3]}

    def governance(self, kind, payload, retired=()):
        body = self.ledger.transaction(kind, "governance", payload)
        return envelope(body, approvals=self.quorum_sign(tx_message(body), retired))

    def commit(self, transaction):
        body = self.ledger.prepare_block([transaction])
        retired = self.ledger.finality_retired_families(body)
        block = {"body": body, "certificate": self.quorum_sign(block_message(body), retired)}
        self.ledger.commit(block)
        self.blocks.append(block)
        return block

    def retire(self, family):
        retired = self.ledger.governance_retired_families(family)
        return self.commit(self.governance("retire_family", {"family": family}, retired))

    def admission(self):
        return self.governance("admit_reserve", {"algorithm": RESEARCH_RESERVE_ALGORITHM},
                               self.ledger.state["retired_families"])

    def migrate(self, identity):
        replacement = self.replacement[identity]
        policy = make_policy(replacement.values(), version=2)
        retired = self.ledger.state["retired_families"]
        if identity in self.validators:
            body = self.ledger.transaction("rotate_validator", "governance", {"validator": identity, "policy": policy})
            signature, approvals = None, self.quorum_sign(tx_message(body), retired)
        else:
            body = self.ledger.transaction("rotate", identity, {"policy": policy})
            signature, approvals = self.sign(identity, tx_message(body), retired), None
        self.commit(envelope(body, signature, sign_message(self.crypto, replacement, proof_message(body)), approvals))
        self.keys[identity] = replacement

    def test_reserve_is_rejected_before_admission_and_on_legacy_chain(self):
        admission = self.admission()
        with self.assertRaisesRegex(LedgerError, "prior elliptic-curve retirement"):
            self.ledger.prepare_block([admission])
        self.assertEqual(self.ledger.active_algorithms, DEFAULT_ALGORITHMS)

        keys = {name: self.replacement["alice"][name] for name in ("ml-dsa-65", RESEARCH_RESERVE_ALGORITHM)}
        policy = make_policy(keys.values(), version=2)
        body = self.ledger.transaction("rotate", "alice", {"policy": policy})
        unauthorized = envelope(body, self.sign("alice", tx_message(body)),
                                sign_message(self.crypto, keys, proof_message(body)))
        snapshot = self.ledger.state
        with self.assertRaisesRegex(LedgerError, "not admitted"):
            self.ledger.prepare_block([unauthorized])
        self.assertEqual(self.ledger.state, snapshot)

        legacy = Ledger(make_genesis(self.accounts, self.policies, survivor_only_retirement=True), self.crypto)
        body = legacy.transaction("admit_reserve", "governance", {"algorithm": RESEARCH_RESERVE_ALGORITHM})
        with self.assertRaisesRegex(LedgerError, "unavailable"):
            legacy.prepare_block([envelope(body, approvals=self.quorum_sign(tx_message(body)))])
        self.assertNotIn("admitted_reserves", legacy.state)

    def test_reserve_admission_requires_quorum_and_its_own_certificate(self):
        self.retire("elliptic-curve")
        admission = self.admission()
        short = deepcopy(admission)
        short["approvals"].pop(self.validators[0])
        with self.assertRaisesRegex(LedgerError, "3 distinct"):
            self.ledger.prepare_block([short])

        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        transfer = envelope(body, self.sign("alice", tx_message(body), ("elliptic-curve",)))
        with self.assertRaisesRegex(LedgerError, "own block"):
            self.ledger.prepare_block([admission, transfer])

        block = self.commit(admission)
        for approvals in block["certificate"].values():
            self.assertNotIn(RESEARCH_RESERVE_ALGORITHM, approvals)
        self.assertIn(RESEARCH_RESERVE_ALGORITHM, self.ledger.active_algorithms)
        with self.assertRaisesRegex(LedgerError, "stale governance"):
            self.ledger.prepare_block([admission])

    def test_second_retirement_requires_registered_and_replayable_survivors(self):
        self.retire("elliptic-curve")
        self.commit(self.admission())
        with self.assertRaisesRegex(LedgerError, "every validator policy"):
            self.ledger.governance_retired_families("hash-based")
        for validator in self.validators:
            self.migrate(validator)
        with self.assertRaisesRegex(LedgerError, "funded account"):
            self.ledger.governance_retired_families("hash-based")
        for account in ("alice", "bob"):
            self.migrate(account)
        self.retire("hash-based")
        self.assertEqual(self.ledger.active_algorithms, ("ml-dsa-65", RESEARCH_RESERVE_ALGORITHM))

        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 7})
        retired = self.ledger.state["retired_families"]
        signatures = self.sign("alice", tx_message(body), retired)
        self.assertEqual({SUPPORTED_ALGORITHMS[name].family for name in signatures}, {"lattice", "integer-factorization"})
        with self.assertRaisesRegex(LedgerError, "insufficient distinct active"):
            self.ledger.prepare_block([envelope(body, {RESEARCH_RESERVE_ALGORITHM: signatures[RESEARCH_RESERVE_ALGORITHM]})])
        self.commit(envelope(body, signatures))

        replay = Ledger(self.genesis, self.crypto)
        for block in self.blocks:
            replay.commit(block)
        self.assertEqual(replay.tip, self.ledger.tip)
        self.assertEqual(replay.state, self.ledger.state)
        self.assertEqual(replay.state["accounts"]["alice"]["balance"], 993)
        self.assertEqual(replay.state["accounts"]["bob"]["balance"], 7)
