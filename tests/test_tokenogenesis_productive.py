from copy import deepcopy
from dataclasses import replace
from unittest import TestCase

from qualification.tokenogenesis.construction import (Project, cash_events, check_events, checked_candidate,
                                                        search)
from qualification.tokenogenesis.productive_study import authored, confirm, freeze


class ProductiveConstructionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = confirm(freeze())

    def test_authored_economy_matches_exact_reference(self):
        result = self.report["reference"]
        self.assertEqual(result["grid"], {"cases": 2240, "pass": 540, "rejected": 1700})
        arm = result["four_buyers"]
        winner = arm["construction"]["selected"]
        self.assertEqual((arm["construction"]["evaluated"], arm["construction"]["passed"], arm["comparison"]), (60, 1, "TIE"))
        self.assertEqual((winner["expected_contribution"], winner["required_prefunding"]), (120_000, 900_000))
        self.assertEqual([path["venture_contribution"] for path in winner["paths"]], [300_000, -600_000])
        controls = result["controls"]
        self.assertEqual(controls["single_buyer"]["expected_contribution"], -420_000)
        self.assertEqual(controls["four_separate"]["expected_contribution"], -1_680_000)
        self.assertEqual(controls["route_40k"]["expected_contribution"], -8_000)
        self.assertEqual(controls["route_boundary"]["expected_contribution"], 0)
        self.assertEqual(controls["route_boundary"]["status"], "FAIL")

    def test_earned_reuse_preserves_protected_reserve(self):
        trial = self.report["reference"]["earned_successor"]
        self.assertEqual([row["second_attempt"] for row in trial], [False, True, False])
        self.assertEqual([row["second_prefunding"] for row in trial], [450_000, 300_000, 300_000])
        self.assertEqual([row["expected_joint_contribution"] for row in trial], [120_000, 288_000, 120_000])
        self.assertEqual([row["cash"] for row in trial[1]["terminal_paths"]], [300_000, 1_500_000, 1_050_000])

    def test_cash_timing_and_heterogeneous_conditions(self):
        cases = self.report["confirmation"]
        self.assertEqual([name for name, case in cases.items() if case["construction"]["selected"]],
                         ["early-earned-invoices", "heterogeneous-funded"])
        scenario = cases["heterogeneous-funded"]["construction"]["selected"]
        self.assertEqual(scenario["buyers"], ["cooperative", "manufacturer", "studio", "research-lab"])
        self.assertEqual((scenario["expected_contribution"], scenario["required_prefunding"]), (32_310, 391_000))
        self.assertEqual({row["outcome"] for row in scenario["paths"]}, {"all-qualified", "partial-delivery", "no-delivery"})
        witness = self.report["challenge"]
        self.assertEqual((witness["capital"], witness["before"], witness["after"]), (700_000, 900_000, 675_000))

    def test_deposits_spend_only_on_their_own_invoices(self):
        project = Project.read(self.report["confirmation"]["heterogeneous-funded"]["model"])
        cohort = project.buyers[:-1]
        outcome = project.outcomes[1]
        rows = cash_events(project, cohort, "shared", "staged", outcome)
        check_events(project, cohort, "shared", "staged", outcome, rows)
        illicit = deepcopy(rows)
        first = illicit[0]
        first["liquid_delta"] = first["customer_escrow_delta"]
        with self.assertRaises(ValueError):
            check_events(project, cohort, "shared", "staged", outcome, illicit)
        premature = deepcopy(rows)
        invoice = next(i for i, row in enumerate(premature) if row["kind"] == "authorized_invoice")
        premature.insert(len(cohort) + 4, premature.pop(invoice))
        with self.assertRaises(ValueError):
            check_events(project, cohort, "shared", "staged", outcome, premature)
        refund = next(i for i, row in enumerate(rows) if row["kind"] == "refund_deposit")
        missing = rows[:refund] + rows[refund + 1:]
        with self.assertRaises(ValueError):
            check_events(project, cohort, "shared", "staged", outcome, missing)

    def test_validates_exact_inputs_and_frozen_evidence(self):
        document = authored().document()
        self.assertEqual(Project.read(document), authored())
        for corrupt in ({"capital": -1}, {"shareable": 1}, {"buyers": document["buyers"] * 2},
                        {"outcomes": document["outcomes"][:1]}):
            with self.subTest(corrupt=corrupt), self.assertRaises(ValueError):
                Project.read({**document, **corrupt})
        with self.assertRaisesRegex(ValueError, "source-bound"):
            confirm({**freeze(), "unit": "TEST"})
        case = replace(authored(), capital=0)
        self.assertEqual(search(case)["decision"], "ABSTAIN")
        plan = checked_candidate(replace(case, route=1), case.buyers, "shared", "batch")
        self.assertEqual(plan["expected_contribution"], "599984/5")
