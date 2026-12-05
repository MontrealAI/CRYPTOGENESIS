import copy
import json
from pathlib import Path
import unittest

from qualification.ascension_register import operational_sample, render_html, verdicts


ROOT = Path(__file__).resolve().parents[1]


class AscensionRegisterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.register = json.loads(
            (ROOT / "docs/evidence/omega-ascension/acceptance.json").read_text(encoding="utf-8")
        )

    def altered(self):
        return copy.deepcopy(self.register)

    def test_all_commissioning_classes_fail_closed_with_incomplete_evidence(self):
        result = verdicts(self.register)
        self.assertEqual(len(result), 9)
        self.assertTrue(all(row["status"] == "BLOCKED" for row in result.values()))
        self.assertIn("OPS-07", result["production_valueless"]["open_requirements"])

    def test_pass_requires_evidence_and_passing_dependencies(self):
        for case in ("missing evidence", "unsatisfied dependency"):
            with self.subTest(case=case):
                register = self.altered()
                gate = next(item for item in register["gates"] if item["id"] == "OPS-06")
                gate["status"] = "PASS"
                if case == "missing evidence":
                    gate["evidence"] = []
                with self.assertRaises(ValueError):
                    verdicts(register)

    def test_dependency_cycle_and_duplicate_identifier_are_rejected(self):
        register = self.altered()
        first, second = register["gates"][:2]
        first["dependencies"] = [second["id"]]
        second["dependencies"] = [first["id"]]
        with self.assertRaisesRegex(ValueError, "cyclic dependency"):
            verdicts(register)
        register = self.altered()
        register["gates"].append(register["gates"][0])
        with self.assertRaisesRegex(ValueError, "duplicate gate"):
            verdicts(register)

    def test_declared_decision_cannot_omit_the_mandatory_settlement(self):
        register = self.altered()
        register["decisions"]["production_valueless"].remove("OPS-06")
        with self.assertRaisesRegex(ValueError, "production_valueless"):
            verdicts(register)

    def test_recorded_sample_is_stale_and_html_is_escaped(self):
        report = {"schema": "sovereign.r13.operational-health.v1", "wall_unix_ns": 1_000_000_000,
                  "head": {"height": "<script>bad()</script>"}}
        sample = operational_sample(report, 122_000_000_000)
        self.assertEqual(sample["freshness"], "STALE")
        page = render_html(self.register, sample)
        self.assertIn("freshness", page.lower())
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)
