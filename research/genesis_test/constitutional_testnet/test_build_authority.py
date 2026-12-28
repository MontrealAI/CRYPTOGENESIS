"""Ensure that building the variant never edits the enrolled source."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import build_authority as builder


class Variant(TestCase):
    def setUp(self):
        parent = TemporaryDirectory()
        self.addCleanup(parent.cleanup)
        self.root = Path(parent.name)
        target = self.root / "cryptogenesis"
        target.mkdir()
        source = Path(__file__).resolve().parents[3] / "cryptogenesis"
        for name, pin in builder.INSTALLED_BASE.items():
            (target / name).write_bytes(builder.checked(source / name, pin))

    def test_build_and_refuse_second_application(self):
        self.assertEqual(builder.build(self.root, installed=True), builder.INSTALLED_TEST)
        for name, pin in builder.INSTALLED_TEST.items():
            self.assertEqual(sha256((self.root / "cryptogenesis" / name).read_bytes()).hexdigest(), pin)
        with self.assertRaises(ValueError):
            builder.build(self.root, installed=True)

    def test_historical_profile_refuses_successor(self):
        with self.assertRaises(ValueError):
            builder.build(self.root)
        self.assertFalse((self.root / "cryptogenesis/constitutional_test.py").exists())

    def test_drift_before_write(self):
        (self.root / "cryptogenesis" / "ledger.py").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            builder.build(self.root, installed=True)
        self.assertFalse((self.root / "cryptogenesis" / "constitutional_test.py").exists())

    def test_checkout_refused(self):
        (self.root / ".git").mkdir()
        with self.assertRaises(ValueError):
            builder.build(self.root, installed=True)
