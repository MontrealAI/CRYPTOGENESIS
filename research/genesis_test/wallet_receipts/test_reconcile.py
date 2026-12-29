"""Offline receipt regression, using one new temporary in-process wallet chain."""
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import wallet
from qualification.wallet_journey import JourneyNetwork

import reconcile as audit


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scope = ExitStack()
        cls.addClassCleanup(scope.close)
        cls.folder = Path(scope.enter_context(TemporaryDirectory()))
        net = JourneyNetwork(cls.folder, scope, in_process=True)
        cls.root = net.mirror
        cls.control = cls.folder / "review.json"
        cls.checkpoint = wallet.read_json(net.bundle_path)
        wallet.write_json(cls.root / "genesis.json", net.initial.genesis)
        wallet.write_json(cls.root / "witness-policy.json", net.witness_policy)
        wallet.write_json(cls.root / "checkpoint.json", cls.checkpoint)
        cls.review = dict(chain_id=net.initial.chain_id, genesis=audit.digest(net.initial.genesis),
                          policy=net.witness_pin, height=1, tip=net.ledger.tip,
                          root=net.ledger.state_commitment(), payment=dict(id=net.first_transaction,
                          height=1, block_id=net.ledger.tip, sender="sponsor", recipient="recipient",
                          amount=1, fee=9, nonce=0))

    def run_row(self, row, *, pin=None, historical=False):
        wallet.write_json(self.control, row, replace=True)
        return audit.reconcile(self.root, self.control, pin or audit.digest(row), historical=historical)

    def test_conservation_and_original_receipt(self):
        value = self.run_row(self.review)
        self.assertEqual(value["occurrences"], 1)
        self.assertEqual(value["receipt"]["id"], self.review["payment"]["id"])
        self.assertEqual(value["block_balances"]["sponsor"]["after"], "9007199254840983")
        self.assertEqual(value["block_balances"]["treasury"]["after"], "9")
        self.assertFalse(value["field_acceptance"])

    def test_expiry_and_historical_separation(self):
        with patch.object(audit, "time", return_value=self.checkpoint["statement"]["valid_until"]):
            with self.assertRaises(ValueError):
                self.run_row(self.review)
            self.assertEqual(self.run_row(self.review, historical=True)["mode"], "historical-at-issuance")

    def test_expiry_during_replay(self):
        statement = self.checkpoint["statement"]
        with patch.object(audit, "time", side_effect=[statement["issued_at"], statement["valid_until"]]):
            with self.assertRaises(ValueError):
                self.run_row(self.review)

    def test_independent_pin(self):
        with self.assertRaises(ValueError):
            self.run_row(self.review, pin="a"*64)

    def test_unrelated_anchor_or_terminal(self):
        for field in ("genesis", "chain_id", "policy", "root", "tip"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_row({**self.review, field: "0"*len(self.review[field])})

    def test_terms_and_absence(self):
        for key, value in dict(amount=True, nonce=1, fee=10, recipient="other", id="a"*64).items():
            row = deepcopy(self.review)
            row["payment"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_row(row)

    def test_concurrent_effects(self):
        accounts = {a: dict(balance=100, nonce=0) for a in ("a", "b", "c")}
        def transfer(actor, recipient, units):
            return dict(body=dict(kind="transfer", actor=actor, payload=dict(to=recipient, amount=units, fee=9)))
        body = dict(transactions=[transfer("a", "b", 10), transfer("b", "a", 7)])
        after = {a: dict(balance=b, nonce=n) for a, b, n in (("a", 88, 1), ("b", 94, 1), ("c", 118, 0))}
        audit.movements(body, accounts, after, "c")
        after["c"]["balance"] -= 1
        with self.assertRaises(ValueError):
            audit.movements(body, accounts, after, "c")


if __name__ == "__main__":
    unittest.main()
