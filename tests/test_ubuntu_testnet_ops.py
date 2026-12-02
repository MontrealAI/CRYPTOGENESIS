"""Valueless operator setup must refuse unsafe changes before touching the host."""
import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == "posix", "Linux/POSIX operator tools")
class UbuntuOperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "deploy/install-ubuntu-testnet.py"
        spec = importlib.util.spec_from_file_location("testnet_installer", source)
        cls.installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.installer)

    def test_public_files_are_idempotent_and_preserve_conflicting_content(self):
        ops = self.installer
        with TemporaryDirectory() as root:
            root = Path(root)
            path = ops.same_or_new(root, "etc/testnet/genesis.json", b"reviewed")
            ops.install_public(path, b"reviewed")
            inode = path.stat().st_ino
            ops.install_public(ops.same_or_new(root, "etc/testnet/genesis.json", b"reviewed"), b"reviewed")
            self.assertEqual(path.stat().st_ino, inode)
            with self.assertRaisesRegex(ValueError, "existing installation differs"):
                ops.same_or_new(root, "etc/testnet/genesis.json", b"other")
            self.assertEqual(path.read_bytes(), b"reviewed")
            (root / "substitute").symlink_to(path.parent)
            with self.assertRaisesRegex(ValueError, "symbolic"):
                ops.same_or_new(root, "substitute/genesis.json", b"other")

    def test_archive_rejects_lower_or_conflicting_independent_head_before_issuing_a_snapshot(self):
        from cryptogenesis.ledger import LedgerError
        from qualification import testnet_history_ops as ops

        with TemporaryDirectory() as folder:
            root = Path(folder)
            pin = {"chain_id": "independent-chain", "height": 5, "tip": "independent-tip"}
            target = ops.snapshot(root, pin)
            target.mkdir()
            ops.write(target / "checkpoint.json", pin)
            for changed in ({"height": 4}, {"chain_id": "foreign"}, {"tip": "fork"}):
                other = {**pin, **changed}
                with self.subTest(changed=changed), self.assertRaises(LedgerError):
                    ops.backup({}, lambda n: self.fail("must refuse the wrong floor first"), other, root)
            self.assertEqual([p.name for p in root.glob("height-*")], [target.name])
            self.assertEqual(ops.load_pin(target / "checkpoint.json"), pin)
            with self.assertRaisesRegex(LedgerError, "valueless"):
                ops.native({"financial_authority": {}}, pin, None)
