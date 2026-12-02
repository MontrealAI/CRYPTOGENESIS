"""Certify OCI deployment intent with real independent algorithm signatures."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cryptogenesis import oci_approval as oci
from cryptogenesis.archive import write_archive
from cryptogenesis.crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import Ledger, block_message, envelope, make_genesis, make_policy, tx_message
from cryptogenesis.wallet import new_keys, read_json, save_wallet, write_json


class OCIApprovalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = new_keys(cls.crypto)
        cls.validators = {name: new_keys(cls.crypto) for name in ("v1", "v2", "v3", "v4")}
        cls.genesis = make_genesis(
            {"deploy": {"balance": 0, "policy": make_policy(cls.keys.values())}},
            {name: make_policy(keys.values()) for name, keys in cls.validators.items()},
            survivor_only_retirement=True,
        )

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.layout = self.root / "oci"
        self.manifest = oci._fixture(self.layout)
        self.platform = "linux/amd64"
        self.ledger = Ledger(self.genesis, self.crypto)
        self.image = oci.image_layout(self.layout, self.manifest, self.platform)
        self.wallets = {algorithm: self.root / f"{algorithm}.wallet.json" for algorithm in DEFAULT_ALGORITHMS}
        for algorithm, wallet in self.wallets.items():
            save_wallet(wallet, {algorithm: self.keys[algorithm]})

    def _expected(self):
        return oci.approval_body(self.ledger, self.image, "cryptogenesis/validator", "valueless-testnet", "deploy")

    def test_consumer_runs_real_cli_and_replays_current_ledger_anchor(self):
        archive = self.root / "ledger.jsonl"
        write_archive(archive, self.genesis, [])
        initial = self._expected()
        fragments = [oci.sign(self.ledger, initial, initial, name, self.wallets[name])
                     for name in DEFAULT_ALGORITHMS[:2]]
        approval = self.root / "approval.json"
        write_json(approval, oci.combine(self.ledger, initial, fragments))

        def consumer():
            return subprocess.run([
                sys.executable, "-m", "cryptogenesis.oci_approval", "verify", "--layout", str(self.layout),
                "--manifest", self.manifest, "--platform", self.platform, "--project", "cryptogenesis/validator",
                "--environment", "valueless-testnet", "--approver", "deploy", "--archive", str(archive),
                "--expected-chain-id", self.ledger.chain_id, "--expected-tip", self.ledger.tip,
                "--approval", str(approval),
            ], text=True, capture_output=True, timeout=30)

        check = consumer()
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(json.loads(check.stdout)["approval"]["artifact"]["manifest_digest"], self.manifest)

        survivors = DEFAULT_ALGORITHMS[1:]
        retirement = self.ledger.transaction("retire_family", "governance", {"family": "elliptic-curve"})

        def quorum(message):
            return {name: {kind: self.crypto.sign(keys[kind], message) for kind in survivors}
                    for name, keys in list(self.validators.items())[:3]}

        proposal = self.ledger.prepare_block([envelope(retirement, approvals=quorum(tx_message(retirement)))])
        certified = {"body": proposal, "certificate": quorum(block_message(proposal))}
        self.ledger.commit(certified)
        archive = self.root / "retired.jsonl"
        write_archive(archive, self.genesis, [certified])
        stale = consumer()
        self.assertEqual(stale.returncode, 2, stale.stdout)
        self.assertIn("trust anchor", stale.stderr)

        current = self._expected()
        with self.assertRaisesRegex(oci.ApprovalError, "not active"):
            oci.sign(self.ledger, current, current, "ed25519", self.wallets["ed25519"])
        approval = self.root / "renewed-approval.json"
        fragments = [oci.sign(self.ledger, current, current, name, self.wallets[name]) for name in survivors]
        write_json(approval, oci.combine(self.ledger, current, fragments))
        renewed = consumer()
        self.assertEqual(renewed.returncode, 0, renewed.stderr)
        self.assertEqual(json.loads(renewed.stdout)["approval"]["epoch"], 1)

    def test_layout_rejects_duplicate_metadata_symlinks_and_mismatched_descriptors(self):
        index = self.layout / "index.json"
        content = read_json(index)
        description = content["manifests"][0]
        description["size"] -= 1
        write_json(index, content, replace=True)
        with self.assertRaisesRegex(oci.ApprovalError, "bounded regular file"):
            oci.image_layout(self.layout, self.manifest, self.platform)
        description["size"] += 1
        write_json(index, content, replace=True)
        leaf = self.layout / "blobs" / "sha256" / self.image["layers"][0].split(":")[1]
        real = leaf.with_name("ordinary-file")
        leaf.rename(real)
        leaf.symlink_to(real)
        with self.assertRaises(OSError):
            oci.image_layout(self.layout, self.manifest, self.platform)
        index.write_bytes(b'{"schemaVersion":2,"schemaVersion":2}')
        with self.assertRaisesRegex(oci.ApprovalError, "invalid OCI JSON"):
            oci.image_layout(self.layout, self.manifest, self.platform)

    def test_gzip_layout_checks_both_compressed_digest_and_rootfs_diff_id(self):
        directory = self.root / "compressed"
        identifier = oci._fixture(directory, compressed=True)
        compressed = oci.image_layout(directory, identifier, self.platform)
        self.assertLess(compressed["verified_bytes"], self.image["verified_bytes"])
        layer = compressed["layers"][0]
        with oci._directory(directory / "blobs" / "sha256") as storage:
            size = (directory / "blobs" / "sha256" / layer.split(":")[1]).stat().st_size
            with self.assertRaisesRegex(oci.ApprovalError, "rootfs diff ID"):
                oci._gzip_layer(storage, (layer, size), f"sha256:{'0' * 64}", oci.MAX_LAYER)
            with self.assertRaisesRegex(oci.ApprovalError, "expanded OCI layer"):
                oci._gzip_layer(storage, (layer, size), self.image["layers"][0], 10)


if __name__ == "__main__":
    unittest.main()
