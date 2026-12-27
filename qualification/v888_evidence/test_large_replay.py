"""Offline packaging tests. No access to a live ledger."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from large_replay import build


class Isolation(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root / "output"
        self.package = self.root / "cryptogenesis"
        self.package.mkdir()
        for name in ("archive", "__init__", "ledger", "history_renewal"):
            (self.package / (name + ".py")).write_bytes(b"fixture")

    def test_refuse_unknown_source(self):
        with self.assertRaisesRegex(ValueError, "unexpected archive source"):
            build(self.root, self.target)
        self.assertFalse(self.target.exists())

    def test_refuse_incomplete_source(self):
        (self.package / "ledger.py").unlink()
        with self.assertRaisesRegex(ValueError, "missing native modules"):
            build(self.root, self.target)
        self.assertFalse(self.target.exists())

    def test_no_redirected_input(self):
        try:
            (self.package / "other.py").symlink_to("ledger.py")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "invalid source module"):
            build(self.root, self.target)
        self.assertFalse(self.target.exists())
