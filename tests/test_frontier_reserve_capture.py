import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase

from cryptogenesis import codec
from scripts import check_frontier_reserve_capture as capture


def reference(name):
    return codec.digest("fixture", name)


class FrontierReserveReview(TestCase):
    def setUp(self):
        self.now = int(time())
        self.payer = reference("liable institution")
        self.liquidity = reference("bank funding source")
        self.position = reference("position 1")
        self.plan = {
            "schema": capture.PLAN, "chain_id": reference("chain"), "source": "1" * 40,
            "reserve": "frontier", "recipient": "worker", "payer": self.payer, "beneficiary": reference("beneficiary"),
            "recipient_owner": reference("worker"), "reviewer": reference("independent reviewer"),
            "award": reference("unique award"), "agreement": reference("executed agreement"), "class": "FC-C",
            "parent": None, "reused_asset": None, "currency": "CAD", "cap_atoms": 100, "cap_external_minor": 20,
            "cap_cost_minor": 120, "hurdle_minor": 30, "approved_at": self.now - 180, "work_after": self.now - 120,
            "valid_until": self.now + 400, "evidence": {field: reference(field) for field in capture.ECONOMIC_EVIDENCE},
            "finance": self.finance(35),
        }
        mandate = {"role": "frontier-reserve", "account": "frontier", "version": 1, "terms": {
            "purpose": reference("purpose"), "recipients": ["worker"], "total_atoms": 500, "per_payment_atoms": 115,
            "from_height": 2, "through_height": 40,
        }}
        self.portfolio = {
            "schema": capture.PORTFOLIO, "checkpoint": {"chain_id": self.plan["chain_id"], "height": 10,
                                                         "block_id": reference("block"), "state_root": reference("root")},
            "observed_at": self.now - 5, "valid_until": self.now + 100, "mandate": mandate,
            "reserve_balance_atoms": 1_000, "minimum_fee_atoms": 2, "history": {},
            "funding_sources": {self.liquidity: {"currency": "CAD", "capacity_minor": 100,
                                                 "available_from": "2026-01-01", "available_through": "2027-01-01",
                                                 "evidence": reference("bank statement")}},
            "funding": [{"payer": self.payer, "due_minor": 35, "authorized_minor": 40, "currency": "CAD",
                         "due_on": "2026-12-21", "evidence": self.position, "draws": {self.liquidity: 35}}],
        }
        self.bind_mandate()
        self.result = {
            "schema": capture.RESULT, "acceptance": reference("verified outcome"), "finance": self.finance(35),
            "reviewer": self.plan["reviewer"], "benefit": {
                "kind": "external-cash-collected", "id": reference("one economic event"),
                "proof": reference("collected funds"), "counterparty": reference("unaffiliated customer"),
                "beneficiary": self.plan["beneficiary"], "realized_at": self.now - 70,
                "observed_minor": 280, "baseline_minor": 50,
                "comparison": {"baseline": self.plan["evidence"]["baseline"], "method": self.plan["evidence"]["method"],
                               "evidence": reference("matched scope and quality")},
            },
            "retained_asset": reference("reusable owner rights"), "rights": self.plan["evidence"]["rights"],
            "costs": {"nonreward_minor": 70, "incremental_minor": 35, "evidence": reference("complete costs")},
            "valuation": {"method": self.plan["evidence"]["valuation_method"], "evidence": reference("current rate"),
                          "currency": "CAD", "priced_at": self.now - 7, "valid_until": self.now + 23,
                          "minor": 1, "atoms": 7},
            "amount_atoms": 70, "fee_atoms": 3, "work_started_at": self.now - 100,
            "accepted_at": self.now - 50, "reviewed_at": self.now - 2, "valid_until": self.now + 200,
        }

    def bind_mandate(self):
        mandate = self.portfolio["mandate"]
        definition = {key: mandate[key] for key in ("role", "account", "version", "terms")}
        identifier = codec.digest("sovereign-native-reserve-mandate-v1", definition)
        self.plan["mandate"] = identifier
        mandate.update(id=identifier, spent_atoms=30, revoked=False)

    def finance(self, due):
        return {"assessment": reference("reviewed assessment"), "disposition": "covered-material-liabilities",
                "positions": {self.position: {"payer": self.payer, "currency": "CAD", "due_on": "2026-12-21",
                                               "due_minor": due}}}

    def independent_pins(self):
        plan_pin = codec.digest(capture.PLAN, self.plan)
        portfolio_pin = codec.digest(capture.PORTFOLIO, self.portfolio)
        self.result.update(plan=plan_pin, portfolio=portfolio_pin)
        return {"plan_pin": plan_pin, "portfolio_pin": portfolio_pin,
                "result_pin": codec.digest(capture.RESULT, self.result)}

    def verify(self, pins=None):
        return capture.verify(self.plan, self.portfolio, self.result, now=self.now,
                              **(self.independent_pins() if pins is None else pins))

    def settled_parent(self):
        parent = reference("previous award")
        reused = reference("previous retained asset")
        previous = {"beneficiary": self.plan["beneficiary"], "retained_asset": reused, "benefit": reference("previous benefit"),
                    "benefit_evidence": reference("previous collected amount"), "settlement": reference("previous transfer")}
        self.portfolio["history"][parent] = previous
        return parent, reused

    def test_capture_reconciles_net_external_value_and_leaves_native_authority_untouched(self):
        old = deepcopy(self.portfolio)
        receipt = self.verify()
        self.assertEqual((230, 105, 11, 114), tuple(receipt[key] for key in (
            "realized_minor", "other_cost_minor", "reward_and_fee_minor", "retained_net_minor")))
        self.assertEqual(73, receipt["gross_debit_atoms"])
        self.assertIs(receipt["settlement_authorized"], False)
        self.assertEqual(self.portfolio, old)

    def test_successor_counts_only_measured_incremental_benefit(self):
        parent, reused = self.settled_parent()
        self.plan.update({"class": "FC-S", "parent": parent, "reused_asset": reused})
        self.result["benefit"].update(kind="internal-expense-avoided", counterparty=None,
                                      baseline_minor=450, observed_minor=250)
        receipt = self.verify()
        self.assertEqual((200, 84), (receipt["realized_minor"], receipt["retained_net_minor"]))
        self.plan["reused_asset"] = reference("substituted asset")
        with self.assertRaisesRegex(ValueError, "retained capability"):
            self.verify()

    def test_discovery_and_invention_remain_outside_this_reward(self):
        for version in ("FC-D", "FC-I"):
            with self.subTest(version=version):
                self.plan["class"] = version
                with self.assertRaisesRegex(ValueError, "only realized Capture or Successor"):
                    self.verify()

    def test_authenticated_scope_cannot_be_replaced_by_a_changed_agreement_or_result(self):
        pins = self.independent_pins()
        old = self.plan["agreement"]
        self.plan["agreement"] = reference("substituted agreement")
        with self.assertRaisesRegex(ValueError, "independently retained commitment"):
            self.verify(pins)
        self.plan["agreement"] = old
        self.result["benefit"]["observed_minor"] += 1
        with self.assertRaisesRegex(ValueError, "independently retained commitment"):
            self.verify(pins)
        self.result["rights"] = reference("unrelated rights")
        with self.assertRaisesRegex(ValueError, "retained rights"):
            self.verify()

    def test_independence_and_evidence_scope(self):
        reviewer = self.plan["reviewer"]
        self.plan["reviewer"] = self.payer
        with self.assertRaisesRegex(ValueError, "distinct accountable party"):
            self.verify()
        self.plan["reviewer"] = reviewer
        self.result["benefit"]["comparison"]["method"] = reference("different baseline method")
        with self.assertRaisesRegex(ValueError, "differs from the prospective baseline"):
            self.verify()

    def test_unrealized_circular_and_duplicated_value_refused(self):
        benefit = deepcopy(self.result["benefit"])
        for changes, problem in (({"kind": "uncollected-invoice"}, "collected external receipts"),
                                 ({"counterparty": self.payer}, "circular"),
                                 ({"realized_at": self.now + 10}, "realized before acceptance")):
            with self.subTest(changes=changes):
                self.result["benefit"] = {**benefit, **changes}
                with self.assertRaisesRegex(ValueError, problem):
                    self.verify()
        self.result["benefit"] = benefit
        parent, _ = self.settled_parent()
        for prior_key, observed_key in (("benefit", "id"), ("benefit_evidence", "proof")):
            with self.subTest(key=prior_key):
                row = self.portfolio["history"][parent]
                old, row[prior_key] = row[prior_key], benefit[observed_key]
                with self.assertRaisesRegex(ValueError, "already been rewarded"):
                    self.verify()
                row[prior_key] = old
        self.portfolio["history"][self.plan["award"]] = self.portfolio["history"][parent]
        with self.assertRaisesRegex(ValueError, "same award"):
            self.verify()

    def test_complete_cost_and_native_and_external_gross_ceilings(self):
        self.result["fee_atoms"] = 31
        with self.assertRaisesRegex(ValueError, "prospective native ceiling"):
            self.verify()
        self.result["fee_atoms"] = 3
        self.plan["cap_external_minor"] = 10
        with self.assertRaisesRegex(ValueError, "external-value ceiling"):
            self.verify()
        self.plan["cap_external_minor"] = 11
        self.plan["hurdle_minor"] = 114
        with self.assertRaisesRegex(ValueError, "prospective hurdle"):
            self.verify()
        self.plan["hurdle_minor"] = 113
        self.result["costs"]["incremental_minor"] = 51
        with self.assertRaisesRegex(ValueError, "complete costs"):
            self.verify()

    def test_revocation_fee_floor_expiry_and_timing_refused(self):
        self.portfolio["mandate"]["revoked"] = True
        with self.assertRaisesRegex(ValueError, "unavailable or revoked"):
            self.verify()
        self.portfolio["mandate"]["revoked"] = False
        self.result["fee_atoms"] = 1
        with self.assertRaisesRegex(ValueError, "network fee"):
            self.verify()
        self.result["fee_atoms"] = 2
        self.result["valuation"]["valid_until"] = self.now
        with self.assertRaisesRegex(ValueError, "valuation has expired"):
            self.verify()
        self.result["valuation"]["valid_until"] += 1
        self.result["work_started_at"] = self.plan["work_after"] - 1
        with self.assertRaisesRegex(ValueError, "work began before prospective terms"):
            self.verify()
        self.result["work_started_at"] += 1
        self.portfolio["valid_until"] = self.now
        with self.assertRaisesRegex(ValueError, "portfolio has expired"):
            self.verify()

    def test_shared_funding_matches_actual_reviewed_party_and_liability(self):
        self.result["finance"]["positions"][self.position]["payer"] = reference("another liable party")
        with self.assertRaisesRegex(ValueError, "assessed party"):
            self.verify()
        self.result["finance"] = self.finance(39)
        with self.assertRaisesRegex(ValueError, "assessed party, amount or due date"):
            self.verify()
        self.result["finance"] = self.finance(35)
        self.portfolio["funding"].append({"payer": reference("separate party"), "due_minor": 66, "authorized_minor": 66,
                                          "currency": "CAD", "due_on": "2026-12-31", "evidence": reference("position 2"),
                                          "draws": {self.liquidity: 66}})
        with self.assertRaisesRegex(ValueError, "combined funding draws"):
            self.verify()

    def test_final_review_can_fund_updated_liabilities_and_a_smaller_gross_award(self):
        old = deepcopy(self.portfolio)
        pins = self.independent_pins()
        capture.check_plan(self.plan, old, plan_pin=pins["plan_pin"], portfolio_pin=pins["portfolio_pin"], now=self.now)
        self.portfolio["reserve_balance_atoms"] = 75
        self.portfolio["funding"][0].update(due_minor=38, draws={self.liquidity: 38})
        self.result["finance"] = self.finance(38)
        amended_pins = self.independent_pins()
        self.assertEqual(pins["plan_pin"], amended_pins["plan_pin"])
        self.assertEqual(73, self.verify(amended_pins)["gross_debit_atoms"])
        self.portfolio["reserve_balance_atoms"] = 72
        with self.assertRaisesRegex(ValueError, "current reserve balance"):
            self.verify()

    def test_exact_protected_command_returns_review_evidence_and_does_not_write(self):
        pins = self.independent_pins()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            docs = {"plan.json": self.plan, "portfolio.json": self.portfolio, "result.json": self.result}
            for name, doc in docs.items():
                (root / name).write_bytes(codec.canonical(doc))
            command = [sys.executable, "scripts/check_frontier_reserve_capture.py", str(root / "plan.json"),
                       str(root / "portfolio.json"), "--plan-pin", pins["plan_pin"], "--portfolio-pin", pins["portfolio_pin"]]
            plan = subprocess.run(command, check=True, capture_output=True)
            self.assertIs(json.loads(plan.stdout)["settlement_authorized"], False)
            readback = subprocess.run(command + ["--result", str(root / "result.json"), "--result-pin", pins["result_pin"]],
                                      check=True, capture_output=True)
            self.assertEqual(json.loads(readback.stdout), self.verify(pins))
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()},
                             {name: codec.canonical(doc) for name, doc in docs.items()})
