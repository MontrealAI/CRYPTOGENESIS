from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis import ledger, state_pages, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_app import WalletApplication
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import assets, handoff, isolated_vm, native, native_jobs, native_sdk, proof_bundle
from tests import test_compute_v2


@unittest.skipUnless(find_spec("wasmtime") and sys.platform == "linux", "the isolated Linux engine is unavailable")
class EconomicGenesisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_compute_v2.ComputeBatchTests
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"]["profile"] = native.ECONOMY_PROFILE
        cls.genesis["accounts"]["member"]["balance"] = 2**53 + 1000
        cls.terms = fixture.commission

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.steps = [{**self.terms, "job": "analysis", "amount": 20, "expires": 20},
                      {**self.terms, "job": "deliver", "amount": 30, "expires": 30}]
        self.spec = self.terms["spec"]

    def prepare(self, actor, act, values):
        return self.chain.transaction("compute", actor, {"action": act, "input": values})

    def certified(self, actor, act, values):
        body = self.prepare(actor, act, values)
        envelope = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[actor], ledger.tx_message(body)))
        self.commit(envelope)

    def commit(self, envelope):
        block = self.chain.prepare_block([envelope])
        votes = {actor: wallet.sign_message(self.crypto, self.keys[actor], ledger.block_message(block))
                 for actor in self.validators[:3]}
        self.chain.commit({"body": block, "certificate": votes})

    def test_milestones_freeze_order_and_release_exact_amount(self):
        self.certified("member", native_jobs.BUNDLE_ACTION, {"steps": self.steps})
        self.assertEqual(native.locked_supply(self.chain.state), 50)
        self.assertEqual(self.chain.state["accounts"]["collector"]["balance"], 10_004)
        worker_before = self.chain.state["accounts"]["worker"]["balance"]
        for index, step in enumerate(self.steps):
            data = {"job": step["job"], "spec": self.spec, "evidence": digest("artifact-fixture", index)}
            if index == 0:
                with self.assertRaises(ValueError):
                    self.certified("worker", "job_submit", {**data, "job": "deliver"})
            self.certified("worker", "job_submit", data)
            verdict = {**data, "verdict": digest("local-fixture-verdict", index)}
            self.certified("reviewer", "job_review", {**verdict, "approve": True})
            self.certified("member", "job_accept", verdict)
            self.certified("member", "job_settle", {"job": step["job"]})
        self.assertEqual(native.locked_supply(self.chain.state), 0)
        self.assertEqual(self.chain.state["accounts"]["worker"]["balance"], worker_before + 46)
        with self.assertRaises(ValueError):
            self.certified("member", "job_settle", {"job": "deliver"})
        native.validate_snapshot(self.chain, self.chain.state, self.chain.height)
        tampered = self.chain.state
        del tampered["compute"]["jobs"]["analysis"]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            native.validate_snapshot(self.chain, tampered, self.chain.height)

    def test_incomplete_commission_and_prerequisite_refund(self):
        with self.assertRaises(ValueError):
            self.certified("member", native_jobs.BUNDLE_ACTION, {"steps": [
                self.steps[0], {**self.steps[1], "reviewer": "member"}]})
        self.assertEqual(self.chain.height, 0)
        self.assertEqual(self.chain.state["compute"]["jobs"], {})
        self.certified("member", native_jobs.BUNDLE_ACTION, {"steps": self.steps})
        self.certified("worker", "job_cancel", {"job": "analysis"})
        self.certified("member", "job_refund", {"job": "deliver"})
        self.assertEqual(self.chain.state["compute"]["jobs"]["deliver"]["reason"], "prerequisite-refunded")
        self.assertEqual(native.locked_supply(self.chain.state), 0)
        with self.assertRaises(ValueError):
            self.certified("member", "job_refund", {"job": "deliver"})

    def test_isolated_worker_denials_and_operational_abstention(self):
        self.assertEqual(isolated_vm.probe(), {"filesystem": "denied", "network": "denied"})
        proposal = assets.prepare(self.chain, "member", "deploy", 1)
        self.certified(proposal["actor"], "deploy", proposal["payload"]["input"])
        input_ = {"contract": 1, "epoch": 1, "code": assets.CODE, "value": 0, "dependencies": {},
                  "call": {"operation": 1, "args": [1, 1, 100], "fuel": assets.FUEL}}
        root = self.chain.state_commitment()
        with patch.object(isolated_vm, "execute", side_effect=isolated_vm.WorkerUnavailable("qualification interruption")):
            with self.assertRaises(isolated_vm.WorkerUnavailable):
                self.certified("member", "invoke", input_)
        self.assertEqual(self.chain.state_commitment(), root)
        self.certified("member", "invoke", input_)
        observed = native.query(self.chain, 1, assets.CODE, 1, 3, [1, 0, 0])
        self.assertEqual(observed["result"], 100)

    def test_bundle_authenticates_selection_without_duplicate_pages(self):
        self.certified("member", native_jobs.BUNDLE_ACTION, {"steps": self.steps})
        wanted = [["jobs", "analysis"], ["jobs", "deliver"]]
        proof = proof_bundle.create(self.chain, wanted)
        self.assertEqual(len(proof["witnesses"]), 1)
        verified = proof_bundle.verify(proof, self.chain.state_commitment(), wanted)
        self.assertEqual([item["value"]["escrow"] for item in verified], [20, 30])
        with self.assertRaises(ValueError):
            proof_bundle.verify(proof, digest("wrong", "root"), wanted)
        changed = deepcopy(proof)
        changed["witnesses"][0]["page"][0][1]["escrow"] += 1
        with self.assertRaises(ValueError):
            proof_bundle.verify(changed, self.chain.state_commitment(), wanted)
        with self.assertRaises(ValueError):
            proof_bundle.verify(proof, self.chain.state_commitment(), [wanted[0]])

    def test_inbox_keeps_exact_amount_and_revalidates_the_certified_head(self):
        self.steps[0]["amount"] = 2**53 + 1
        value = native_sdk.proposal(self.chain, "member", native_jobs.BUNDLE_ACTION, {"steps": self.steps})
        preview = native_sdk.simulate(self.chain, self.prepare("member", native_jobs.BUNDLE_ACTION, {"steps": self.steps}))
        doc = {"authority": "unsigned-only", "proposal": value, "simulation": preview}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with handoff.Inbox(path / "inbox") as inbox:
                delivery = {"schema": handoff.TRANSPORT, "document": canonical(doc).decode("ascii")}
                identity = inbox.deliver(delivery)
                self.assertEqual(identity, inbox.deliver(doc))
                with self.assertRaises(ValueError):
                    inbox.deliver({**doc, "signature": "unexpected"})
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(path / "vault"),
                                    proposal_inbox=path / "inbox")
            self.assertEqual(app.list_handoffs({"account": "worker"}), {"proposals": []})
            items = app.list_handoffs({"account": "member"})["proposals"]
            self.assertEqual(len(items), 1)
            review = app.review_handoff({"account": "member", "id": identity})
            self.assertEqual(review["review"]["amount"], str(2**53 + 31))
            with self.assertRaises(ValueError):
                app.review_handoff({"account": "worker", "id": identity})
            self.certified("member", native_jobs.BUNDLE_ACTION, {"steps": self.steps})
            with self.assertRaises(ValueError):
                app.review_handoff({"account": "member", "id": identity})
            self.assertEqual(app.list_handoffs({"account": "member"}), {"proposals": []})
