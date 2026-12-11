"""Exercise current-roster review against a disposable dual-PQ certified history."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import codec, dynamic_sov_roster, ledger, reserve_mandates, roster_funding, wallet
from cryptogenesis.sov_constitution import OPENING_ATOMS
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from scripts import review_sov_roster_economics as review
from scripts import review_sov_validator_economics as stress
from tests import test_dynamic_sov_roster, test_native_committee_handoff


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


class CommitteeRosterFundingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_committee_handoff.NativeCommitteeHandoffTests.setUpClass()

    def setUp(self):
        self.committee = test_native_committee_handoff.NativeCommitteeHandoffTests()
        self.addCleanup(self.committee.doCleanups)
        self.committee.setUp()
        self.roster = self.committee.roster
        genesis = self.roster.genesis
        genesis[roster_funding.FIELD] = roster_funding.PROFILE
        mandate = genesis["founder_authority"][reserve_mandates.FIELD]["network-security"]
        mandate.update(recipients=sorted(set(self.committee.payees.values()) | {"payee-3"}), total_atoms=90,
                       per_payment_atoms=90, through_height=25)
        self.committee.enroll(bounded=True)
        self.chain = self.committee.chain

    def draw(self, epoch, size):
        scope = self.committee.seed_scope(epoch, f"{epoch:02x}" * 32, size=size)
        body = self.roster.approved_request(scope)["transaction"]
        self.roster.certify(self.roster.envelope(body, self.committee.seed_proof(body)))
        return self.committee.rotate_scope()

    def rotation_envelope(self, body):
        members = body["payload"]["change"]["members"]
        entering = members.keys() - self.chain.state["validators"].keys()
        handoff = list(members)[:2 * len(members) // 3 + 1]

        def signatures(roles, purpose):
            message = dynamic_sov_roster.message(self.chain, body, purpose)
            return {name: self.roster.sign(signer, message) for name, signer in roles.items()}

        proof = {
            "parent": self.chain.tip,
            "handoff": signatures({name: name for name in handoff}, "handoff"),
            "review": signatures({name: name for name in self.roster.fixture.authorities[:3]}, "review"),
            "possession": signatures({name: name for name in entering - set(handoff)}, "possession"),
            "payee": signatures({name: members[name]["payee"] for name in entering}, "payee"),
        }
        return self.roster.envelope(body, proof)

    def test_funded_committee_contracts_with_due_claim_and_refuses_overbooking(self):
        roster, chain = self.roster, self.chain
        chain_id = chain.chain_id
        opening = chain.state["accounts"]["network-security"]["balance"]
        grow = self.draw(1, 5)
        seats = grow["change"]["members"]
        roster.reserve_support(grow, next(iter(seats)), due=6, amount=3)
        for row in grow["budget"]["transition"][0]["operators"].values():
            row.update(routine_cost_atoms="3", reserve_cap_atoms="3")
        grow_body = roster.approved_request(grow)["transaction"]
        roster.certify(self.rotation_envelope(grow_body))
        self.assertEqual((5, 4), (chain.validator_count, chain.quorum))
        funded_checkpoint = state_head(chain)
        funded = chain.state[roster_funding.FIELD]["outstanding"]
        self.assertEqual({(seat["payee"], 3, 9, 6) for seat in seats.values()},
                         {(entry["recipient"], entry["amount"], entry["fee"], entry["due_height"])
                          for entry in funded.values()})
        self.assertEqual(5, len(funded))

        balances_before_fees = chain.state["accounts"]
        roster.certify(roster.reserve_transfer(21))
        reserve = chain.state["founder_authority"][reserve_mandates.FIELD]["network-security"]
        self.assertEqual((30, opening - 30), (reserve["spent_atoms"], chain.state["accounts"]["network-security"]["balance"]))
        for _ in range(2):
            payment = chain.transaction("transfer", "founder", {"to": "payee-3", "amount": 1})
            roster.certify(ledger.envelope(payment, signatures=roster.sign("founder", ledger.tx_message(payment))))
        self.assertEqual(funded, chain.state[roster_funding.FIELD]["outstanding"])
        self.assertEqual(60, reserve["terms"]["total_atoms"] - reserve["spent_atoms"])
        self.assertEqual(60, sum(item["amount"] + item["fee"] for item in funded.values()))
        self.assertGreaterEqual(chain.height, 6)

        contract = self.draw(2, 4)
        parked, = seats.keys() - contract["change"]["members"].keys()
        payee = seats[parked]["payee"]
        accrued_balance = chain.state["accounts"][payee]["balance"]
        self.assertGreater(accrued_balance, balances_before_fees[payee]["balance"])
        liability, = (identity for identity, item in funded.items() if item["recipient"] == payee)
        overlap = roster.reserve_support(deepcopy(contract), next(iter(contract["change"]["members"])),
                                         due=chain.height + 4, amount=3)
        with self.assertRaisesRegex(ledger.LedgerError, "earlier native roster funding commitments are still outstanding"):
            roster.request(overlap)
        overlap_body = chain.transaction(ledger.SOV_DYNAMIC_ROSTER_OPERATION, "governance", overlap)
        roster.authorize(overlap_body)
        before_refusals = state_head(chain)
        with self.assertRaisesRegex(ledger.LedgerError, "earlier native roster funding commitments are still outstanding"):
            chain.prepare_block([self.rotation_envelope(overlap_body)])
        with self.assertRaisesRegex(ledger.LedgerError, "mandate capacity committed"):
            chain.prepare_block([roster.reserve_transfer(1)])
        self.assertEqual(before_refusals, state_head(chain))

        contract_body = roster.approved_request(contract)["transaction"]
        roster.certify(self.rotation_envelope(contract_body))
        self.assertEqual((chain_id, 4, 3), (chain.chain_id, chain.validator_count, chain.quorum))
        self.assertNotIn(parked, chain.state["validator_payees"])
        self.assertNotIn(parked, chain.state["retired_validators"])
        self.assertEqual(accrued_balance, chain.state["accounts"][payee]["balance"])
        self.assertEqual(funded, chain.state[roster_funding.FIELD]["outstanding"])

        roster.certify(roster.reserve_transfer(3, payee=payee, liability=liability))
        settled = chain.state[roster_funding.FIELD]
        self.assertEqual(1, settled["settled_count"])
        self.assertEqual({identity: item for identity, item in funded.items() if identity != liability},
                         settled["outstanding"])
        self.assertEqual((accrued_balance + 3, opening - 42),
                         (chain.state["accounts"][payee]["balance"], chain.state["accounts"]["network-security"]["balance"]))
        with self.assertRaisesRegex(ledger.LedgerError, "does not name an outstanding native roster liability"):
            chain.prepare_block([roster.reserve_transfer(3, payee=payee, liability=liability)])

        history = NativeHistory(roster.genesis, chain_id, lambda height: codec.loads(roster.seals[height - 1]),
                                retain_blocks=False)
        self.addCleanup(history.close)
        observer, _ = history.advance(chain.height, chain.tip, checkpoint=funded_checkpoint)
        self.assertEqual(state_head(chain), state_head(observer))
        self.assertEqual(OPENING_ATOMS, sum(account["balance"] for account in observer.state["accounts"].values()))
