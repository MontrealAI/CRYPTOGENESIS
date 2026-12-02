"""Replay original release artifacts rather than regenerate histories in a test."""

from pathlib import Path
import unittest

from cryptogenesis.historical_compat import SOURCES, verify_pack

FIXTURES = Path(__file__).parent / "fixtures" / "historical"


class HistoricalCompatibilityTest(unittest.TestCase):
    def test_original_genesis_and_regenesis_public_histories(self):
        result = verify_pack(FIXTURES)
        self.assertEqual(result["origin"], SOURCES)
        self.assertEqual(result["archive_count"], 5)
        self.assertEqual(result["certified_blocks"], 39)
        genesis = [item for item in result["fixtures"] if item["source"] == "genesis"]
        regenesis = [item for item in result["fixtures"] if item["source"] == "regenesis"]
        self.assertEqual({item["retirements"][0] for item in genesis}, {"elliptic-curve", "hash-based", "lattice"})
        self.assertEqual({tuple(item["retirements"]) for item in regenesis},
                         {("elliptic-curve", "hash-based"), ("elliptic-curve", "lattice")})
        for item in regenesis:
            self.assertEqual(item["reserve_retirement_approval_heights"], [11])
            self.assertEqual(item["reserve_certificate_heights"], [10, 11, 12])

    def test_unknown_selection_is_refused_without_replay(self):
        with self.assertRaisesRegex(ValueError, "unknown historical archive selection"):
            verify_pack(FIXTURES, ["newly-generated"])


if __name__ == "__main__":
    unittest.main()
