"""Exact supplier, wallet and financial Compute authorization controls."""

from base64 import b64encode
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import backup, financial_gate, ledger, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_app import WalletApplication
from qualification import compute_admission, compute_commissioning, production_profile
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, native, service_order
from tests import test_completion_profile


@unittest.skipUnless(find_spec("wasmtime") and sys.platform == "linux", "strict Compute requires Linux and Wasmtime")
class ProductiveCompletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_completion_profile.SovereignCompletionTests
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators, cls.genesis = fixture.crypto, fixture.keys, fixture.validators, fixture.genesis
        cls.job = fixture.job

    def setUp(self):
        self.fixture = SealingFixture(StandardNativeLedger(self.genesis, self.crypto), self.validators, self.keys)

    @property
    def chain(self):
        return self.fixture.ledger

    def sign(self, name, message):
        return wallet.sign_message(self.crypto, self.keys[name], message)

    def include(self, actor, action, inputs):
        body = self.chain.transaction("compute", actor, {"action": action, "input": inputs}, valid_for=1)
        self.fixture.include(ledger.envelope(body, self.sign(actor, ledger.tx_message(body))))

    def test_scoped_wallet_binds_supplier_to_funded_order_and_durable_delivery(self):
        job = self.job
        inputs = {"measurements": [22, 41]}
        offer = {"schema": service_order.OFFER, "chain": self.chain.chain_id, "job": job["job"],
                 "buyer": "member", "provider": job["worker"], "service": "reconcile", "spec": job["spec"],
                 "expires": 19, "amount": job["amount"], "input_commitment": digest("sovereign-service-input-v1", inputs)}
        quote = {"offer": offer, "signatures": self.sign(job["worker"], service_order.message("offer-v1", offer))}
        planned = {"owner": "member", "principal": job["reviewer"], "expires": 17,
                   "objective": digest("mission", "reconcile"), "funds": job["amount"], "fees": 0,
                   "steps": [{"id": "purchase", "after": [], "kind": "service", "parameters": {"quote": quote, "input": inputs}}]}
        with self.assertRaisesRegex(ValueError, "budget"):
            agent.prepare(self.chain, {**planned, "funds": 1})
        with self.assertRaisesRegex(ValueError, "differs from the signed supplier"):
            agent.prepare(self.chain, {**planned, "steps": [
                {**planned["steps"][0], "parameters": {"quote": quote, "input": {"measurements": [10]}}}]})
        proposed = agent.prepare(self.chain, planned)
        self.assertEqual(proposed["statement"]["schema"], agent.SERVICE_SCHEMA)
        raw = canonical(proposed).decode("ascii")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            vault = wallet_sdk.Vault(root / "wallet")
            password = "disposable qualification wallet"
            sealed = backup._seal(canonical(wallet.wallet_document(self.keys["member"])), password)
            vault.restore("test-vault", sealed, password)
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), vault, agent_store=root / "agent")
            review = app.review_agent({"account": "member", "mandate": raw})
            request = {"account": "member", "mandate": review["statement"], "approval": review["approval"],
                       "vault": "test-vault", "password": b64encode(password.encode()).decode("ascii")}
            self.include("member", "job_commission", job)
            with self.assertRaisesRegex(ValueError, "certified head"):
                app.authorize_agent(request)
            renewed = app.review_agent({"account": "member", "mandate": raw})
            mission = app.authorize_agent({**request, "approval": renewed["approval"]})["mission"]
            calls = []

            def operation(service, payload):
                calls.append(service)
                return {"sum": sum(payload["measurements"])}

            with agent.Journal(root / "agent", self.chain.chain_id) as journal:
                order = journal.next(self.chain, mission)
                self.assertEqual(order["status"], "external-ready")
                with service_order.Supplier(root / "supplier") as supplier:
                    delivery = supplier.fulfill(self.chain, order["order"], job["worker"], operation,
                                                lambda data: self.sign(job["worker"], data))
                with self.assertRaisesRegex(ValueError, "different evidence"):
                    journal.deliver(self.chain, mission, "purchase", {**delivery, "result": {"sum": 0}})

            with agent.Journal(root / "agent", self.chain.chain_id) as journal, service_order.Supplier(root / "supplier") as supplier:
                result = journal.advance(self.chain, mission, supplier=lambda who, item: supplier.fulfill(
                    self.chain, item, who, operation, lambda data: self.sign(who, data)))
                saved = journal.delivery(self.chain, mission, "purchase")
                self.assertEqual(result["status"], "complete")
                self.assertEqual(saved["receipt"]["result"], {"sum": 63})
                self.assertEqual(journal.deliver(self.chain, mission, "purchase", delivery), saved)
            self.assertEqual(calls, ["reconcile"])
            self.assertEqual(self.chain.state["compute"]["jobs"][job["job"]]["status"], "open")
            self.assertEqual(self.chain.state["compute"]["jobs"][job["job"]]["escrow"], job["amount"])
            with self.assertRaisesRegex(ValueError, "exact HTTPS"):
                service_order.transport({job["worker"]: "http://example.test/fulfill"})

    def test_financial_core_requires_destined_review_metering_and_separate_activation(self):
        job = self.job
        fields = '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0)' \
                 ' (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1)'
        from sovereign_compute.runtime import compile_contract

        module = compile_contract(f"(module {fields})")
        self.include("member", "deploy", {"contract": 1, "module": module})
        record = self.chain.state["compute"]["contracts"]["1"]
        self.include("member", "invoke", {"contract": 1, "code": record["code"], "epoch": 1,
                     "dependencies": {}, "value": 0, "call": {"operation": 1, "args": [0,0,0], "fuel": 20}})
        self.include("member", "job_commission", job)
        evidence = {key: job[key] for key in ("job", "spec")} | {"evidence": digest("fixture", "delivery")}
        self.include(job["worker"], "job_submit", evidence)
        verdict = {**evidence, "verdict": digest("fixture", "review")}
        self.include(job["reviewer"], "job_review", {**verdict, "approve": True})
        self.include("member", "job_accept", verdict)
        self.include(job["worker"], "job_settle", {"job": job["job"]})
        reviewers = {role: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for role in production_profile.ROLES["execution"]}
        activation = {f"test-activation-{i}": wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
        review_policy = {"schema": production_profile.POLICY, "scope": "execution",
                         "reviewers": {role: ledger.make_policy(key.values()) for role,key in reviewers.items()}}
        activation_policy = {"schema": financial_gate.POLICY,
                             "authorities": {role: ledger.make_policy(key.values()) for role,key in activation.items()}}
        destination = {**self.genesis, "native_asset": {"symbol": "LAB", "decimals": 0},
                       "compute_admission": production_profile.reviewer_pin(review_policy),
                       "financial_authority": financial_gate.policy_pin(activation_policy),
                       "native_compute": {**self.genesis["native_compute"], "profile": native.FINANCIAL_PROFILE},
                       "validator_economics": {"share_bps": 1, "payees": dict(zip(self.validators,
                                               ["member", "worker", "reviewer", "arbiter"], strict=True))}}
        target = StandardNativeLedger(destination, self.crypto)
        release, topology = "1"*40, "2"*64
        pins = {"chain_id":self.chain.chain_id,"height":self.chain.height,"tip":self.chain.tip,
                "root":self.chain.state_commitment()}
        engine = compute_commissioning
        manifest = {"schema": engine.MANIFEST, "topology": digest("fixture", "topology"), "predecessor": None,
                    "financial_destination": {"chain": target.chain_id, "topology_sha256": topology},
                    "workload": {"minimum_accounts": 4, "minimum_blocks": 1, "maximum_p95_ms": 10,
                                 "maximum_peak_process_bytes": 1000,
                                 "minimum_ops_per_minute": {arm: 1 for arm in engine.OPERATIONS}}}
        context = digest("sovereign-strict-compute-commissioning-v1",
                         engine.campaign_context(self.chain, manifest, release=release))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "seals").mkdir()
            wallet.write_json(root / "genesis.json", self.genesis)
            for height, seal in enumerate(self.fixture.seals, 1):
                wallet.write_json(root / "seals" / f"{height:08}.json", seal)
            files = {label: str(root / label) for label in production_profile.FILES["execution"]}
            for label, path in files.items():
                Path(path).write_text("disposable commissioning control " + label)
            wallet.write_json(Path(files["metering"]), engine.resource_audit(root, pins), replace=True)
            actual = {"accounts": len(self.chain.state["accounts"]), "blocks": pins["height"],
                      "elapsed_ms": 1000, "p95_ms": 9, "peak_process_bytes": 999, "operations": {key: 1 for key in engine.OPERATIONS},
                      "tip": pins["tip"], "state_root": pins["root"], "restart_recovered": True}

            def dossier(operations):
                workload = {**actual, "operations": operations}
                report = {"schema": engine.PERFORMANCE, "context": context,
                          "platforms": {arch: workload for arch in engine.PLATFORMS}}
                wallet.write_json(Path(files["performance"]), report, replace=True)
                statement = {"schema": production_profile.SCHEMA, "scope": "execution", "component": native.STRICT_PROFILE,
                             "chain": pins["chain_id"], "release": release, "deployment": context, "issued_at": 5,
                             "valid_until": 20, "evidence": {label: production_profile.artifact_commitment(path)
                                                            for label, path in files.items()}}
                return {"statement": statement, "signatures": {role: wallet.sign_message(self.crypto, keys,
                        production_profile.signing_message(statement)) for role, keys in reviewers.items()}}

            request = {"history": str(root), "pins": pins, "manifest": manifest, "policy": review_policy,
                       "dossier": dossier(actual["operations"]), "files": files}
            options = {"release": release, "topology": topology, "at_unix": 10}
            reviewed = compute_admission.verify(target, request, **options)
            with self.assertRaisesRegex(ValueError, "another financial destination"):
                compute_admission.verify(target, request, **{**options, "topology": "3"*64})
            inflated = {**request, "dossier": dossier({**actual["operations"], "invocations": 10})}
            with self.assertRaisesRegex(ValueError, "exceeds authenticated"):
                compute_admission.verify(target, inflated, **options)

        statement = {"schema": financial_gate.APPROVAL, "chain_id": target.chain_id, "release": release,
                     "topology_sha256": topology, "issued_at": 5, "valid_until": 20,
                     "review_evidence": {key: digest("fixture",key) for key in ("operators","hardware","recovery","economics")}}
        statement["review_evidence"]["security"] = reviewed.evidence_id
        authorization = {"statement": statement, "approvals": {role: wallet.sign_message(
            self.crypto, keys, financial_gate.message(statement)) for role,keys in activation.items()}}
        options = {"release_sha": release, "topology_sha256": topology, "at_unix": 10}
        with self.assertRaisesRegex(ValueError, "separate exact authorities"):
            financial_gate.verify(target, activation_policy, authorization, **options)
        checked = financial_gate.verify(target, activation_policy, authorization, compute_review=reviewed, **options)
        self.assertEqual(checked.compute_review, reviewed.evidence_id)
        with self.assertRaisesRegex(ValueError, "distinct launch authorities"):
            StandardNativeLedger(self.genesis | {"native_compute": destination["native_compute"]}, self.crypto)
