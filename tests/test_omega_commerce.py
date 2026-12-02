from copy import deepcopy
from importlib.util import find_spec
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from pathlib import Path
import unittest

from cryptogenesis import wallet_sdk
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_app import WalletApplication
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native, native_sdk, omega_assets, omega_commerce
from tests import test_omega_assets


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux worker is required")
class OmegaCommerceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_omega_assets.OmegaAssetsTest
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"]["omega_commerce"] = omega_commerce.PROFILE

    setUp = test_omega_assets.OmegaAssetsTest.setUp
    certify = test_omega_assets.OmegaAssetsTest.certify
    sign = test_omega_assets.OmegaAssetsTest.sign
    send = test_omega_assets.OmegaAssetsTest.send
    register = test_omega_assets.OmegaAssetsTest.register

    def quote(self, *, price=517, deadline=14):
        self.send("member", "quote-licence", recipient="worker", rights=["operate"], until=20,
                  exclusive=False, revocable=True, price=price, deadline=deadline)
        return omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["paid_quote"]

    def balance(self, who):
        return self.chain.state["accounts"][who]["balance"]

    def test_certified_purchase_is_atomic_and_wallet_reviews_exact_native_integers(self):
        self.register()
        exact = self.quote()
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(Path(directory) / "private"))
            view = app.omega_asset({"account": "worker", "action": "inspect", "contract": "1",
                                    "parameters": {"description": canonical(self.document).decode()}})["asset"]
            consent = app.omega_asset({"account": "worker", "action": "buy-licence", "contract": "1",
                                       "parameters": {"quote": view["principal"]["paid_quote"]}})["review"]
            self.assertEqual(consent["omega_price"], "517")
            self.assertEqual(consent["omega_from"], "member")
            self.assertEqual(consent["omega_rights"], ["operate"])
        seller_before, buyer_before = self.balance("member"), self.balance("worker")
        self.assertFalse(omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["can_operate"])
        payload = omega_assets.prepare(self.chain, "worker", "buy-licence", 1, {"quote": exact})["proposal"]["payload"]
        self.send("worker", "buy-licence", quote=exact)
        self.assertEqual(self.balance("member"), seller_before + 517)
        self.assertEqual(self.balance("worker"), buyer_before - 517 - payload["fee"])
        view = omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]
        self.assertTrue(view["can_operate"])
        self.assertIsNone(view["paid_quote"])
        native.validate_snapshot(self.chain, self.chain.state, self.chain.height)
        with self.assertRaisesRegex(ValueError, "no longer open"):
            self.send("worker", "buy-licence", quote=exact)

    def test_mismatched_price_free_acceptance_and_previous_owner_quote_fail(self):
        self.register()
        exact = self.quote()
        with self.assertRaisesRegex(ValueError, "signed price"):
            self.send("worker", "buy-licence", quote={**exact, "amount": 1})
        with self.assertRaisesRegex(ValueError, "refuses"):
            self.send("worker", "accept-licence", exact_terms=exact["terms"])
        self.send("member", "offer-transfer", recipient="reviewer")
        self.send("reviewer", "acquire")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.send("worker", "buy-licence", quote=exact)
        self.assertFalse(omega_assets.inspect(self.chain, 1, self.document, account="worker")["principal"]["can_operate"])

    def test_sealed_worker_failure_discards_staged_quote_and_payment(self):
        self.register()
        test_omega_assets.OmegaAssetsTest.licence(self, expires=19)
        exact = self.quote()
        seller_before, buyer_before = self.balance("member"), self.balance("worker")
        asset = self.chain.state["compute"]["contracts"]["1"]
        details = {"contract": 1, "code": asset["code"], "epoch": 1,
                   "buyer": self.chain.state["accounts"]["worker"]["compute_id"], **exact}
        packet = native_sdk.proposal(self.chain, "worker", omega_commerce.BUY, details)
        self.certify(packet)
        self.assertEqual(self.balance("member"), seller_before)
        self.assertEqual(self.balance("worker"), buyer_before - packet["payload"]["fee"])
        self.assertEqual(self.chain.state["compute"]["contracts"]["1"]["words"], asset["words"])
        receipt = next(x for x in self.chain.state["compute"]["receipts"].values() if x["height"] == self.chain.height)
        self.assertEqual(receipt["status"], "reverted")

    def test_cancelled_quote_preserves_sequence_and_legacy_rejects_actions(self):
        self.register()
        exact = self.quote()
        self.send("member", "cancel-quote", recipient="worker")
        current = self.quote()
        self.assertEqual(current["sequence"], exact["sequence"] + 1)
        with self.assertRaisesRegex(ValueError, "no longer open"):
            self.send("worker", "buy-licence", quote=exact)
        legacy = deepcopy(self.genesis)
        del legacy["native_compute"]["omega_commerce"]
        self.chain = StandardNativeLedger(legacy, self.crypto)
        self.register()
        with self.assertRaisesRegex(ValueError, "disabled"):
            self.quote()

    def test_only_certified_reviewer_or_arbiter_may_invalidate_exact_claim(self):
        from cryptogenesis.codec import digest

        pin = digest("qualification", "bounded controlled test")
        claim = {"job": "paid-review", "spec": pin, "evidence": digest("experiment", "original docket")}
        terms = {"job": claim["job"], "spec": pin, "worker": "worker", "reviewer": "reviewer",
                 "arbiter": "arbiter", "amount": 10, "expires": 30}
        self.certify(native_sdk.proposal(self.chain, "member", "job_commission", terms))
        self.certify(native_sdk.proposal(self.chain, "worker", "job_submit", claim))
        verdict = {**claim, "verdict": digest("verdict", "accepted against the declared scope")}
        self.certify(native_sdk.proposal(self.chain, "reviewer", "job_review", {**verdict, "approve": True}))
        self.certify(native_sdk.proposal(self.chain, "member", "job_accept", verdict))
        self.certify(native_sdk.proposal(self.chain, "worker", "job_settle", {"job": claim["job"]}))
        self.document["qualification"] = claim
        self.register()
        self.assertEqual(omega_assets.inspect(self.chain, 1, self.document)["qualification"], "exact-settled-job")
        exact = self.quote()
        reason = digest("review", "preserved new adverse control")
        with self.assertRaisesRegex(ValueError, "reviewer or arbiter"):
            self.send("member", "invalidate-qualification", description=self.document, reason=reason)
        self.send("reviewer", "invalidate-qualification", description=self.document, reason=reason)
        proof = omega_assets.inspect(self.chain, 1, self.document, account="worker")
        self.assertEqual(proof["qualification"], "invalidated")
        self.assertIsNone(proof["principal"]["paid_quote"])
        self.assertEqual(proof["qualification_invalidated_at"], self.chain.height)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.send("worker", "buy-licence", quote=exact)
