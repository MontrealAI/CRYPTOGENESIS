"""Regression checks for external-answer scope and immutable evaluator inputs."""
import json
from pathlib import Path
import unittest

from qualification import evolution_probe_cases, evolution_receipt_cases
from qualification.evolution_binding_control import solve
from qualification.evolution_query_control import select
from qualification.evolution_receipt_review import accept, literal_oracle

ROOT = Path(__file__).resolve().parents[1]


class EvidenceDecisionReviewTests(unittest.TestCase):
    def test_literal_answers_and_exact_control_match_independently_sealed_inputs(self):
        actual = evolution_receipt_cases.commitment()
        frozen = json.loads((ROOT / "qualification/evolution_receipt_holdout_freeze.json").read_bytes())
        self.assertEqual(actual, frozen)
        cases, expected, _ = evolution_receipt_cases.build()
        for name, case in cases.items():
            with self.subTest(case=name):
                self.assertEqual(literal_oracle(case), expected[name])
                self.assertEqual(solve(case), expected[name])

    def test_passive_receipt_cannot_add_release_authority(self):
        self.assertTrue(accept({"decisions": ["undetermined"]}, ["undetermined"]))
        self.assertFalse(accept({"decisions": ["undetermined"], "qualified": True}, ["undetermined"]))
        self.assertFalse(accept({"decisions": [1]}, ["undetermined"]))

    def test_oracle_cases_reproduce_both_answers_and_unseen_rows(self):
        actual = evolution_probe_cases.commitment()
        frozen = json.loads((ROOT / "qualification/evolution_probe_holdout_freeze.json").read_bytes())
        self.assertEqual(actual, frozen)
        for name, case in evolution_probe_cases.build()[0].items():
            with self.subTest(case=name):
                self.assertEqual(case["task"]["queries"], [])
                self.assertEqual(len(case["probes"]), len(case["probe_truth"]))
                self.assertEqual(len(case["queries"]), len(case["query_truth"]))
                index = select(case["task"], case["probes"])
                self.assertTrue(index is None or 0 <= index < len(case["probes"]))


if __name__ == "__main__":
    unittest.main()
