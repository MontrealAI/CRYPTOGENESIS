import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import inventory as inv

def sha(b):
    return hashlib.sha256(b).hexdigest()

class Check(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = dict(network=inv.NETWORK, genesis="a"*64, build="b"*64)

    def run_case(self, gates, **changes):
        records = {}
        for gate in gates:
            row = dict(self.base, gate=gate, environment="live-test", result="pass",
                       artifact="c"*64, review="d"*64)
            row.update(changes)
            body = json.dumps(row).encode()
            (self.root / (gate + ".json")).write_bytes(body)
            records[gate] = sha(body)
        raw = json.dumps(dict(self.base, records=records)).encode()
        (self.root / "inventory.json").write_bytes(raw)
        self.pin = sha(raw)
        return inv.inspect(self.root, self.pin)

    def test_empty(self):
        self.assertEqual(len(self.run_case([])["missing"]), 29)

    def test_complete_still_unauthorized(self):
        result = self.run_case(inv.REQUIRED)
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["authorization"], "NONE")

    def test_substitutions(self):
        for key, value in dict(network="Community TEST 00001", genesis="e"*64,
                               build="e"*64, result="fail", environment="lab",
                               review="c"*64, artifact="").items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_case(["node.archive"], **{key:value})

    def test_changed(self):
        self.run_case(["wallet.french"])
        with self.assertRaises(ValueError):
            inv.inspect(self.root, "e"*64)
        (self.root / "wallet.french.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            inv.inspect(self.root, self.pin)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            inv.unique([("gate",1),("gate",2)])
