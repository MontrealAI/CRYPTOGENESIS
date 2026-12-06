from dataclasses import replace
from unittest import TestCase

from qualification.tokenogenesis.assurance import FAMILIES, calibration, compare, construct, report


class EconomicAssuranceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = report()

    def test_witness_reuse_trades_expected_savings_for_tail_prefunding(self):
        base = self.study["experiments"]["checkpoint-recovery"]
        shared = base["constructed"]["selection"]
        dedicated = base["fixed_scope"]["selection"]
        self.assertEqual((shared["expected_cost"], shared["maximum_liability"]), ("1471/20", 87))
        self.assertEqual((dedicated["expected_cost"], dedicated["maximum_liability"]), ("1619/20", 83))
        self.assertEqual(shared, base["unrestricted"])

    def test_unfunded_fallback_and_colluding_operators_keep_real_refusals(self):
        cases = self.study["experiments"]
        low_cash = cases["low-cash"]
        self.assertEqual(low_cash["constructed"]["selection"]["family"], FAMILIES[0])
        self.assertEqual(low_cash["portable_only"]["least_expected_cost_refusal"]["maximum_liability"], 87)
        exit = cases["correlated-exit"]["constructed"]
        self.assertIsNone(exit["selection"])
        self.assertEqual(exit["tested_reservations"], exit["failed_joint_service"])

    def test_individual_domains_and_controller_limits_apply_in_every_outcome(self):
        for case in self.study["experiments"].values():
            plan = case["constructed"]["selection"]
            if plan is None:
                continue
            offers = {row["name"]: row for row in case["assumptions"]["offers"]}
            for scenario in case["assumptions"]["paths"]:
                path = plan["paths"][scenario["name"]]
                actual = [offers[identity] for identity in path["operators"]]
                self.assertEqual(len(actual), scenario["jobs"])
                for field, excluded in (("domain", "domains_lost"), ("controller", "controllers_lost")):
                    values = {row[field] for row in actual}
                    self.assertEqual(len(values), len(actual))
                    self.assertFalse(values.intersection(scenario[excluded]))

    def test_later_mission_and_security_budget_conserve_refusals(self):
        next_mission = self.study["experiments"]["transferable-license-evidence"]
        self.assertEqual(next_mission["constructed"]["selection"]["expected_cost"], "1533/20")
        self.assertEqual(next_mission["constructed"]["selection"], next_mission["unrestricted"])
        self.assertEqual([row["may_enroll"] for row in self.study["funding_stress"]["schedule"]],
                         [True, True, False, False, False, True])
        self.assertEqual(self.study["funding_stress"]["closing_cash"], 19)

    def test_budget_boundary_and_invalid_mass(self):
        base = calibration()
        self.assertIsNone(compare(replace(base, funding=82))["constructed"]["selection"])
        self.assertEqual(compare(replace(base, funding=87))["constructed"]["selection"]["family"], FAMILIES[1])
        with self.assertRaisesRegex(ValueError, "probability mass"):
            construct(replace(base, paths=base.paths[:-1]))

    def test_large_arithmetic_preserves_exact_integer_costs(self):
        quadrillions, quintillions = self.study["large_value_readback"]
        self.assertEqual(quadrillions["maximum_liability"], "87000000000000000")
        self.assertEqual(quintillions["maximum_liability"], "87000000000000000000")
        self.assertEqual(quintillions["expected_cost"], "73550000000000000000")
