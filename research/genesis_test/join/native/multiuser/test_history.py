"""Regression checks on the witnessed-by-software, team-only block 8 prefix."""
import json
from pathlib import Path
import sys
import unittest
import tempfile
from copy import deepcopy

import port
from inspect_chain import verify, raw_cid
from next_action import review_replacement

here = Path(__file__).resolve().parent
prefix = json.loads((here / "verified.json").read_bytes())
anchor = json.loads((here / "bootstrap.json").read_bytes())
root = prefix["root"]


class CertifiedHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = Path(sys.argv[1])
        cls.manifest = json.loads((cls.directory / root).read_bytes())
        p = cls.manifest
        data = json.loads((cls.directory / p["profile"]).read_bytes())
        for field in ["seals", "receipts", "checkpoints"]:
            data[field] = [json.loads((cls.directory / c).read_bytes()) for c in p[field]]
        cls.current, _, cls.rows = port.replay(data, False, recover=True)
        cls.data = data

    def test_root_and_native_agreement(self):
        result = verify(self.directory, root, anchor, prefix["transfers"][2]["id"])
        self.assertEqual(result, prefix)

    def test_grants_and_one_debit_each(self):
        registrations = set()
        transfers = []
        for i, seal in enumerate(self.data["seals"]):
            row = self.rows[i]
            self.assertGreaterEqual(len(row["certificate"]), 3)
            self.assertEqual(len(row["ids"]), 1)
            body = seal["native_block"]["body"]["transactions"][0]["body"]
            actor, fields = body["actor"], body["payload"]
            if body["kind"] == "sponsor_account":
                dest = fields["account"]
                self.assertNotIn(dest, registrations)
                self.assertEqual(row["accounts"][dest], [100, 0])
                self.assertEqual(row["fees"], 14)
                registrations.add(dest)
            elif i:
                dest = fields["to"]
                self.assertIn(actor, registrations)
                self.assertIn(dest, registrations)
                before = self.rows[i-1]["accounts"]
                balance, nonce = before[actor]
                self.assertEqual(body["nonce"], nonce)
                self.assertEqual(row["fees"], 9)
                self.assertEqual(row["accounts"][actor], [balance-fields["amount"]-9, nonce+1])
                self.assertEqual(row["accounts"][dest], [before[dest][0]+fields["amount"], before[dest][1]])
                transfers.append((actor, dest, fields["amount"]))
        self.assertEqual(len(registrations), 3)
        self.assertEqual({x[0] for x in transfers}, registrations)
        self.assertEqual([x[2] for x in transfers], [5, 7, 3, 4])
        self.assertEqual(transfers[0][:2], transfers[1][:2][::-1])
        self.assertEqual(transfers[-1][0], transfers[1][0])

    def test_rollback_and_false_authority(self):
        for field in ("head", "pin", "chain", "tip"):
            with self.assertRaises(ValueError):
                verify(self.directory, root, dict(anchor, **{field: "changed"}))
        with self.assertRaises(ValueError):
            verify(self.directory, root, anchor, "0"*64)

    def test_rehashed_bad_receipt_and_under_quorum(self):
        # Even a provider that returns self-consistent CIDs cannot invent settlement.
        for field in ("receipts", "seals"):
            with tempfile.TemporaryDirectory() as temp:
                dest = Path(temp)
                for c in self.directory.iterdir():
                    (dest / c.name).symlink_to(c.resolve())
                manifest = deepcopy(self.manifest)
                record = json.loads((self.directory / manifest[field][-1]).read_bytes())
                cert = record[0]["certificate"] if field == "receipts" else record["native_block"]["certificate"]
                cert.pop(next(iter(cert)))
                raw = port.canonical(record)
                (dest / raw_cid(raw)).write_bytes(raw)
                manifest[field][-1] = raw_cid(raw)
                encoded = port.canonical(manifest)
                (dest / raw_cid(encoded)).write_bytes(encoded)
                with self.assertRaises(ValueError):
                    verify(dest, raw_cid(encoded), anchor)

    def test_replacement_rejects_reused_identity(self):
        validators = self.current.state["validators"]
        outgoing, active = list(validators)[:2]
        with self.assertRaises(ValueError):
            review_replacement(self.current, outgoing, active, validators[active])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
