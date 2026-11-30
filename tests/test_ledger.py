import unittest

from cryptogenesis import codec, crypto, ledger


class LedgerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.algs = tuple(crypto.ALGORITHMS)
        cls.council = crypto.generate()
        cls.alice = crypto.generate()
        cls.bob = crypto.generate()
        cls.spare = crypto.generate()
        cls.recovery = crypto.generate()
        cls.genesis = {
            "network": "genesis-unit-test",
            "validators": {str(index): crypto.generate()[0] for index in range(4)},
            "council": cls.council[0],
            "accounts": {
                "alice": {"balance": 100, "keys": cls.alice[0]},
                "bob": {"balance": 5, "keys": cls.bob[0]},
            },
        }
        cls.initial = ledger.genesis_state(cls.genesis)

    def setUp(self):
        self.state = self.initial

    def body(self, kind, state=None, **fields):
        current = self.state if state is None else state
        return {
            "kind": kind, "network": current["network"], "genesis_hash": current["genesis_hash"],
            "epoch": current["epoch"], **fields,
        }

    def signed(self, body, credentials, algorithms=None, proof_credentials=None):
        allowed = self.algs[:2] if algorithms is None else algorithms
        tx = {"body": body, "signatures": crypto.sign(credentials[1], ledger.tx_message(body), allowed)}
        if proof_credentials is not None:
            active = tuple(algorithm for algorithm in self.algs if algorithm in body["keys"])
            tx["proof"] = crypto.sign(proof_credentials[1], ledger.proof_message(body), active)
        return tx

    def transfer(self, **fields):
        return self.body("transfer", **{"account": "alice", "to": "bob", "nonce": 0, "amount": 7, **fields})

    def test_valid_transfer_preserves_total_and_rejects_replay(self):
        before = codec.canonical(self.state)
        tx = self.signed(self.transfer(), self.alice)
        updated = ledger.transition(self.state, tx)
        self.assertEqual(updated["accounts"]["alice"]["balance"], 93)
        self.assertEqual(updated["accounts"]["bob"]["balance"], 12)
        self.assertEqual(updated["issued"], 105)
        self.assertEqual(sum(entry["balance"] for entry in updated["accounts"].values()), 105)
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(updated, tx)
        self.assertEqual(codec.canonical(self.state), before)

    def test_every_single_family_fails_to_authorize(self):
        before = codec.canonical(self.state)
        for algorithm in self.algs:
            with self.subTest(algorithm=algorithm):
                tx = self.signed(self.transfer(), self.alice, (algorithm,))
                with self.assertRaises(ledger.LedgerError):
                    ledger.transition(self.state, tx)
        self.assertEqual(codec.canonical(self.state), before)

    def test_wrong_scope_and_malformed_amount_fail(self):
        wrong_network = self.body("transfer", account="alice", to="bob", nonce=0, amount=7, network="other")
        for body in (wrong_network, self.transfer(amount=True), self.transfer(amount=-1), self.transfer(to="alice")):
            with self.assertRaises(ledger.LedgerError):
                ledger.transition(self.state, self.signed(body, self.alice))
        transaction = self.signed(self.transfer(), self.alice)
        transaction["body"]["amount"] = 8
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, transaction)

    def test_same_network_name_different_genesis_fails(self):
        allocations = {**self.genesis["accounts"], "bob": {"balance": 6, "keys": self.bob[0]}}
        alternate = ledger.genesis_state({**self.genesis, "accounts": allocations})
        transaction = self.signed(self.transfer(), self.alice)
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(alternate, transaction)

    def test_retirement_requires_survivors_and_rejects_old_policy(self):
        for retiring in self.algs:
            with self.subTest(retiring=retiring):
                survivors = tuple(name for name in self.algs if name != retiring)
                retire = self.body("retire", algorithm=retiring, nonce=0)
                wrong = self.signed(retire, self.council, (retiring, survivors[0]))
                with self.assertRaises(ledger.LedgerError):
                    ledger.transition(self.state, wrong)
                updated = ledger.transition(self.state, self.signed(retire, self.council, survivors))
                self.assertEqual(updated["epoch"], 1)
                self.assertEqual(updated["policy_nonce"], 1)
                self.assertEqual(updated["retired"], [retiring])
                self.assertEqual(updated["active"], list(survivors))
                body = self.transfer()
                with self.assertRaises(ledger.LedgerError):
                    ledger.transition(updated, self.signed(body, self.alice, survivors))
                body["epoch"] = 1
                with self.assertRaises(ledger.LedgerError):
                    ledger.transition(updated, self.signed(body, self.alice, self.algs))
                transferred = ledger.transition(updated, self.signed(body, self.alice, survivors))
                self.assertEqual(transferred["accounts"]["alice"]["balance"], 93)
                next_retirement = self.body("retire", state=updated, algorithm=survivors[0], nonce=1)
                with self.assertRaises(ledger.LedgerError):
                    ledger.transition(updated, self.signed(next_retirement, self.council, survivors))

    def test_rotation_binds_replacement_proof_and_preserves_identity(self):
        body = self.body("rotate", account="alice", nonce=0, keys=self.spare[0])
        missing = self.signed(body, self.alice)
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, missing)
        wrong_proof = self.signed(body, self.alice, proof_credentials=self.bob)
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, wrong_proof)
        updated = ledger.transition(self.state, self.signed(body, self.alice, proof_credentials=self.spare))
        self.assertEqual(updated["accounts"]["alice"]["balance"], 100)
        self.assertEqual(updated["accounts"]["alice"]["keys"], self.spare[0])
        body = self.transfer(nonce=1)
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(updated, self.signed(body, self.alice))
        ledger.transition(updated, self.signed(body, self.spare))

    def test_recovery_requires_prepared_separate_credentials(self):
        replace = self.body("recover", account="alice", nonce=0, keys=self.spare[0])
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, self.signed(replace, self.recovery, proof_credentials=self.spare))
        reused = self.body("set_recovery", account="alice", nonce=0, keys=self.alice[0])
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, self.signed(reused, self.alice, proof_credentials=self.alice))
        prepare = self.body("set_recovery", account="alice", nonce=0, keys=self.recovery[0])
        updated = ledger.transition(
            self.state, self.signed(prepare, self.alice, proof_credentials=self.recovery)
        )
        replace["nonce"] = 1
        recovered = ledger.transition(
            updated, self.signed(replace, self.recovery, proof_credentials=self.spare)
        )
        self.assertEqual(recovered["accounts"]["alice"]["balance"], 100)
        self.assertEqual(recovered["accounts"]["alice"]["keys"], self.spare[0])
        self.assertEqual(recovered["accounts"]["alice"]["recovery"], {})

        clear = self.body("clear_recovery", account="alice", nonce=1)
        revoked = ledger.transition(updated, self.signed(clear, self.alice))
        replace["nonce"] = 2
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(revoked, self.signed(replace, self.recovery, proof_credentials=self.spare))

    def test_creation_proves_credential_possession_and_is_zero_issuance(self):
        identifier = ledger.account_id(self.spare[0])
        create = self.body("create", account=identifier, keys=self.spare[0])
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(self.state, self.signed(create, self.spare))
        tx = self.signed(create, self.spare, self.algs)
        updated = ledger.transition(self.state, tx)
        self.assertEqual(updated["accounts"][identifier]["balance"], 0)
        self.assertEqual(updated["issued"], self.state["issued"])
        with self.assertRaises(ledger.LedgerError):
            ledger.transition(updated, tx)

    def test_genesis_rejects_shared_validator_key(self):
        validators = {**self.genesis["validators"], "extra": self.genesis["validators"]["0"]}
        with self.assertRaises(ledger.LedgerError):
            ledger.genesis_state({**self.genesis, "validators": validators})


if __name__ == "__main__":
    unittest.main()
