"""Exact settlement, scope boundaries and counterexamples for the availability study."""

from dataclasses import replace
from itertools import product
import unittest

from qualification.tokenogenesis.model import FAMILIES, SEATS, Signal, fee_credits, market_offers, minimum_proof_reward
from qualification.tokenogenesis.proposal import proposal
from qualification.tokenogenesis.settlement import settle, synthetic_events
from qualification.tokenogenesis.study import freeze, qualification, reference, settlement_fixture
from qualification.tokenogenesis.studio import render


class TokenogenesisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = freeze()
        cls.case, cls.family, cls.events, cls.receipt = settlement_fixture(cls.frozen)

    def test_reproduce_issue_reference_and_strict_boundary(self):
        r = reference()
        self.assertEqual((r["scenarios"], r["feasible"], r["infeasible"], r["checks"]), (144, 31, 113, 237))
        self.assertEqual(r["issue_example"], {"reward": 142, "liability": 568, "strict_incentive_margin_hundredths": 70})
        self.assertEqual(minimum_proof_reward(8, Signal(100, 0)), 9)
        self.assertIsNone(minimum_proof_reward(8, Signal(50, 50)))

    def test_hybrid_budget_minimum_matches_exhaustive_integer_offers(self):
        for honest, shirk, cost, outside in product((60, 85, 100), (0, 20), (1, 3, 6), (0, 2, 8)):
            case = replace(self.case, costs=(cost,) * 4, outside=(outside,) * 4, quoted=Signal(honest, shirk))
            offer = market_offers(case, "retainer_and_proof")[0]
            best = min(retainer + bonus for retainer, bonus in product(range(24), repeat=2)
                       if (honest - shirk) * bonus > 100 * cost
                       and 100 * retainer + honest * bonus >= 100 * (cost + outside))
            self.assertEqual(offer.retainer + offer.bonus, best)

    def test_actual_ledger_fraction_and_remainder_conserve(self):
        scenario = replace(self.case, fee_stream=(1,) * 9, fee_share_bps=5_000)
        expected = {**dict.fromkeys(SEATS, 1), "collector": 5}
        self.assertEqual(fee_credits(scenario), expected)

    def test_confirmation_keeps_conventional_wins_and_refusals(self):
        r = qualification(self.frozen)
        self.assertEqual(r["case_count"], 10)
        self.assertEqual(list(r["family_pass_counts"]), list(FAMILIES))
        cases = {x["scenario"]: x for x in r["scenarios"]}
        self.assertEqual(cases["cost-of-entry"]["nondominated"], ["retainer_and_proof"])
        self.assertEqual(cases["measurement-outage"]["nondominated"], ["conventional_service"])
        self.assertEqual(cases["joint-deviation-pressure"]["provision"], "ABSTAIN")
        self.assertEqual(cases["common-service-control"]["provision"], "ABSTAIN")
        self.assertEqual(cases["affiliated-review"]["provision"], "ABSTAIN")
        with self.assertRaisesRegex(ValueError, "registered calibration"):
            qualification({**self.frozen, "calibration_sha256": "0" * 64})

    def test_fully_costed_proposal_declines_to_activate(self):
        record = proposal(self.frozen)
        self.assertEqual(record["funding_gap"], 4)
        self.assertEqual(record["final_verdict"], "ABSTAIN")
        self.assertIsNone(record["activation_checkpoint"])
        self.assertFalse(record["policy_change_authorized"])
        self.assertEqual(record["illustrative_value_scenarios"][0]["annual_economic_output_usd"], str(128 * 10**18))
        self.assertEqual(record["candidate_constitution"]["atomic_supply"], str(10**18))

    def test_studio_preserves_same_exact_result_in_both_languages(self):
        from json import loads
        expected = qualification(self.frozen)
        for language in ("en", "fr"):
            ui = render(expected, language)
            self.assertIn(f'lang="{language}"', ui)
            self.assertEqual(ui.count("<details>"), expected["case_count"])
            self.assertEqual(loads(ui.split('id="report">', 1)[1].split('</script>', 1)[0]), expected)

    def test_exhaustive_terminal_states_conserve_prefunded_liability(self):
        offers = market_offers(self.case, self.family)
        for decisions in product(("accept", "reject", "appeal-accept", "appeal-reject"), repeat=4):
            original = synthetic_events(self.case, decisions)
            outcome = settle(self.case, self.family, original)
            receipt = outcome["disposition"]
            evidence = self.case.proof_cost + sum(d.startswith("appeal-") for d in decisions) * self.case.review_cost
            payments = sum(offer.retainer + (offer.bonus if verdict.endswith("accept") else 0)
                           for offer, verdict in zip(offers, decisions, strict=True))
            self.assertEqual(receipt["closing_payer_credits"], self.case.budget - evidence - payments)
            self.assertGreaterEqual(receipt["unused_reservation_returned"], 0)
            retry = settle(self.case, self.family, original + [dict(original[-1])])
            self.assertEqual(retry["terminal_digest"], outcome["terminal_digest"])
            self.assertEqual(retry["retries_ignored"], 1)

    def test_reject_conflicts_unauthorized_roles_and_incomplete_accounting(self):
        with self.assertRaisesRegex(ValueError, "cannot reserve"):
            settle(replace(self.case, budget=10), self.family, self.events)
        with self.assertRaisesRegex(ValueError, "distinct enrolled"):
            settle(replace(self.case, reviewer=self.case.controllers[0]), self.family, self.events)
        with self.assertRaisesRegex(ValueError, "invalid initial decision"):
            settle(self.case, self.family, [{**self.events[0], "actor": self.case.payer}, *self.events[1:]])
        with self.assertRaisesRegex(ValueError, "conflicting retry"):
            settle(self.case, self.family, [*self.events, {**self.events[-1], "decision": "reject"}])
        with self.assertRaisesRegex(ValueError, "only one event"):
            settle(self.case, self.family, [self.events[0], {**self.events[1], "evidence": self.events[0]["evidence"]}])
        with self.assertRaisesRegex(ValueError, "must be resolved"):
            settle(self.case, self.family, [event for event in self.events if event["stage"] != "appeal"])
