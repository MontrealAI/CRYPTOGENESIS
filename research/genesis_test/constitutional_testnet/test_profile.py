"""Pure intent checks. No network, keys or chain state."""
import copy
import json
import unittest
from qualify import profile, validate_profile, unique


class ProfileTests(unittest.TestCase):
    def test_exact_monetary_intent(self):
        original = profile()
        self.assertEqual(sum(original["allocation_basis_points"].values()), 10_000)
        self.assertEqual(int(original["supply_whole_units"]) * 10**9, int(original["supply_atoms"]))
        self.assertEqual(original["native_asset"], {"symbol": "TEST", "decimals": 9})

    def test_reject_substitutions(self):
        for field, invalid in (("financial_activation", True), ("deployment_authorized", True),
                ("source_revision", "0" * 40), ("separate_from_community_test_00001", False),
                ("post_opening_issuance_atoms", "1"), ("supply_atoms", "10000"),
                ("native_asset", {"symbol": "SOV", "decimals": 9}), ("finality_quorum", 2),
                ("validator_seats", True), ("supply_whole_units", 10**9)):
            with self.subTest(field=field):
                candidate = copy.deepcopy(profile())
                candidate[field] = invalid
                with self.assertRaises(ValueError):
                    validate_profile(candidate)

    def test_reject_allocation_change(self):
        candidate = profile()
        candidate["allocation_basis_points"]["founder"] += 1
        candidate["allocation_basis_points"]["treasury"] -= 1
        with self.assertRaises(ValueError):
            validate_profile(candidate)

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"symbol":"TEST","symbol":"SOV"}', object_pairs_hook=unique)

    def test_extra_field_rejected(self):
        candidate = profile()
        candidate["new_authority"] = True
        with self.assertRaises(ValueError):
            validate_profile(candidate)


if __name__ == "__main__":
    unittest.main()
