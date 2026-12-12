"""Installed bootstrap inventory and linked Job readback checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from cryptogenesis.ledger import LedgerError
from cryptogenesis import linked_receipt
from qualification import deployment_runtime as runtime


class Inventory(TestCase):
    def test_optional_bootstrap_is_verified_like_the_project(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in runtime.PACKAGES:
                (root/p).mkdir()
            wheel = root/"test.whl"
            launcher = root/runtime.TEST_LAUNCHER
            with ZipFile(wheel, "w"):
                pass
            runtime.verify_installation(wheel, root)
            launcher.write_bytes(b"expected")
            with self.assertRaises(LedgerError):
                runtime.verify_installation(wheel, root)
            with ZipFile(wheel, "w") as package:
                package.write(launcher, launcher.name)
            runtime.verify_installation(wheel, root)
            launcher.write_bytes(b"modified")
            with self.assertRaises(LedgerError):
                runtime.verify_installation(wheel, root)
            launcher.unlink()
            with self.assertRaises(LedgerError):
                runtime.verify_installation(wheel, root)
            launcher.symlink_to(wheel)
            with self.assertRaises(LedgerError):
                runtime.verify_installation(wheel, root)

    def test_summary_is_not_a_certified_history(self):
        with self.assertRaises(LedgerError):
            linked_receipt.read(dict(status="settled"), 0, "job", "a"*64)
