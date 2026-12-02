from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import ledger, wallet_sdk
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import agent, assets, native, native_sdk, omega_assets, omega_commerce, omega_graph
from tests import test_omega_assets


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux Compute worker is required")
class LotSettlementTests(unittest.TestCase):
    amount = 9_007_199_254_740_993

    @classmethod
    def setUpClass(cls):
        fixture = test_omega_assets.OmegaAssetsTest
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"]["omega_commerce"] = omega_commerce.LOT_PROFILE

    sign = test_omega_assets.OmegaAssetsTest.sign
    send = test_omega_assets.OmegaAssetsTest.send
    register = test_omega_assets.OmegaAssetsTest.register

    def setUp(self):
        test_omega_assets.OmegaAssetsTest.setUp(self)
        self.history = []
        self.register()
        self.certify(assets.prepare(self.chain, "member", "deploy", 2))
        self.certify(assets.prepare(self.chain, "member", "define", 2, asset=7, other=1, amount=self.amount))
        self.certify(assets.prepare(self.chain, "member", "mint", 2, asset=7, other="worker", amount=self.amount))

    def certify(self, proposal):
        actor = proposal["actor"]
        body = self.chain.transaction("compute", actor, proposal["payload"], valid_for=1)
        packet = ledger.envelope(body, self.sign(actor, ledger.tx_message(body)))
        block = self.chain.prepare_block([packet])
        certified = {"body": block, "certificate": {v: self.sign(v, ledger.block_message(block))
                                                     for v in self.validators[:3]}}
        self.chain.commit(certified)
        self.history.append(certified)
        return packet

    def offer(self, **overrides):
        self.send("member", "quote-licence", **{"recipient": "worker", "rights": ["operate"], "until": 30,
                  "exclusive": False, "revocable": True, "price": self.amount, "deadline": 25,
                  "payment_contract": 2, "payment_lot": 7, **overrides})
        return omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["paid_quote"]

    def test_signed_lot_purchase_native_fee_exact_review_proof_and_replay(self):
        quote = self.offer()
        catalogue = [{"contract": 1, "description": self.document}]
        display = omega_graph.portfolio(self.chain, catalogue, "worker")["assets"][0]["quote"]
        self.assertEqual((display["amount"], display["payment_contract"], display["payment_lot"]),
                         (str(self.amount), "2", "7"))
        native_before = {who: entry["balance"] for who, entry in self.chain.state["accounts"].items()}
        purchase = omega_assets.prepare(self.chain, "worker", "buy-licence", 1, {"quote": quote})["proposal"]
        with TemporaryDirectory() as root:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(Path(root) / "keys"))
            view = app.omega_asset({"account": "worker", "action": "inspect", "contract": "1",
                                    "parameters": {"description": canonical(self.document).decode()}})["asset"]
            shown = app.omega_asset({"account": "worker", "action": "buy-licence", "contract": "1",
                                     "parameters": {"quote": view["principal"]["paid_quote"]}})["review"]
            self.assertEqual((shown["omega_payment_asset"], shown["payment_contract"], shown["payment_lot"],
                              shown["omega_price"], shown["fee"]), ("lot", "2", "7", str(self.amount), str(purchase["payload"]["fee"])))
        packet = self.certify(purchase)
        after = {who: entry["balance"] for who, entry in self.chain.state["accounts"].items()}
        self.assertEqual(sum(after.values()), sum(native_before.values()))
        self.assertEqual(after["worker"], native_before["worker"] - purchase["payload"]["fee"])
        self.assertEqual(after["member"], native_before["member"])
        self.assertEqual(assets.inspect(self.chain, 2, 7, "member")["balance"], str(self.amount))
        self.assertEqual(assets.inspect(self.chain, 2, 7, "worker")["balance"], "0")
        self.assertTrue(omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["can_operate"])
        result = omega_commerce.purchase_receipt(self.chain, packet)["settlement"]
        self.assertEqual((result["paid_application_units"], result["fee_asset"]), (self.amount, "native"))
        self.assertNotIn("paid_test_units", result)
        with self.assertRaisesRegex(ValueError, "no longer open"):
            self.send("worker", "buy-licence", quote=quote)
        restored = StandardNativeLedger(self.genesis, self.crypto)
        for certified in self.history:
            restored.commit(certified)
        self.assertEqual(restored.state_commitment(), self.chain.state_commitment())
        native.validate_snapshot(restored, restored.state, restored.height)

    def test_agent_mandate_scopes_fungible_spend_independently_of_native_fees(self):
        quote = self.offer()
        purchase = omega_assets.prepare(self.chain, "worker", "buy-licence", 1, {"quote": quote})["proposal"]
        step = {"id": "licence", "after": [], "kind": "wallet", "parameters": {
            "actor": "worker", "action": omega_commerce.BUY, "input": purchase["payload"]["input"]}}
        request = {"owner": "worker", "principal": "reviewer", "objective": digest("purpose", "operate instrument"),
                   "expires": 20, "steps": [step], "fees": purchase["payload"]["fee"], "funds": 0}
        with self.assertRaisesRegex(ValueError, "no spending ceiling"):
            agent.prepare(self.chain, {**request, "funds": self.amount})
        limit = {"payment_contract": 2, "payment_lot": 7, "maximum": self.amount}
        with self.assertRaisesRegex(ValueError, "no spending ceiling"):
            agent.prepare(self.chain, {**request, "asset_limits": [{**limit, "payment_lot": 6}]})
        with self.assertRaisesRegex(ValueError, "asset ceiling"):
            agent.prepare(self.chain, {**request, "asset_limits": [{**limit, "maximum": self.amount - 1}]})
        with self.assertRaisesRegex(ValueError, "asset ceiling"):
            agent.prepare(self.chain, {**request, "asset_limits": [limit], "steps": [step, {**step, "id": "second"}]})
        with self.assertRaisesRegex(ValueError, "fee budget"):
            agent.prepare(self.chain, {**request, "asset_limits": [limit], "fees": request["fees"] - 1})
        mandate = agent.prepare(self.chain, {**request, "asset_limits": [limit]})["statement"]
        displayed = wallet_sdk.inspect_agent(self.chain, mandate)
        self.assertEqual(displayed["budget"]["asset_limits"][0]["planned"], str(self.amount))
        self.assertEqual(displayed["budget"]["planned_funds"], "0")
        with TemporaryDirectory() as folder, agent.Journal(Path(folder) / "agent", self.chain.chain_id) as journal:
            mission = journal.enroll(self.chain, mandate, self.sign("worker", agent.message(mandate)))
            offered = journal.next(self.chain, mission)
            self.assertEqual(offered["handoff"]["proposal"]["payload"], purchase["payload"])
            journal.revoke(self.chain, mission, self.sign("worker", agent.revoke_message(self.chain.chain_id, mission)))
            with self.assertRaisesRegex(ValueError, "revoked"):
                journal.next(self.chain, mission)

    def test_zero_native_buyer_uses_dedicated_wallet_and_cosigned_network_fee(self):
        self.genesis = deepcopy(self.genesis)
        self.genesis["accounts"]["worker"]["balance"] = 0
        self.genesis["native_compute"]["fee_sponsorship"] = native.FEE_SPONSORSHIP
        self.setUp()
        quote = self.offer()
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(Path(directory) / "keys"))
            intent = {"account": "worker", "action": "buy-licence", "contract": "1",
                      "parameters": {"quote": {key: str(value) for key, value in quote.items()}}}
            with self.assertRaisesRegex(ValueError, "insufficient native balance"):
                app.omega_asset(intent)
            reviewed = app.omega_asset({**intent, "fee_sponsor": "reviewer"})
            body = loads(reviewed["request"])["transaction"]
            actor_proof = self.sign("worker", ledger.tx_message(body))
            with self.assertRaises(ValueError):
                self.chain.prepare_block([ledger.envelope(body, actor_proof)])
            packet = ledger.envelope(body, actor_proof, proof=self.sign("reviewer", ledger.fee_sponsor_message(body)))
            block = self.chain.prepare_block([packet])
            self.chain.commit({"body": block, "certificate": {who: self.sign(who, ledger.block_message(block))
                                                              for who in self.validators[:3]}})
        receipt = omega_commerce.purchase_receipt(self.chain, packet)["settlement"]
        self.assertEqual((reviewed["review"]["fee_sponsor"], receipt["fee_sponsor"]), ("reviewer", "reviewer"))
        self.assertEqual(self.chain.state["accounts"]["worker"]["balance"], 0)
        self.assertEqual(receipt["paid_application_units"], self.amount)

    def test_second_leg_revert_preserves_quote_rights_and_balances(self):
        quote = self.offer()
        purchase = omega_assets.prepare(self.chain, "worker", "buy-licence", 1, {"quote": quote})["proposal"]
        self.certify(assets.prepare(self.chain, "worker", "transfer", 2, asset=7, other="reviewer", amount=1))
        prior = self.chain.state
        packet = self.certify(purchase)
        result = omega_commerce.purchase_receipt(self.chain, packet)["settlement"]
        self.assertEqual((result["status"], result["paid_application_units"]), ("reverted", 0))
        self.assertEqual(self.chain.state["compute"]["contracts"], prior["compute"]["contracts"])
        self.assertEqual(self.chain.state["accounts"]["worker"]["balance"],
                         prior["accounts"]["worker"]["balance"] - purchase["payload"]["fee"])

    def test_payment_pins_and_terms_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "defined fungible"):
            self.offer(payment_lot=8)
        self.certify(assets.prepare(self.chain, "member", "define", 2, asset=9, other=2, amount=1))
        with self.assertRaisesRegex(ValueError, "defined fungible"):
            self.offer(payment_lot=9)
        quote = self.offer()
        with self.assertRaisesRegex(ValueError, "price or licence terms"):
            self.send("worker", "buy-licence", quote={key: val for key, val in quote.items() if key not in omega_commerce.PAYMENT})
        self.certify(native_sdk.proposal(self.chain, "member", "upgrade", {
            "contract": 2, "code": assets.CODE, "epoch": 1, "module": assets.module(), "migration": None, "dependencies": {}}))
        with self.assertRaisesRegex(ValueError, "code and epoch"):
            self.send("worker", "buy-licence", quote=quote)
        self.send("member", "cancel-quote", recipient="worker")
        self.assertIsNone(omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["paid_quote"])
        native.validate_snapshot(self.chain, self.chain.state, self.chain.height)

    def test_old_genesis_refuses_asset_terms_and_financial_profile_needs_separate_admission(self):
        proposal = self.offer()
        inputs = {"contract": 1, "code": self.chain.state["compute"]["contracts"]["1"]["code"], "epoch": 1,
                  "buyer": self.chain.state["accounts"]["worker"]["compute_id"], **proposal}
        config = {**self.genesis["native_compute"], "omega_commerce": omega_commerce.PROFILE}
        with self.assertRaisesRegex(ValueError, "disabled"):
            native.required_fee(config, {"action": omega_commerce.BUY, "input": inputs})
        with self.assertRaisesRegex(ValueError, "separate financial admission"):
            native.initialize({}, {**self.genesis["native_compute"], "profile": native.COMMERCE_PROFILE})
