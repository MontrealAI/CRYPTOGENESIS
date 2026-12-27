from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from recovered_wallet import recover


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name) / "browser-fixture.json"
        self.raw = json.dumps(dict(profile=dict(chain_id="chain"), expected_tip="tip",
                                   expected_id="tx")).encode()
        self.pin = sha256(self.raw).digest()

    def test_round_trip_and_no_fallback(self):
        recover(self.out, self.raw, self.pin, "chain", "tip", "tx")
        self.assertEqual(self.out.read_bytes(), self.raw)
        with self.assertRaises(FileExistsError):
            recover(self.out, self.raw, self.pin, "chain", "tip", "tx")

    def test_changed_archive(self):
        with self.assertRaises(ValueError):
            recover(self.out, self.raw + b" ", self.pin, "chain", "tip", "tx")
        self.assertFalse(self.out.exists())

    def test_native_binding(self):
        for args in (("other", "tip", "tx"), ("chain", "older", "tx"),
                     ("chain", "tip", "other")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                recover(self.out, self.raw, self.pin, *args)
            self.assertFalse(self.out.exists())
