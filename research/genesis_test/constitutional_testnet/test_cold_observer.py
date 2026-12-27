"""Check the comparison policy separately from native execution in CI."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from cold_observer import inspect


class ColdObserverTests(TestCase):
    def setUp(self):
        self.pins = dict(height=2, chain="test", tip="second", state="state",
                         supply=100, receipt_height=1, receipt_block="first", transaction="tx")
        self.store, self.sdk = Mock(), Mock()
        self.store.validator = None
        self.store.ledger = SimpleNamespace(height=2, chain_id="test", tip="second",
            state_commitment=lambda: "state", state={"accounts": {"a": {"balance": 100}}})
        self.store.db.execute.return_value.fetchone.return_value = ("ok",)
        self.sdk.certify.return_value = dict(chain_id="test", block_id="first", height=1,
                                             id="tx", state="verified")

    def test_reads_original_receipt_from_store(self):
        self.assertEqual(inspect(self.store, self.sdk, self.pins)["id"], "tx")
        self.store.block.assert_called_once_with(1)
        self.sdk.certify.assert_called_once_with([self.store.block.return_value], "tx")

    def test_each_pin_is_required(self):
        for field in self.pins:
            with self.subTest(field=field), self.assertRaises(ValueError):
                inspect(self.store, self.sdk, {**self.pins, field: "wrong"})

    def test_missing_receipt_and_signer_refused(self):
        self.sdk.certify.return_value = None
        with self.assertRaises(ValueError):
            inspect(self.store, self.sdk, self.pins)
        self.store.validator = "seat-0"
        with self.assertRaisesRegex(ValueError, "observer role"):
            inspect(self.store, self.sdk, self.pins)
