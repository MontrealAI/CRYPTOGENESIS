import unittest

from cryptogenesis.crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, block_message, envelope, make_genesis, make_policy,
    proof_message, tx_message,
)


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {
            name: {algorithm: cls.crypto.generate(algorithm) for algorithm in DEFAULT_ALGORITHMS}
            for name in ("alice", "bob", "prepared", "replacement", "v1", "v2", "v3", "v4")
        }
        cls.genesis = make_genesis(
            {name: {"balance": 100 if name == "alice" else 0, "policy": make_policy(cls.keys[name].values())}
             for name in ("alice", "bob")},
            {name: make_policy(cls.keys[name].values()) for name in ("v1", "v2", "v3", "v4")},
            survivor_only_retirement=True,
        )

    def setUp(self):
        self.ledger = Ledger(self.genesis, self.crypto)

    def sign(self, actor, message, algorithms=DEFAULT_ALGORITHMS):
        return {algorithm: self.crypto.sign(self.keys[actor][algorithm], message) for algorithm in algorithms}

    def quorum(self, message, algorithms=DEFAULT_ALGORITHMS):
        return {validator: self.sign(validator, message, algorithms) for validator in ("v1", "v2", "v3")}

    def commit(self, item, algorithms=DEFAULT_ALGORITHMS):
        body = self.ledger.prepare_block([item])
        return self.ledger.commit({"body": body, "certificate": self.quorum(block_message(body), algorithms)})

    def policy(self, name, version, algorithms=DEFAULT_ALGORITHMS):
        return make_policy([self.keys[name][algorithm] for algorithm in algorithms], version=version)

    def prepare(self, actor="prepared"):
        body = self.ledger.transaction("set_recovery", "alice", {"policy": self.policy(actor, 1)})
        return envelope(body, self.sign("alice", tx_message(body)), self.sign(actor, proof_message(body)))

    def test_recovery_survives_one_family_retirement_and_rotates_ownership(self):
        self.assertNotIn("recovery", self.ledger.state["accounts"]["alice"])
        self.commit(self.prepare())
        survivors = tuple(algorithm for algorithm in DEFAULT_ALGORITHMS if algorithm != "ed25519")
        retire = self.ledger.transaction("retire_family", "governance", {"family": "elliptic-curve"})
        self.commit(envelope(retire, approvals=self.quorum(tx_message(retire), survivors)), survivors)
        policy = self.policy("replacement", 2, survivors)
        recover = self.ledger.transaction("recover", "alice", {"policy": policy})
        proof = self.sign("replacement", proof_message(recover), survivors)

        for identity, algorithms in (("alice", survivors), ("prepared", survivors[:1])):
            with self.subTest(identity=identity), self.assertRaises(LedgerError):
                sigs = self.sign(identity, tx_message(recover), algorithms)
                self.ledger.prepare_block([envelope(recover, sigs, proof)])

        self.commit(envelope(recover, self.sign("prepared", tx_message(recover), survivors), proof), survivors)
        record = self.ledger.state["accounts"]["alice"]
        self.assertEqual(record, {"balance": 100, "nonce": 2, "policy": policy})
        transfer = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 10})
        self.commit(envelope(transfer, self.sign("replacement", tx_message(transfer), survivors)), survivors)
        self.assertEqual(self.ledger.state["accounts"]["bob"]["balance"], 10)

    def test_preparation_requires_independent_complete_keys_and_proof(self):
        original = self.ledger.state
        for owner in ("alice", "bob", "v1"):
            with self.subTest(owner=owner), self.assertRaises(LedgerError):
                self.ledger.prepare_block([self.prepare(owner)])

        partial = self.policy("prepared", 1, DEFAULT_ALGORITHMS[:2])
        body = self.ledger.transaction("set_recovery", "alice", {"policy": partial})
        item = envelope(body, self.sign("alice", tx_message(body)),
                        self.sign("prepared", proof_message(body), DEFAULT_ALGORITHMS[:2]))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

        item = self.prepare()
        body = item["body"]
        item["proof"] = self.sign("prepared", tx_message(body))
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([item])

        downgraded = self.ledger.genesis
        downgraded["accounts"]["alice"]["policy"]["threshold"] = 3
        strict = Ledger(downgraded, self.crypto)
        body = strict.transaction("set_recovery", "alice", {"policy": self.policy("prepared", 1)})
        item = envelope(body, self.sign("alice", tx_message(body)), self.sign("prepared", proof_message(body)))
        with self.assertRaises(LedgerError):
            strict.prepare_block([item])
        self.assertEqual(self.ledger.state, original)

    def test_prepared_keys_cannot_spend_or_authorize_another_identity(self):
        self.commit(self.prepare())
        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 10})
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([envelope(body, self.sign("prepared", tx_message(body)))])
        body = self.ledger.transaction("register", "new", {"policy": self.policy("prepared", 1)})
        with self.assertRaises(LedgerError):
            self.ledger.prepare_block([envelope(body, self.sign("prepared", tx_message(body)))])

    def test_owner_revocation_and_rotation_invalidate_prepared_keys(self):
        for kind in ("clear_recovery", "rotate"):
            with self.subTest(kind=kind):
                self.ledger = Ledger(self.genesis, self.crypto)
                self.commit(self.prepare())
                payload = {"policy": self.policy("replacement", 2)} if kind == "rotate" else {}
                body = self.ledger.transaction(kind, "alice", payload)
                proof = self.sign("replacement", proof_message(body)) if kind == "rotate" else None
                self.commit(envelope(body, self.sign("alice", tx_message(body)), proof))
                self.assertNotIn("recovery", self.ledger.state["accounts"]["alice"])
                body = self.ledger.transaction("recover", "alice", {"policy": self.policy("alice", 3 if proof else 2)})
                with self.assertRaises(LedgerError):
                    self.ledger.prepare_block([envelope(
                        body, self.sign("prepared", tx_message(body)), self.sign("alice", proof_message(body))
                    )])


if __name__ == "__main__":
    unittest.main()
