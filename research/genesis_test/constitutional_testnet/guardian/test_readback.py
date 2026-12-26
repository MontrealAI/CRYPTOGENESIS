"""Unit checks for the public evidence envelope, independent of native replay."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import readback


class OfflineChecks(unittest.TestCase):
    def setUp(self):
        self.doc = dict(scope=readback.DOMAIN, anchor={"height":1}, policy={}, checkpoints=[
            {"approvals": dict.fromkeys(names),
             "statement": {"height":1,"issued_at":10+i, "valid_until":30+i}}
            for i, names in enumerate(readback.PAIRS)
        ])
        self.cps = self.doc["checkpoints"]
        readback.check_sequence(self.doc)

    def test_externally_pinned_input(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            path = directory/"proof.json"
            path.write_bytes(b"original")
            pin = sha256(b"original").hexdigest()
            self.assertEqual(readback.pinned(directory, path.name, pin), b"original")
            path.write_bytes(b"replacement")
            with self.assertRaises(ValueError):
                readback.pinned(directory, path.name, pin)
            path.rename(directory/"file")
            path.symlink_to("file")
            with self.assertRaises(OSError):
                readback.pinned(directory, path.name, sha256(b"replacement").hexdigest())

    def test_single_witness(self):
        del self.cps[1]["approvals"]["w3"]
        with self.assertRaises(ValueError):
            readback.check_sequence(self.doc)

    def test_wrong_head(self):
        self.cps[2]["statement"]["height"] = 2
        with self.assertRaises(ValueError):
            readback.check_sequence(self.doc)

    def test_repeated_pair(self):
        self.cps[1]["approvals"] = self.cps[0]["approvals"]
        with self.assertRaises(ValueError):
            readback.check_sequence(self.doc)

    def test_incomplete(self):
        self.cps.pop()
        with self.assertRaises(ValueError):
            readback.check_sequence(self.doc)

    def test_stale_or_nonoverlapping(self):
        for issued, expiry in [(10,31), (11,30), (30,50)]:
            self.cps[1]["statement"].update(issued_at=issued, valid_until=expiry)
            with self.subTest(issued=issued, expiry=expiry), self.assertRaises(ValueError):
                readback.check_sequence(self.doc)

    def test_unsupported_scope(self):
        self.doc["scope"]="live"
        with self.assertRaises(ValueError):
            readback.check_sequence(self.doc)


if __name__ == "__main__":
    unittest.main()
