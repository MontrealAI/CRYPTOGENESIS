from copy import deepcopy
from unittest import TestCase

from qualification.security_budget import SCHEMA, evaluate


def operator(name, fees, routine, recovery, reserve_limit):
    return dict(operator=name, fee_credit_atoms=str(fees), routine_cost_atoms=str(routine),
                recovery_cost_atoms=str(recovery), reserve_limit_atoms=str(reserve_limit))


class SecurityBudgetTests(TestCase):
    def setUp(self):
        self.scenario = {
            "schema": SCHEMA, "scenario": "fixture-adverse",
            "evidence_refs": ["disposable scenario assumptions"],
            "opening_reserve_atoms": "100",
            "intervals": [
                {"interval": "concentrated-fees", "operators": [
                    operator("five", 190, 3, 0, 0), operator("six", 0, 60, 20, 60),
                    operator("seven", 0, 50, 0, 50),
                ]},
                {"interval": "recovery", "operators": [
                    operator("six", 3, 12, 100, 20),
                ]},
            ],
        }

    def test_concentration_and_reserve_depletion(self):
        result = evaluate(self.scenario)
        first, later = result["intervals"]
        self.assertFalse(first["fees_cover_all_operators"])
        self.assertEqual(first["minimum_uncovered_cost_atoms"], "30")
        self.assertEqual(first["operators"][1]["reserve_support_at_maximum_draw_atoms"],
                         {"minimum": "50", "maximum": "60"})
        self.assertEqual(first["operators"][2]["reserve_support_at_maximum_draw_atoms"],
                         {"minimum": "40", "maximum": "50"})
        self.assertEqual(later["maximum_reserve_draw_atoms"], "0")
        self.assertEqual(result["total_minimum_uncovered_cost_atoms"], "139")
        self.assertEqual(result["ending_reserve_at_maximum_draw_atoms"], "0")

    def test_declared_limits_and_exact_integer_strings(self):
        scenario = deepcopy(self.scenario)
        scenario["intervals"][0]["operators"][1]["reserve_limit_atoms"] = "1"
        result = evaluate(scenario)
        self.assertEqual(result["intervals"][0]["maximum_reserve_draw_atoms"], "51")
        self.assertEqual(result["intervals"][1]["maximum_reserve_draw_atoms"], "20")
        self.assertEqual(result["ending_reserve_at_maximum_draw_atoms"], "29")
        scenario["intervals"][0]["operators"][1]["fee_credit_atoms"] = "1.5"
        with self.assertRaisesRegex(ValueError, "nonnegative decimal"):
            evaluate(scenario)

    def test_duplicate_operator_input_and_overallocated_supply_are_refused(self):
        scenario = deepcopy(self.scenario)
        rows = scenario["intervals"][0]["operators"]
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError, "more than once"):
            evaluate(scenario)
        scenario["opening_reserve_atoms"] = str(10**18 + 1)
        with self.assertRaisesRegex(ValueError, "opening supply"):
            evaluate(scenario)
