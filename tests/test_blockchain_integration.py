import json
import os
import tempfile
import unittest
from pathlib import Path

from cryptogenesis.blockchain_integration import (
    MAX_EXPORT_BYTES,
    observe,
    read_export,
    receipt,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "blockchain-integration"


def sample(network):
    return (EXAMPLES / f"{network}.json").read_bytes()


class PublicIdentityTests(unittest.TestCase):
    def test_three_real_exports_match_and_reformatted_restores_keep_the_same_identity(
        self,
    ):
        for chain in ("bitcoin-mainnet", "ethereum-mainnet", "solana-mainnet"):
            with self.subTest(chain=chain):
                before = sample(chain)
                reformatted = json.dumps(json.loads(before), sort_keys=True).encode()
                result = receipt(chain, before, reformatted)
                first, second = result["observations"]
                self.assertEqual(result["matched_exports"], 2)
                self.assertEqual(first["genesis"], second["genesis"])
                self.assertNotEqual(first["export_sha256"], second["export_sha256"])

    def test_bitcoin_header_recomputes_hash_and_rejects_other_header(self):
        exported = json.loads(sample("bitcoin-mainnet"))
        exported["header"] = exported["header"][:-2] + "00"
        with self.assertRaisesRegex(ValueError, "genesis differs"):
            observe("bitcoin-mainnet", json.dumps(exported).encode())

    def test_bitcoin_height_zero_is_an_integer(self):
        for value in (False, 1):
            doc = json.loads(sample("bitcoin-mainnet"))
            doc["height"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                observe("bitcoin-mainnet", json.dumps(doc).encode())

    def test_ethereum_checks_chain_id_genesis_metadata_and_trusted_hash(self):
        for field, value in [
            ("chain_id", "0xaa36a7"),
            ("number", "0x2"),
            ("hash", "0x" + "00" * 32),
            ("parentHash", "0x" + "11" * 32),
        ]:
            with self.subTest(field=field):
                exported = json.loads(sample("ethereum-mainnet"))
                target = exported if field == "chain_id" else exported["block"]
                target[field] = value
                with self.assertRaises(ValueError):
                    observe("ethereum-mainnet", json.dumps(exported).encode())

    def test_solana_full_hash_required_including_its_suffix(self):
        expected = json.loads(sample("solana-mainnet"))["genesis_hash"]
        for value in (
            expected[:32],
            "solana:" + expected[:32],
            expected[:-1] + "e",
            "0" * 32,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                observe(
                    "solana-mainnet",
                    json.dumps(
                        {"network": "solana-mainnet", "genesis_hash": value}
                    ).encode(),
                )

    def test_second_export_must_match_requested_network(self):
        with self.assertRaisesRegex(ValueError, "selected network"):
            receipt(
                "ethereum-mainnet", sample("ethereum-mainnet"), sample("solana-mainnet")
            )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "filesystem has no named pipes")
    def test_named_pipe_is_rejected_without_waiting_for_a_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pipe"
            os.mkfifo(path)
            with self.assertRaisesRegex(ValueError, "regular file"):
                read_export(path)

    def test_ambiguous_and_excessive_input(self):
        for raw in (
            b'{"network":"solana-mainnet","network":"solana-mainnet"}',
            b" " * (MAX_EXPORT_BYTES + 1),
            b"[]",
            b"{",
        ):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                observe("solana-mainnet", raw)
