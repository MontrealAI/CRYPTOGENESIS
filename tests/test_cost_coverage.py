"""Check disjoint, nested, and crossed accounting against finite enumeration."""

from itertools import product
from pathlib import Path
from random import Random
import unittest

from cryptogenesis.cost_coverage import Arm, exact_arm, read_case, solve, summary, verify, verdict
from cryptogenesis.research_storage import sha256
from qualification.cost_method import compiled_arm


PILOT = Path(__file__).resolve().parents[1] / "qualification/emergence_cost_pilot.json"


class CostCoverageTests(unittest.TestCase):
    def test_nested_meter_cannot_hide_exclusive_unmetered_handoff(self):
        case = read_case(PILOT, sha256(PILOT.read_bytes()))
        output, statistics = solve(case, compiled_arm)
        self.assertEqual(output, {"arms": {"candidate": summary(7, None), "reference": summary(5, 6)},
                                  "verdict": "reference-cheaper"})
        self.assertTrue(verify(case, output)["verified"])
        self.assertFalse(any(row.get("fallback") for row in statistics.values()))

    def test_crossed_scopes_use_exact_solver_and_reject_incompatible_meters(self):
        scopes = (((0, 1), (5, 5)), ((0, 2), (5, 5)), ((1, 2), (5, 5)))
        case = Arm(("a", "b", "c"), ((0, 8), (0, 8), (0, 8)), scopes)
        output, measurements = compiled_arm(case)
        self.assertEqual(output, summary(None, None))
        self.assertEqual(measurements["fallback"], "crossing-meters")

    def test_known_exact_ties_and_strict_interval_comparison(self):
        split = {"candidate": summary(5, 8), "reference": summary(8, 9)}
        self.assertEqual(verdict(split), "insufficient")
        equal = {"candidate": summary(6, 6), "reference": summary(6, 6)}
        self.assertEqual(verdict(equal), "tied")
        under = {"candidate": summary(3, 5), "reference": summary(6, None)}
        self.assertEqual(verdict(under), "candidate-cheaper")

    def test_both_methods_match_literal_enumeration_in_seeded_models(self):
        random = Random(220)
        for number in range(200):
            tasks = tuple(random.randint(0, 4) for _ in range(4))
            bounds = tuple((random.randint(0, maximum), maximum) for maximum in tasks)
            meters = []
            for _ in range(random.randint(0, 5)):
                scope = tuple(sorted(random.sample(range(4), random.randint(1, 4))))
                upper = random.randint(0, 16)
                meters.append((scope, (random.randint(0, upper), upper)))
            arm = Arm(("a", "b", "c", "d"), bounds, tuple(meters))
            possible = [sum(turn) for turn in product(*(range(low, high + 1) for low, high in bounds))
                        if all(low <= sum(turn[n] for n in scope) <= high for scope, (low, high) in meters)]
            expected = summary(min(possible), max(possible)) if possible else summary(None, None)
            with self.subTest(case=number):
                self.assertEqual(exact_arm(arm)[0], expected)
                self.assertEqual(compiled_arm(arm)[0], expected)


if __name__ == "__main__":
    unittest.main()
