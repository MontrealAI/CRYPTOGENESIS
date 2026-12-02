"""Scoped source equality remains the operational choice for known ownership reports."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from qualification.ownership_corroboration import compare


ROOT = Path(__file__).resolve().parents[1] / "evidence"


class OwnershipCorroboration(unittest.TestCase):
    def setUp(self):
        self.checkpoint = json.loads((ROOT / "emergence-native-checkpoint.json").read_bytes())
        self.replay = json.loads((ROOT / "emergence-reserve-public-verifier.json").read_bytes())

    def test_reordering_and_novel_balance_disagreements(self):
        self.replay["replay_cases"].reverse()
        self.assertTrue(compare(self.checkpoint, self.replay)["matches"])
        row = self.replay["replay_cases"][0]
        row["balances"]["alice"] += 1
        report = compare(self.checkpoint, self.replay)
        self.assertFalse(report["matches"])
        self.assertEqual(report["mismatches"][str(row["validators"])], ["balances"])
        row["balances"]["alice"] -= 1
        row["balances"]["new"] = 0
        self.assertFalse(compare(self.checkpoint, self.replay)["matches"])

    def test_incomplete_and_duplicate_rosters(self):
        missing = deepcopy(self.replay)
        missing["replay_cases"].pop()
        with self.assertRaisesRegex(ValueError, "per four- and seven"):
            compare(self.checkpoint, missing)
        self.replay["replay_cases"].append(self.replay["replay_cases"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            compare(self.checkpoint, self.replay)
