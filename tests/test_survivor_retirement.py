"""Real-signature retirement rules under both genesis commitments."""

import unittest
from types import SimpleNamespace

from cryptogenesis.crypto import ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, block_id, block_message, envelope, make_genesis, make_policy, tx_message,
)
from cryptogenesis.wallet import new_keys, sign_message
from qualification.unified_rules import Routes


class SurvivorRetirementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.validators = ("v1", "v2", "v3", "v4")
        cls.keys = {name: new_keys(cls.crypto) for name in ("alice", "bob", *cls.validators)}
        cls.accounts = {
            name: {"balance": balance, "policy": make_policy(cls.keys[name].values())}
            for name, balance in (("alice", 40), ("bob", 0))
        }
        cls.policies = {name: make_policy(cls.keys[name].values()) for name in cls.validators}
        cls.legacy = make_genesis(cls.accounts, cls.policies)
        cls.strict = make_genesis(cls.accounts, cls.policies, survivor_only_retirement=True)

    def signatures(self, message, retired=()):
        return {name: sign_message(self.crypto, self.keys[name], message, retired=retired)
                for name in self.validators[:3]}

    def test_new_genesis_binds_survivors_while_legacy_replays(self):
        old = Ledger(self.legacy, self.crypto)
        new = Ledger(self.strict, self.crypto)
        self.assertNotEqual(old.chain_id, new.chain_id)
        family = "elliptic-curve"
        transaction = old.transaction("retire_family", "governance", {"family": family})
        approvals = self.signatures(tx_message(transaction))
        proposal = old.prepare_block([envelope(transaction, approvals=approvals)])
        certificate = self.signatures(block_message(proposal))
        old.commit({"body": proposal, "certificate": certificate})
        self.assertEqual(old.state["retired_families"], [family])

    def test_all_three_retirement_transitions_require_both_survivors(self):
        for family in tuple(spec.family for spec in ALGORITHMS.values()):
            with self.subTest(family=family):
                ledger = Ledger(self.strict, self.crypto)
                doomed = next(name for name, spec in ALGORITHMS.items() if spec.family == family)
                transaction = ledger.transaction("retire_family", "governance", {"family": family})
                message = tx_message(transaction)
                with self.assertRaisesRegex(LedgerError, "only surviving"):
                    ledger.prepare_block([envelope(transaction, approvals=self.signatures(message))])

                retired = ledger.governance_retired_families(family)
                approvals = self.signatures(message, retired)
                partial = {name: dict(list(signed.items())[:1]) for name, signed in approvals.items()}
                with self.assertRaisesRegex(LedgerError, "insufficient distinct active"):
                    ledger.prepare_block([envelope(transaction, approvals=partial)])
                proposal = ledger.prepare_block([envelope(transaction, approvals=approvals)])
                self.assertEqual(ledger.finality_retired_families(proposal), [family])
                receipt = Routes._inspect_proposal(SimpleNamespace(ledger=ledger, state=ledger.state), proposal)
                self.assertEqual(receipt["block_hash"], block_id(proposal))
                self.assertEqual(receipt["retired_families"], [family])
                self.assertEqual(ledger.state["retired_families"], [])

                signed = self.signatures(block_message(proposal))
                vote = {"validator": "v1", "block_id": block_id(proposal), "signatures": signed["v1"]}
                with self.assertRaisesRegex(LedgerError, "only surviving"):
                    ledger.validate_vote(proposal, vote)
                with self.assertRaisesRegex(LedgerError, "only surviving"):
                    ledger.commit({"body": proposal, "certificate": signed})
                self.assertEqual(ledger.height, 0)

                certificate = self.signatures(block_message(proposal), [family])
                block = {"body": proposal, "certificate": certificate}
                ledger.validate_vote(proposal, {**vote, "signatures": certificate["v1"]})
                ledger.commit(block)
                self.assertNotIn(doomed, certificate["v1"])
                next_family = next(spec.family for spec in ALGORITHMS.values() if spec.family != family)
                second = ledger.transaction("retire_family", "governance", {"family": next_family})
                with self.assertRaisesRegex(LedgerError, "at least two signature families"):
                    ledger.prepare_block([envelope(second, approvals=self.signatures(tx_message(second), [family]))])

                transfer = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 3})
                authorization = sign_message(self.crypto, self.keys["alice"], tx_message(transfer), retired=[family])
                successor = ledger.prepare_block([envelope(transfer, signatures=authorization)])
                successor_block = {"body": successor, "certificate": self.signatures(block_message(successor), [family])}
                ledger.commit(successor_block)

                replay = Ledger(self.strict, self.crypto)
                replay.commit(block)
                replay.commit(successor_block)
                self.assertEqual(replay.state, ledger.state)
                self.assertEqual(replay.state["accounts"]["bob"]["balance"], 3)


if __name__ == "__main__":
    unittest.main()
