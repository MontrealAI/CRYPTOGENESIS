"""Verify wallet-facing Job discovery, role checks and exact settlement."""

from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import ledger, wallet_sdk
from cryptogenesis.codec import digest, loads
from cryptogenesis.wallet_app import WalletApplication
from sovereign_compute import native_sdk
from tests import test_productive_completion


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Compute requires Linux and Wasmtime")
class JobWorkspaceTests(unittest.TestCase):
    def test_certified_wallet_job_can_resolve_a_dispute_without_changing_terms(self):
        context = test_productive_completion.ProductiveCompletionTests(
            "test_scoped_wallet_binds_supplier_to_funded_order_and_durable_delivery"
        )
        type(context).setUpClass()
        context.setUp()
        job = context.job
        identity = job["job"]
        accounts = {"sponsor": "member", **{role: job[role] for role in ("worker", "reviewer", "arbiter")}}
        evidence = digest("test", "reviewable delivered work")
        initial_review = digest("test", "reviewer rejection")
        revision = digest("test", "independent adjudication")
        dispute = digest("test", "challenge against the exact rejection")
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: context.chain), wallet_sdk.Vault(Path(directory) / "wallet"))

            def current(role):
                return app.jobs({"account": accounts[role], "after": "", "root": None})

            def include(prepared, role):
                actor, tx = accounts[role], loads(prepared["request"])["transaction"]
                self.assertEqual(tx["actor"], actor)
                context.fixture.include(ledger.envelope(tx, context.sign(actor, ledger.tx_message(tx))))

            def prepare(role, operation, decision=None):
                page = current(role)
                self.assertIn(operation, page["jobs"][0]["actions"])
                return app.job_action({"account": accounts[role], "job": identity, "root": page["root"],
                                       "action": operation, "decision": decision or {}})

            reviewed = app.job_commission({"account": "member", "terms": {key: job[key] for key in
                                         ("job", "worker", "reviewer", "arbiter", "spec")} |
                                         {"display_amount": str(job["amount"]), "expires": str(job["expires"])}})
            self.assertEqual(reviewed["review"]["work_spec"], job["spec"])
            self.assertEqual(reviewed["review"]["work_reviewer"], accounts["reviewer"])
            self.assertFalse(current("sponsor")["jobs"])
            include(reviewed, "sponsor")

            opened = current("worker")
            self.assertEqual(opened["jobs"][0]["roles"], ["worker"])
            self.assertNotIn("review", opened["jobs"][0]["actions"])
            with self.assertRaisesRegex(ValueError, "declines|verdict"):
                app.job_action({"account": accounts["worker"], "job": identity, "root": opened["root"],
                                "action": "review", "decision": {"approve": True, "verdict": initial_review}})
            include(prepare("worker", "submit", {"evidence": evidence}), "worker")
            with self.assertRaisesRegex(ValueError, "changed"):
                app.jobs({"account": accounts["worker"], "after": identity, "root": opened["root"]})

            include(prepare("reviewer", "review", {"approve": False, "verdict": initial_review}), "reviewer")
            include(prepare("sponsor", "dispute", {"challenge": dispute}), "sponsor")
            include(prepare("arbiter", "review", {"approve": True, "verdict": revision}), "arbiter")
            include(prepare("sponsor", "accept"), "sponsor")
            settlement = prepare("worker", "settle")
            self.assertEqual(settlement["review"]["work_paid"], str(job["amount"]))
            include(settlement, "worker")
            final = current("worker")
            self.assertEqual(final["jobs"][0]["phase"], "settled")
            self.assertEqual(final["jobs"][0]["actions"], [])
            saved = loads(app.job_proof({"account": accounts["worker"], "job": identity, "root": final["root"]})["document"])
            entry = native_sdk.verify_record_proof(saved["proof"], final["root"], "jobs", identity)
            self.assertEqual((entry["spec"], entry["evidence"], entry["verdict"], entry["challenge"]),
                             (job["spec"], evidence, revision, dispute))
