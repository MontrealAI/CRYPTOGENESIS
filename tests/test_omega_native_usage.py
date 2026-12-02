from copy import deepcopy
from contextlib import redirect_stdout
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

from cryptogenesis import wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_app import WalletApplication
from sovereign_compute import native, native_sdk, omega_arrangements, omega_assets, omega_meter
from tests import test_omega_commerce


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux worker is required")
class OmegaNativeUsageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_omega_commerce.OmegaCommerceTest.setUpClass.__func__(cls)
        cls.genesis["native_compute"]["omega_usage"] = omega_meter.PROFILE

    setUp = test_omega_commerce.OmegaCommerceTest.setUp
    certify = test_omega_commerce.OmegaCommerceTest.certify
    sign = test_omega_commerce.OmegaCommerceTest.sign
    send = test_omega_commerce.OmegaCommerceTest.send
    register = test_omega_commerce.OmegaCommerceTest.register
    balance = test_omega_commerce.OmegaCommerceTest.balance

    def post(self, actor, action, data):
        self.certify(native_sdk.proposal(self.chain, actor, action, data))

    def usage(self, actor, action, identity, **params):
        self.certify(omega_arrangements.prepare_usage(self.chain, actor, action, identity, **params)["proposal"])

    def seed(self):
        spec = digest("native-usage", "pinned acceptance")
        claim = {"job": "service-qualification", "spec": spec, "evidence": digest("native-usage", "original delivery")}
        self.post("member", "job_commission", {**{k:claim[k] for k in ("job", "spec")},
                  "worker": "worker", "reviewer": "reviewer", "arbiter": "arbiter", "amount": 3, "expires": 40})
        self.post("worker", "job_submit", claim)
        verdict = {**claim, "verdict":digest("native-usage", "approved original")}
        self.post("reviewer", "job_review", {**verdict, "approve":True})
        self.post("member", "job_accept", verdict)
        self.post("worker", "job_settle", {"job":claim["job"]})
        self.document["qualification"] = claim
        self.register()
        self.asset = {"contract":1, "description":self.document}

    def schedule(self, agreement, *, sponsor="worker", start, end, units=3, price=7):
        view = omega_assets.inspect(self.chain, 1, self.document, account="member")
        acceptance = digest("native-usage", "actual reviewed work")
        return {"schema":omega_arrangements.SCHEDULE,"id":agreement,"kind":"metered-operation",
                "asset":view["id"],"description":view["commitment"],"sponsor":sponsor,
                "worker":"member","reviewer":"reviewer","arbiter":"arbiter","price":price,"cap":2*price*units,
                "periods":[{"start":start,"end":end,"expires":end+12,"units":units,"acceptance":acceptance},
                           {"start":end+1,"end":end+3,"expires":end+16,"units":units,"acceptance":acceptance}]}

    def fund(self, schedule):
        prepared = omega_arrangements.fund_schedule(self.chain, schedule, self.asset)
        self.certify(prepared["proposal"])
        return prepared["proposal"]["payload"]["input"]["steps"]

    def clock(self, height, *, owner="member"):
        while self.chain.height < height:
            self.send(owner, "offer-transfer", recipient=None)

    def test_overlapping_agreements_cannot_rebill_operation_and_partial_settlement_conserves_supply(self):
        self.seed()
        height = self.chain.height
        one = self.fund(self.schedule("a", start=height+3, end=height+5))[0]["job"]
        two = self.fund(self.schedule("b", start=height+3, end=height+5))[0]["job"]
        self.usage("member","operate",one,capability=1)
        self.assertEqual(self.chain.state["compute"]["jobs"][one]["meter"]["used"],1)
        # A newly signed transaction targeting a different agreement still cannot repeat sequence 1.
        jobs = self.chain.state["compute"]["jobs"]
        self.post("member",omega_meter.OPERATE,{"job":two,"spec":jobs[two]["spec"],"sequence":1,"capability":1})
        self.assertEqual(self.chain.state["compute"]["jobs"][two]["meter"]["used"],0)
        self.assertTrue(any(r["height"]==self.chain.height and r["status"]=="reverted"
                            for r in self.chain.state["compute"]["receipts"].values()))
        with self.assertRaisesRegex(ValueError, "certified usage"):
            self.post("member","job_submit",{"job":two,"spec":jobs[two]["spec"],"evidence":jobs[one]["meter"]["root"]})
        with self.assertRaisesRegex(ValueError, "window"):
            self.usage("member","submit",one)
        self.clock(height+5)
        self.usage("member","submit",one)
        self.usage("reviewer","review",one,decision={"approve":True,"verdict":digest("test","verified")})
        self.usage("worker","accept",one)
        sponsor, operator = self.balance("worker"), self.balance("member")
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda:self.chain), wallet_sdk.Vault(Path(directory)/"private"))
            quote = app.omega_usage({"account":"worker","action":"settle","job":one,"parameters":{}})["review"]
            self.assertEqual((quote["usage_pay"],quote["usage_refund"]),("7","14"))
        self.usage("worker","settle",one)
        self.assertEqual(self.balance("member"),operator+7)
        self.assertEqual(self.balance("worker"),sponsor+14-self.genesis["native_compute"]["base_fee"])
        proof = omega_arrangements.usage_receipt(self.chain,one)
        self.assertEqual((proof["reviewed_test_units"],proof["refunded_test_units"]),(7,14))
        native.validate_snapshot(self.chain,self.chain.state,self.chain.height)
        with self.assertRaisesRegex(ValueError, "already resolved"):
            self.usage("worker","settle",one)

    def test_unused_cancellation_and_expiry_restore_escrow(self):
        self.seed()
        height = self.chain.height
        first, second = self.fund(self.schedule("unused",start=height+3,end=height+5))
        self.usage("worker","cancel",first["job"])
        self.usage("worker","refund",second["job"])
        for step in (first,second):
            receipt = omega_arrangements.usage_receipt(self.chain,step["job"])
            self.assertEqual((receipt["reviewed_test_units"],receipt["refunded_test_units"]),(0,21))
        native.validate_snapshot(self.chain,self.chain.state,self.chain.height)
        self.assertEqual(self.chain.state["compute"]["jobs"][first["job"]]["reason"],"sponsor-cancelled-before-service")

    def test_transfer_and_invalidation_do_not_erase_but_stop_new_unauthorized_usage(self):
        self.seed()
        height = self.chain.height
        first = self.fund(self.schedule("continuity",start=height+2,end=height+10))[0]
        identity = first["job"]
        self.usage("member","operate",identity,capability=1)
        self.send("member","offer-transfer",recipient="reviewer")
        self.send("reviewer","acquire")
        with self.assertRaisesRegex(ValueError,"declines"):
            self.usage("member","operate",identity,capability=1)
        self.send("reviewer","invalidate-qualification",description=self.document,reason=digest("test","new adverse evidence"))
        with self.assertRaisesRegex(ValueError,"invalidated"):
            self.usage("member","operate",identity,capability=1)
        self.assertEqual(self.chain.state["compute"]["jobs"][identity]["meter"]["used"],1)
        self.clock(height+10, owner="reviewer")
        self.usage("member","submit",identity)
        self.usage("reviewer","review",identity,decision={"approve":False,"verdict":digest("test","operator disputed review")})
        self.usage("member","dispute",identity,decision={"challenge":digest("test","recorded work prior to transfer")})
        self.usage("arbiter","review",identity,decision={"approve":True,"verdict":digest("test","valid historic work")})
        self.usage("worker","accept",identity)
        self.usage("member","settle",identity)
        self.assertEqual(omega_arrangements.usage_receipt(self.chain,identity)["reviewed_test_units"],7)
        changed = deepcopy(self.chain.state)
        changed["compute"]["jobs"][identity]["meter"]["used"]=0
        with self.assertRaisesRegex(ValueError,"authenticated usage"):
            native.validate_snapshot(self.chain,changed,self.chain.height)

    def test_certified_portfolio_and_scoped_licence_recovery(self):
        from sovereign_compute import omega_graph

        with TemporaryDirectory() as directory:
            root = Path(directory)
            implementation = root / "deliverable.txt"
            implementation.write_bytes(b"qualified production instrument")
            self.document["implementation"] = omega_assets.artifact_commitment(implementation)
            implementation.rename(root / (self.document["implementation"].replace(":", "-") + ".artifact"))
            self.seed()
            self.send("member", "quote-licence", recipient="worker", rights=["operate"], until=80,
                      exclusive=False, revocable=True, price=11, deadline=70)
            catalogue = [self.asset]
            view = omega_graph.portfolio(self.chain, catalogue, "worker", artifact_root=root, contracts=[1])
            asset = view["assets"][0]
            self.assertEqual((asset["contract"], asset["qualification"], asset["quote"]["amount"]),
                             ("1", "exact-settled-job", "11"))
            self.assertIsNone(asset["resolved"])
            self.assertEqual(omega_graph.portfolio(self.chain, catalogue, "worker", contracts=[2])["assets"], [])
            self.assertEqual(omega_graph.portfolio(self.chain, catalogue, "worker", after=1)["assets"], [])
            proof = omega_assets.prove(self.chain, 1, self.document)
            pins = {"chain_id": self.chain.chain_id, "height": self.chain.height,
                    "tip": self.chain.tip, "root": self.chain.state_commitment()}
            self.assertEqual(omega_assets.verify(proof, genesis=self.chain.genesis, pins=pins)["id"], asset["identity"])
            quote = omega_graph.enrolled_asset(self.chain, catalogue, "worker", 1)["principal"]["paid_quote"]
            self.assertEqual(asset["quote"]["commitment"], omega_graph.quote_commitment(quote))
            self.send("worker", "buy-licence", quote=quote)
            fresh = omega_graph.portfolio(self.chain, catalogue, "worker", artifact_root=root)["assets"][0]
            self.assertEqual(fresh["licence"]["rights"], ["operate"])
            self.assertEqual(fresh["resolved"], [])
            self.assertIsNone(fresh["quote"])
            outside = {**self.document, "capabilities": ["unenrolled-instrument"]}
            self.certify(omega_assets.prepare(self.chain, "member", "register", 2, {"description": outside})["proposal"])
            mixed = [*catalogue, {"contract": 2, "description": outside}]
            full = omega_graph.discover(self.chain, mixed, "unenrolled-instrument", "member", artifact_root=root)
            self.assertEqual(full["asset_records"][0]["contract"], "2")
            scoped = omega_graph.discover(self.chain, mixed, "unenrolled-instrument", "member", artifact_root=root, contracts=[1])
            self.assertTrue(scoped["unobserved_goal"])
            self.assertEqual(scoped["asset_records"], [])

    def test_agent_builds_and_recovers_owner_scoped_licence_procurement(self):
        from sovereign_compute import agent, omega_commerce

        self.seed()
        self.send("member", "quote-licence", recipient="worker", rights=["operate"], until=80,
                  exclusive=False, revocable=True, price=11, deadline=70)
        active = omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["paid_quote"]
        approved = omega_assets.prepare(self.chain, "worker", "buy-licence", 1, {"quote": active})["proposal"]
        step = {"actor": "worker", "action": omega_commerce.BUY, "input": approved["payload"]["input"]}
        terms = {"objective": digest("test-agent", "procure exact route"), "owner": "worker", "principal": "reviewer",
                 "expires": 80, "funds": 11, "fees": approved["payload"]["fee"], "steps": [
                     {"id": "purchase", "after": [], "kind": "wallet", "parameters": step},
                 ]}
        drafted = agent.prepare(self.chain, terms)
        self.assertEqual(drafted["budget"]["planned_funds"], 11)
        for invalid in ({**terms, "funds": 10}, {**terms, "steps": [
                {"id": "purchase", "after": ["purchase"], "kind": "wallet", "parameters": step}]},
                {**terms, "steps": [{"id": "purchase", "after": [], "kind": "wallet",
                                       "parameters": {**step, "actor": "reviewer"}}]}):
            with self.assertRaises(ValueError):
                agent.prepare(self.chain, invalid)
        mandate = drafted["statement"]
        from cryptogenesis import ledger

        signatures = self.sign("worker", agent.message(mandate))
        with TemporaryDirectory() as directory, agent.Journal(Path(directory), self.chain.chain_id) as journal:
            identity = journal.enroll(self.chain, mandate, signatures)
            result = journal.advance(self.chain, identity)
            self.assertEqual(result["handoff"]["proposal"], approved)
            self.assertEqual(journal.advance(self.chain, identity), result)
            body = self.chain.transaction("compute", "worker", approved["payload"], valid_for=1)
            packet = ledger.envelope(body, self.sign("worker", ledger.tx_message(body)))
            block = self.chain.prepare_block([packet])
            self.chain.commit({"body": block, "certificate": {name: self.sign(name, ledger.block_message(block))
                                                              for name in self.validators[:3]}})
            self.assertEqual(journal.confirm(self.chain, identity, "purchase", packet)["status"], "complete")
            self.assertEqual(journal.advance(self.chain, identity)["status"], "complete")

    def test_paged_service_management_is_bound_to_root_and_enrolled_contracts(self):
        from sovereign_compute import omega_graph

        self.seed()
        for index in range(7):
            self.fund(self.schedule(f"window-{index}", start=50 + 10 * index, end=55 + 10 * index))
        scope = {"contracts": [1]}
        first = omega_graph.portfolio(self.chain, [self.asset], "worker", **scope)
        self.assertEqual(len(first["services"]), 12)
        self.assertIsNotNone(first["next_service"])
        anchor = {"expected_root": first["root"], "expected_catalogue": first["catalogue_commitment"]}
        second = omega_graph.portfolio(self.chain, [self.asset], "worker", **scope,
                                       service_after=first["next_service"], **anchor)
        self.assertEqual(len(second["services"]), 2)
        self.assertIsNone(second["next_service"])
        from sovereign_compute import omega_cli

        with TemporaryDirectory() as directory, redirect_stdout(StringIO()) as output:
            path = Path(directory)
            identity = first["services"][0]["id"]
            wallet.write_json(path / "pins.json", {})
            wallet.write_json(path / "intent.json", {"actor": "worker", "action": "cancel", "job": identity,
                              "contracts": [1], "root": first["root"]})
            with patch.object(omega_cli.proof_bundle, "load_history", return_value=self.chain):
                omega_cli.main(["prepare-usage", "--history", directory, "--pins", str(path / "pins.json"),
                                "--input", str(path / "intent.json")])
            self.assertIn('"action":"job_cancel"', output.getvalue())
        self.assertTrue({row["id"] for row in first["services"]}.isdisjoint(row["id"] for row in second["services"]))
        identity = next(row["id"] for row in first["services"] if "cancel" in row["actions"])
        with self.assertRaisesRegex(ValueError, "outside the enrolled"):
            omega_graph.prepare_management(self.chain, "worker", identity, "cancel", [2], first["root"])
        drafted = omega_graph.prepare_management(self.chain, "worker", identity, "cancel", [1], first["root"])
        self.certify(drafted["proposal"])
        with self.assertRaisesRegex(ValueError, "root changed"):
            omega_graph.prepare_management(self.chain, "worker", identity, "cancel", [1], first["root"])
        with self.assertRaisesRegex(ValueError, "changed during browsing"):
            omega_graph.portfolio(self.chain, [self.asset], "worker", **scope,
                                  service_after=first["next_service"], **anchor)
