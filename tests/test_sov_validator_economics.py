from copy import deepcopy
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
