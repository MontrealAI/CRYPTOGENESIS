"""Regression controls for the separately opted-in TEST consensus envelope."""

from copy import deepcopy
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock

from cryptogenesis import codec, governance, ledger, wallet
from qualification.distributed_peer import _Handler
from qualification.native_history import seal_reader
from qualification.peer_tls_fixture import OBSERVER, lab_transport
from qualification.unified_network import read_retained_seal
from qualification.unified_rules import StandardNativeLedger


class ExpandedTestProfileChecks(unittest.TestCase):
    def genesis(self, seats, capacity):
        def policy(identity):
            return {"threshold": 2, "version": 1,
                    "keys": {suite: f"{identity}-{suite}" for suite in ledger.PQ_ONLY_ALGORITHMS}}

        return ledger.make_genesis(
            {"alice": {"balance": 1000, "policy": policy("alice")}},
            {f"validator-{i}": policy(f"validator-{i}") for i in range(seats)},
            "Expanded TEST profile boundary checks", pq_only=True, native_rounds=True,
            sustained_rounds=True, validator_replacement=True,
            governors={f"governor-{i}": policy(f"governor-{i}") for i in range(4)},
            native_asset={"symbol": "TEST", "decimals": 0}, validator_capacity=capacity,
        )

    def test_roster_and_asset_admission_remain_explicit(self):
        crypto = Mock(validate_public_key=Mock(return_value=True))
        old_genesis = self.genesis(4, ledger.EXPANDABLE_VALIDATOR_PROFILE)
        original = StandardNativeLedger(old_genesis, crypto)
        self.assertEqual(original.round_envelope_budget, codec.MAX_BYTES)
        self.assertEqual(original.validator_roster_limit, 13)
        with self.assertRaisesRegex(ledger.LedgerError, "four or seven"):
            StandardNativeLedger(self.genesis(25, ledger.EXPANDABLE_VALIDATOR_PROFILE), crypto)

        new_genesis = self.genesis(25, ledger.EXPANDED_TEST_PROFILE)
        expanded = StandardNativeLedger(new_genesis, crypto)
        self.assertEqual(expanded.quorum, 17)
        self.assertEqual(expanded.round_envelope_budget, ledger.EXPANDED_TEST_ROUND_BYTES)
        self.assertEqual(expanded.block_body_budget, original.block_body_budget)
        with self.assertRaisesRegex(ledger.LedgerError, "four to 25"):
            StandardNativeLedger(self.genesis(26, ledger.EXPANDED_TEST_PROFILE), crypto)
        for field, value in (
            ("native_asset", {"symbol": "SOV", "decimals": 9}),
            ("financial_authority", "11"),
            ("validator_economics", {}),
            ("evolution_registry", {}),
        ):
            alternate = deepcopy(new_genesis)
            alternate[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ledger.LedgerError, "expandable validator genesis"):
                StandardNativeLedger(alternate, crypto)
        self.assertNotEqual(original.chain_id, expanded.chain_id)

    def test_retirement_is_new_profile_only_and_must_extend_the_parent(self):
        crypto = Mock(validate_public_key=Mock(return_value=True))
        original = StandardNativeLedger(self.genesis(7, ledger.EXPANDABLE_VALIDATOR_PROFILE), crypto)
        minimum = StandardNativeLedger(self.genesis(4, ledger.EXPANDED_TEST_PROFILE), crypto)
        for chain in (original, minimum):
            with self.assertRaisesRegex(ledger.LedgerError, "contraction is unavailable"):
                governance.prepare_request(chain, "retire_validator",
                                           {"outgoing": "validator-0", "parent": chain.tip})
        wider = StandardNativeLedger(self.genesis(5, ledger.EXPANDED_TEST_PROFILE), crypto)
        request = governance.prepare_request(wider, "retire_validator",
                                             {"outgoing": "validator-0", "parent": wider.tip})
        self.assertEqual(request["transaction"]["chain_id"], wider.chain_id)
        with self.assertRaisesRegex(ledger.LedgerError, "exact certified parent"):
            governance.prepare_request(wider, "retire_validator",
                                       {"outgoing": "validator-0", "parent": minimum.tip})

    def test_large_round_frames_keep_the_ordinary_transport_and_file_limits(self):
        payload = ["x" * 240_000] * 9
        budget = ledger.EXPANDED_TEST_ROUND_BYTES
        encoded = codec.canonical(payload, max_bytes=budget)
        self.assertGreater(len(encoded), codec.MAX_BYTES)
        with self.assertRaises(codec.CodecError):
            codec.loads(encoded)
        self.assertEqual(codec.loads(encoded, max_bytes=budget), payload)
        with TemporaryDirectory() as folder, socket.socket() as reservation:
            root = Path(folder)
            target = root / "proof.json"
            wallet.write_json(target, payload, max_bytes=budget)
            with self.assertRaises(wallet.WalletError):
                wallet.read_json(target)
            self.assertEqual(wallet.read_json(target, max_bytes=budget), payload)
            reservation.bind(("127.0.0.1", 0))
            fixture = lab_transport(root / "transport", {"peer": reservation.getsockname()[1]})
            server = fixture.server("peer", reservation, _Handler)
            server.wire = encoded
            server.sealed = {"/round-sync": encoded, "/certified/1": encoded}
            thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
            thread.start()
            client = fixture.client(OBSERVER)
            endpoint = fixture.endpoints["peer"]
            try:
                self.assertIsNone(client.fetch(endpoint, "/round-sync"))
                self.assertIsNone(client.fetch(endpoint, "/messages", round_budget=budget))
                self.assertEqual(client.fetch(endpoint, "/round-sync", round_budget=budget), payload)
                self.assertEqual(client.fetch(endpoint, "/certified/1", round_budget=budget), payload)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_live_and_cold_readers_preserve_both_retained_seal_profiles(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            ordinary = {"seal": {"height": 1}, "source": "local-quorum"}
            wallet.write_json(root / "00000001.json", ordinary)
            self.assertEqual(read_retained_seal(root, 1), (ordinary, False))
            self.assertEqual(seal_reader(root, sealed_store=True)(1), ordinary["seal"])

            budget = ledger.EXPANDED_TEST_ROUND_BYTES
            expanded = {"seal": {"votes": ["x" * 240_000] * 9}, "source": "local-quorum"}
            wallet.write_json(root / "00000002.json", expanded, max_bytes=budget)
            self.assertEqual(read_retained_seal(root, 2, max_bytes=budget), (expanded, False))
            self.assertEqual(seal_reader(root, sealed_store=True, max_bytes=budget)(2), expanded["seal"])
            with self.assertRaises(wallet.WalletError):
                read_retained_seal(root, 2)


if __name__ == "__main__":
    unittest.main()
