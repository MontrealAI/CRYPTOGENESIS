"""The coverage bookkeeping must not silently lose a clause or claim acceptance."""
import copy
import json
from pathlib import Path
import unittest
from constitution_register import checked_equal, PINS, PDF, REFERENCE, STOCK

RETAINED = json.loads((Path(__file__).parent / "constitution-parity-register.json").read_text(encoding="utf-8"))


class CoverageRegister(unittest.TestCase):
    def test_all_numbered_clauses_and_schedules(self):
        rows = RETAINED["clauses"]
        self.assertEqual(len(rows), 158)
        self.assertEqual(len({r["id"] for r in rows}), 158)
        self.assertEqual(sum(r["id"].startswith("D") for r in rows), 48)
        self.assertEqual([s["id"] for s in RETAINED["schedules"]], [f"A{i}" for i in range(1, 11)])
        self.assertEqual({r["group"] for r in rows}, set(RETAINED["article_acceptance_groups"]))
        self.assertEqual(RETAINED["reference_revision"], REFERENCE)
        self.assertEqual(RETAINED["native_source_revision"], STOCK)
        self.assertEqual(RETAINED["reference_sha256"], PINS)

    def test_no_adoption_or_live_acceptance_claim(self):
        self.assertEqual(RETAINED["candidate_status"], "UNSIGNED_NO_OPERATIVE_EFFECT")
        self.assertFalse(RETAINED["financial_activation"])
        self.assertFalse(RETAINED["public_opening"])
        self.assertEqual(RETAINED["accepted_full_clauses"], 0)
        self.assertTrue(all(r["acceptance"] in ("OPEN", "PARTIAL_ISOLATED") for r in RETAINED["clauses"]))
        self.assertTrue(all(r["acceptance"] == "SUPPORTING_REFERENCE_NOT_AUTHORITY" for r in RETAINED["schedules"]))

    def test_missing_clause_changed_digest_or_false_pass_rejected(self):
        for field, update in (("omission", lambda r: r["clauses"].pop()),
                              ("digest", lambda r: r["reference_sha256"].update({PDF: "0" * 64})),
                              ("false-pass", lambda r: r["clauses"][0].update(acceptance="PASS")),
                              ("activation", lambda r: r.update(financial_activation=True))):
            with self.subTest(field=field):
                bad = copy.deepcopy(RETAINED)
                update(bad)
                with self.assertRaises(ValueError):
                    checked_equal(bad, RETAINED)
        checked_equal(copy.deepcopy(RETAINED), RETAINED)


if __name__ == "__main__":
    unittest.main()
