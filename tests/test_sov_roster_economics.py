"""Exercise current-roster review against a disposable dual-PQ certified history."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import codec, ledger, reserve_mandates, wallet
from qualification.checkpoint_sync import state_head
from scripts import review_sov_roster_economics as review
from scripts import review_sov_validator_economics as stress
from tests import test_dynamic_sov_roster


class RosterEconomicsReviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        test_dynamic_sov_roster.DynamicSovRosterTests.setUpClass()

    def setUp(self):
        self.roster = test_dynamic_sov_roster.DynamicSovRosterTests()
        self.addCleanup(self.roster.doCleanups)
        self.roster.setUp()
        self.roster.funded_profile()
        payload = self.roster.reserve_support(self.roster.add_scope(), "validator-3", due=6, amount=12)
        self.roster.change(payload, incoming="entrant", payee="new-payee")
        self.budget = payload["budget"]
        self.scenarios = {
            "schema": stress.SCENARIOS, "admin_groups": None, "payee_groups": None,
            "cases": {"one-percent-of-fee-floor": stress.BASE | {"fees_bps": 100}},
        }
        self.archive = Path(self.enterContext(TemporaryDirectory()))
        (self.archive / "seals").mkdir()
        wallet.write_json(self.archive / "genesis.json", self.roster.genesis)

    def audit(self, *, checkpoint=None, budget=None, **kwargs):
        for height, raw in enumerate(self.roster.seals, 1):
            (self.archive / "seals" / f"{height:08d}.json").write_bytes(raw)
        selected = state_head(self.roster.chain) if checkpoint is None else checkpoint
        selected_budget = self.budget if budget is None else budget
        return review.verify(self.archive, selected, selected_budget, self.scenarios, **kwargs)

    def test_debited_mandate_still_holds_unpaid_exact_liability_and_rejects_a_shortfall(self):
        self.roster.certify(self.roster.reserve_transfer(14))
        original = state_head(self.roster.chain)
        with self.assertRaisesRegex(ledger.LedgerError, "mandate capacity committed"):
            self.roster.chain.prepare_block([self.roster.reserve_transfer(2)])
        report = self.audit()
        self.assertEqual((5, 4), (report["validator_seats"], report["quorum"]))
        reserve = report["native_reserve"]
        self.assertEqual(("22", "21"), (reserve["mandate_remaining_atoms"], reserve["outstanding_gross_atoms"]))
        self.assertEqual({"scheduled": 1}, reserve["outstanding_status"])
        self.assertEqual(0, reserve["settled_obligations"])
        cases = report["cases"]
        self.assertTrue(cases["reviewed-base"]["steady_state"]["native_coverage"])
        self.assertTrue(cases["zero-fee-demand"]["transition"][0]["native_coverage"])
        self.assertFalse(cases["zero-fee-demand"]["steady_state"]["native_coverage"])
        self.assertEqual("2", cases["one-percent-of-fee-floor"]["steady_state"]["operators"]["entrant"]["uncovered_atoms"])
        self.assertFalse(report["actual_revenue_verified"])
        self.assertEqual(original, state_head(self.roster.chain))

        mandate = self.roster.chain.state["founder_authority"][reserve_mandates.FIELD]["network-security"]
        self.roster.founder_control({"decision": reserve_mandates.REVOKE, "role": "network-security",
                                     "predecessor": mandate["id"]})
        suspended = self.audit()
        self.assertEqual("held", suspended["native_reserve"]["mandate_status"])
        self.assertEqual({"mandate-window": 1}, suspended["native_reserve"]["outstanding_status"])
        self.assertEqual("21", suspended["native_reserve"]["outstanding_gross_atoms"])
        self.assertFalse(suspended["cases"]["zero-fee-demand"]["transition"][0]["native_coverage"])

    def test_valid_budget_replacement_does_not_erase_earlier_liabilities(self):
        survivors = [name for name in self.roster.chain.state["validators"] if name != "validator-3"]
        retirement = {"kind": "retire", "operator": "validator-3"}
        next_scope = self.roster.scope(retirement, survivors)
        self.roster.change(next_scope)
        with self.assertRaisesRegex(ValueError, "current roster scope"):
            self.audit()

        for _ in range(2):
            chain = self.roster.chain
            outgoing = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 1})
            self.roster.certify(ledger.envelope(outgoing, signatures=self.roster.sign("founder", ledger.tx_message(outgoing))))
        reviewed = self.audit(budget=next_scope["budget"])
        self.assertEqual((4, 3), (reviewed["validator_seats"], reviewed["quorum"]))
        reserve = reviewed["native_reserve"]
        self.assertEqual((1, 1, "21"), (reserve["earlier_budget_obligations"], reserve["past_due_unpaid"],
                                        reserve["outstanding_gross_atoms"]))
        self.assertEqual({"past-due": 1}, reserve["outstanding_status"])
        self.assertEqual([], reviewed["cases"]["zero-fee-demand"]["transition"])
        with self.assertRaisesRegex(ValueError, "frozen state commitment"):
            self.audit(budget=next_scope["budget"], checkpoint=state_head(self.roster.chain) | {
                "state_root": codec.digest("disposable-roster-checkpoint", "other"),
            })

    def test_dated_external_funding_pin_and_single_use_across_payers(self):
        checkpoint = state_head(self.roster.chain)

        def ref(value):
            return codec.digest("disposable-roster-external-funding", value)

        source = ref("source")
        reviewed = {
            "schema": review.FUNDING, "checkpoint": checkpoint, "budget": self.roster.chain.state["validator_roster_scope"]["budget"],
            "assessment": ref("private assessment"), "funding_sources": {
                source: {"currency": "CAD", "capacity_minor": 100, "available_from": "2026-12-10",
                         "available_through": "2026-12-15", "evidence": ref("external cash record fixture")},
            },
            "funding": [
                {"payer": ref(payer), "currency": "CAD", "due_on": due, "due_minor": amount, "authorized_minor": amount,
                 "evidence": ref(payer + " due"), "draws": {source: amount}}
                for payer, due, amount in (("payer-a", "2026-12-12", 60), ("payer-b", "2026-12-15", 40))
            ],
        }
        original = codec.digest(review.FUNDING, reviewed)
        report = self.audit(funding=reviewed, funding_pin=original)
        self.assertEqual("declared-positions-reconciled", report["external_funding"]["status"])
        self.assertEqual((2, 1), (report["external_funding"]["positions"], report["external_funding"]["sources"]))
        self.assertFalse(report["external_liquidity_verified"])
        self.assertFalse(report["financial_authority"])

        for change, reason in (({"due_on": "2026-12-16"}, "unavailable on"),
                               ({"currency": "USD"}, "currency differs"),
                               ({"due_minor": 41, "authorized_minor": 41, "draws": {source: 41}},
                                "combined funding draws exceed")):
            with self.subTest(reason=reason):
                altered = deepcopy(reviewed)
                altered["funding"][1].update(change)
                with self.assertRaisesRegex(ValueError, reason):
                    self.audit(funding=altered, funding_pin=codec.digest(review.FUNDING, altered))
        with self.assertRaisesRegex(ValueError, "retained commitment"):
            self.audit(funding=reviewed | {"assessment": ref("unreviewed change")}, funding_pin=original)
