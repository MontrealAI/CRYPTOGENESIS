from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

from cryptogenesis import custody, ledger, submission, wallet
from cryptogenesis.wallet_app import WalletApplication
from qualification.live_admission import TransferQueue
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import batch_campaign, native, native_sdk, omega_campaign, runtime


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Compute requires Linux and Wasmtime")
class ComputeFeeSponsorshipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, _, cls.keys, cls.genesis = batch_campaign.material()
        omega_campaign.policies(cls.genesis)
        cls.genesis["native_compute"]["fee_sponsorship"] = native.FEE_SPONSORSHIP
        cls.genesis["accounts"]["worker-0"]["balance"] = 0
        cls.module = runtime.compile_contract('(module '
            '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0) '
            '(func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))')

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.actor, self.payer = "worker-0", "sponsor-0"
        self.data = {"contract": 1, "module": self.module}

    def test_sponsored_zero_balance_wallet_and_nonce_conflicts_across_kinds(self):
        handoff = native_sdk.proposal(self.chain, self.actor, "deploy", self.data, fee_sponsor=self.payer)
        result = WalletApplication._review_compute(self.chain, self.actor, handoff)
        self.assertEqual(result["review"]["fee_sponsor"], self.payer)
        body = self.chain.transaction("compute", self.actor, handoff["payload"])
        signed = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[self.actor], ledger.tx_message(body)),
            proof=wallet.sign_message(self.crypto, self.keys[self.payer], ledger.fee_sponsor_message(body)))
        before = self.chain.state
        for proof in ({}, signed["signatures"]):
            with self.assertRaises(ValueError):
                self.chain.prepare_block([{**signed, "proof": proof}])
        altered = deepcopy(signed)
        altered["body"]["payload"]["input"]["contract"] = 2
        altered["signatures"] = wallet.sign_message(self.crypto, self.keys[self.actor], ledger.tx_message(altered["body"]))
        with self.assertRaises(ValueError):
            self.chain.prepare_block([altered])
        self.assertEqual(self.chain.state, before)
        own = self.chain.transaction("transfer", self.payer, {"to": self.actor, "amount": 1})
        competing = ledger.envelope(own, wallet.sign_message(self.crypto, self.keys[self.payer], ledger.tx_message(own)))
        with TemporaryDirectory() as tmp:
            pool = submission.TransactionPool(Path(tmp) / "public", self.chain.chain_id)
            peer = TransferQueue(Path(tmp) / "peer.sqlite", self.chain, governed=True)
            self.addCleanup(peer.close)
            pool.submit(competing, self.chain)
            peer.admit(self.chain, signed)
            with self.assertRaises(submission.ConflictingNonce):
                pool.submit(signed, self.chain)
            with self.assertRaisesRegex(ValueError, "already occupies"):
                peer.admit(self.chain, competing)
        ordinary = self.chain.transaction("compute", self.actor, {"action": "deploy", "input": self.data})
        with self.assertRaisesRegex(ValueError, "insufficient native balance"):
            native_sdk.simulate(self.chain, ordinary)
        with self.assertRaisesRegex(ValueError, "explicit fee sponsorship"):
            custody._transaction_message(body, "proof")

    def test_separate_opt_in_and_exact_principal_review(self):
        config = deepcopy(self.genesis)
        del config["native_compute"]["fee_sponsorship"]
        config["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        legacy = StandardNativeLedger(config, self.crypto)
        with self.assertRaisesRegex(ValueError, "invalid Compute payload"):
            native_sdk.proposal(legacy, self.actor, "deploy", self.data, fee_sponsor=self.payer)
        with self.assertRaises(ValueError):
            native.validate_config({**self.genesis["native_compute"], "profile": native.FINANCIAL_PROFILE})
        job = {"job": "demo", "worker": "worker-0", "reviewer": "reviewer-0", "arbiter": "arbiter",
               "amount": 10, "expires": 10, "spec": batch_campaign.SPEC}
        handoff = native_sdk.proposal(self.chain, "worker-1", "job_commission", job, fee_sponsor=self.payer)
        review = WalletApplication._review_compute(self.chain, "worker-1", handoff)["review"]
        self.assertEqual((review["total"], review["amount"], review["fee"]), ("10", "10", "3"))
        self.assertEqual(review["fee_sponsor"], self.payer)
