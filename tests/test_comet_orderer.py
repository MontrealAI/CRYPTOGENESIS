"""Defensive checks for ordered relay admission and cursor semantics."""

import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from cryptogenesis import comet_orderer, ledger, wallet


class OrderedRelayTests(unittest.TestCase):
    def test_admission_is_bound_to_chain_and_independently_supplied_commitment(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "admission.json"
            manifest = {"schema": comet_orderer.ADMISSION, "native_chain_id": "fixture",
                        "envelopes_sha256": ["a" * 64]}
            wallet.write_json(path, manifest)
            pin = comet_orderer.admission_commitment(manifest)
            self.assertEqual(comet_orderer._admitted(path, pin, "fixture"), {"a" * 64})
            with self.assertRaisesRegex(comet_orderer.OrdererError, "pinned stream"):
                comet_orderer._admitted(path, pin, "different genesis")
            with self.assertRaisesRegex(comet_orderer.OrdererError, "pinned stream"):
                comet_orderer._admitted(path, "0" * 64, "fixture")

    def test_only_definite_application_rejection_can_advance(self):
        coordinator, chain = Mock(), Mock()
        position = {"envelope_sha256": "a" * 64}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            chain.prepare_block.side_effect = ledger.LedgerError("insufficient distinct active signature families")
            result = comet_orderer._execute(coordinator, path, chain, [], {}, {}, position)
            self.assertEqual(result, (None, "native_family_threshold"))
            chain.prepare_block.side_effect = ledger.LedgerError("invalid signature")
            with self.assertRaisesRegex(comet_orderer.OrdererError, "could not be established"):
                comet_orderer._execute(coordinator, path, chain, [], {}, {}, position)
            coordinator.resume.assert_not_called()

    def test_namespace_canonicalization_and_unowned_content(self):
        envelope = {"body": {}, "proof": {}, "signatures": {}, "approvals": {}}
        raw = comet_orderer.orderable(envelope)
        decoded = comet_orderer._payload(base64.b64encode(raw).decode("ascii"))
        self.assertEqual(comet_orderer._signed_transaction(decoded), envelope)
        self.assertIsNone(comet_orderer._payload(base64.b64encode(b"not ledger data").decode("ascii")))
        with self.assertRaisesRegex(comet_orderer.OrdererError, "canonical"):
            comet_orderer._signed_transaction(decoded + b" ")
