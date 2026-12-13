from copy import deepcopy
from itertools import product
from unittest import TestCase

from cryptogenesis import codec, financial_gate
from scripts import review_sov_validator_economics as economics
from tests import test_sov_constitution


class FoundingSecurityStress(TestCase):
    @classmethod
    def setUpClass(cls):
        test_sov_constitution.ConstitutionalFoundingTests.setUpClass()

    def setUp(self):
        fixture = test_sov_constitution.ConstitutionalFoundingTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.policy["schema"] = financial_gate.DYNASTY_POLICY
        self.ledger = fixture.build(fixture.genesis)
        self.policy = fixture.policy
        self.budget = fixture.budget(self.ledger)
        self.scenarios = {"schema": economics.SCENARIOS, "admin_groups": None, "payee_groups": None, "cases": {}}

    def verify(self, *, raw=None, budget_pin=None, chain=None):
        if raw is None:
            raw = codec.canonical(self.budget)
        return economics.verify(self.ledger.genesis, self.policy, raw, self.scenarios,
                                 expected_chain=self.ledger.chain_id if chain is None else chain,
                                 expected_budget=financial_gate.document_commitment(raw) if budget_pin is None else budget_pin)

    def test_exact_budget_and_quorum_with_no_assumed_admin_or_cash_evidence(self):
        report = self.verify()
        self.assertEqual((4, 3), (report["validator_seats"], report["quorum"]))
        self.assertIsNone(report["administration"])
        self.assertIsNone(report["payee_concentration"])
        self.assertIs(report["external_liquidity_verified"], False)
        self.assertIs(report["financial_authority"], False)
        cases = report["cases"]
        self.assertTrue(cases["reviewed-base"]["transition"][0]["native_coverage"])
        self.assertTrue(cases["reviewed-base"]["steady_state"]["native_coverage"])
        self.assertTrue(cases["zero-fee-demand"]["transition"][0]["native_coverage"])
        self.assertFalse(cases["zero-fee-demand"]["steady_state"]["native_coverage"])
        zero_power = cases["zero-native-purchasing-power"]["steady_state"]["operators"]["validator-0"]
        self.assertFalse(zero_power["native_coverage"])
        self.assertIsNone(zero_power["uncovered_atoms"])

    def test_outages_delays_higher_cost_and_lower_purchasing_power(self):
        self.scenarios["cases"] = {
            "two-seats-lost": economics.BASE | {"unavailable": ["validator-0", "validator-1"]},
            "fees-delayed": economics.BASE | {"delayed": ["steady"]},
            "increase": economics.BASE | {"cost_bps": 12_000},
            "depreciation": economics.BASE | {"purchasing_power_bps": 5_000},
        }
        cases = self.verify()["cases"]
        outage = cases["two-seats-lost"]
        self.assertFalse(outage["quorum_possible"])
        self.assertEqual("0", outage["transition"][0]["operators"]["validator-0"]["reserve_cap_atoms"])
        for scenario, deficit in (("fees-delayed", "8"), ("increase", "2"), ("depreciation", "8")):
            with self.subTest(scenario=scenario):
                self.assertEqual(deficit, cases[scenario]["steady_state"]["operators"]["validator-0"]["uncovered_atoms"])

    def test_shared_administration_and_beneficial_payees_identified_independently(self):
        group, other = (codec.digest("group", item) for item in ("one", "two"))
        self.scenarios["admin_groups"] = {seat: group for seat in self.ledger.genesis["validators"]}
        self.scenarios["admin_groups"]["validator-0"] = other
        self.scenarios["payee_groups"] = dict.fromkeys(self.ledger.genesis["validators"], other)
        report = self.verify()
        self.assertTrue(report["administration"]["one_group_can_reach_quorum"])
        self.assertTrue(report["administration"]["loss_of_largest_group_blocks_quorum"])
        self.assertEqual({"distinct_beneficiaries": 1, "largest_group_seats": 4}, report["payee_concentration"])

    def test_wrong_budget_chain_and_uncovered_reviewed_base_refused(self):
        raw = codec.canonical(self.budget)
        with self.assertRaisesRegex(ValueError, "exact independently reviewed bytes"):
            self.verify(raw=raw + b"\n", budget_pin=financial_gate.document_commitment(raw))
        with self.assertRaisesRegex(ValueError, "chain differs"):
            self.verify(chain=codec.digest("chain", "other"))
        bad = deepcopy(self.budget)
        bad["steady_state"]["gross_fee_floor_atoms"] = "0"
        with self.assertRaisesRegex(ValueError, "uncovered validator operating cost"):
            self.verify(raw=codec.canonical(bad))

    def test_malformed_scenarios_and_overridden_controls_refused(self):
        for scenario in ({"zero-fee-demand": economics.BASE},
                         {"unreviewed-seat": economics.BASE | {"unavailable": ["unknown"]}}):
            with self.subTest(scenario=scenario):
                self.scenarios["cases"] = scenario
                with self.assertRaises(ValueError):
                    self.verify()


    def test_two_plus_one_plus_one_exposes_intersection_without_quorum(self):
        group, other, third = (codec.digest("group", item) for item in ("one", "two", "three"))
        self.scenarios["admin_groups"] = dict(zip(sorted(self.ledger.genesis["validators"]),
                                                  (group, group, other, third)))
        admin = self.verify()["administration"]
        self.assertFalse(admin["one_group_can_reach_quorum"])
        self.assertTrue(admin["loss_of_largest_group_blocks_quorum"])
        self.assertEqual(2, admin["minimum_quorum_intersection"])
        self.assertTrue(admin["one_group_can_cover_minimum_quorum_intersection"])

    def test_four_distinct_groups_and_unchanged_economic_results(self):
        baseline = self.verify()
        self.scenarios["admin_groups"] = {seat: codec.digest("group", seat)
                                         for seat in self.ledger.genesis["validators"]}
        self.scenarios["payee_groups"] = self.scenarios["admin_groups"].copy()
        report = self.verify()
        admin = report["administration"]
        self.assertEqual(4, admin["distinct_administrators"])
        self.assertFalse(admin["one_group_can_reach_quorum"])
        self.assertFalse(admin["one_group_can_cover_minimum_quorum_intersection"])
        self.assertFalse(admin["loss_of_largest_group_blocks_quorum"])
        self.assertEqual({"distinct_beneficiaries": 4, "largest_group_seats": 1}, report["payee_concentration"])
        self.assertEqual(baseline["cases"], report["cases"])
        self.assertIs(report["external_liquidity_verified"], False)
        self.assertIs(report["financial_authority"], False)

    def test_partial_known_positive_and_unknown_are_distinct(self):
        group, other = (codec.digest("group", item) for item in ("one", "two"))
        seats = sorted(self.ledger.genesis["validators"])
        self.scenarios["admin_groups"] = dict(zip(seats, (group, group, other, None)))
        self.scenarios["payee_groups"] = dict(zip(seats, (group, other, None, None)))
        report = self.verify()
        admin = report["administration"]
        self.assertIsNone(admin["distinct_administrators"])
        self.assertIsNone(admin["largest_group_seats"])
        self.assertEqual((2, 3), (admin["largest_group_seats_lower"], admin["largest_group_seats_upper"]))
        self.assertIsNone(admin["one_group_can_reach_quorum"])
        self.assertTrue(admin["one_group_can_cover_minimum_quorum_intersection"])
        self.assertTrue(admin["loss_of_largest_group_blocks_quorum"])
        payout = report["payee_concentration"]
        self.assertEqual((1, 3), (payout["largest_group_seats_lower"], payout["largest_group_seats_upper"]))
        self.assertIsNone(payout["distinct_beneficiaries"])
        self.scenarios["admin_groups"] = dict(zip(seats, (group, other, None, None)))
        admin = self.verify()["administration"]
        self.assertIsNone(admin["one_group_can_reach_quorum"])
        self.assertIsNone(admin["one_group_can_cover_minimum_quorum_intersection"])

    def test_all_null_reports_unknown_exposure_and_invalid_commitment_refuses(self):
        self.scenarios["admin_groups"] = dict.fromkeys(self.ledger.genesis["validators"], None)
        self.scenarios["payee_groups"] = self.scenarios["admin_groups"].copy()
        report = self.verify()
        admin = report["administration"]
        self.assertEqual((1, 4), (admin["largest_group_seats_lower"], admin["largest_group_seats_upper"]))
        self.assertIsNone(admin["one_group_can_reach_quorum"])
        self.assertIsNone(admin["loss_of_largest_group_blocks_quorum"])
        self.assertIsNone(admin["one_group_can_cover_minimum_quorum_intersection"])
        self.scenarios["admin_groups"]["validator-0"] = "not-a-commitment"
        with self.assertRaises(ValueError):
            self.verify()

    def test_all_partial_four_seat_assignments_match_exact_completion_bounds(self):
        groups = tuple(codec.digest("group", str(i)) for i in range(4))
        seats = sorted(self.ledger.genesis["validators"])
        for assignment in product((*groups, None), repeat=4):
            # The real input checker validates every non-null commitment. Enumerate
            # every consistent assignment as a separate reference for the bounds.
            observed = economics.concentration(dict(zip(seats, assignment)), set(seats), "group")
            completions = product(*(groups if group is None else (group,) for group in assignment))
            maxima = [max(values.count(group) for group in groups) for values in completions]
            lower, upper = economics.concentration_bounds(observed)
            self.assertEqual((min(maxima), max(maxima)), (lower, upper), assignment)
            for threshold in (2, 3):
                possible = {maximum >= threshold for maximum in maxima}
                expected = possible.pop() if len(possible) == 1 else None
                self.assertIs(economics.threshold_exposure(lower, upper, threshold), expected, assignment)
