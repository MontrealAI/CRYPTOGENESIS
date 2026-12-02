"""Exercise commerce admission, unsigned planning and certified mission recovery."""

from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import financial_gate, ledger, wallet
from cryptogenesis.codec import digest
from qualification import commerce_admission, compute_commissioning, production_profile
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, native, omega_assets, planning, supplier_cli
from tests import test_omega_native_usage, test_productive_completion


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Compute requires Linux and Wasmtime")
class CommerceCommissioningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.usage_class = test_omega_native_usage.OmegaNativeUsageTests
        cls.usage_class.setUpClass()
        cls.crypto = cls.usage_class.crypto

    def test_separate_commerce_replay_and_owner_gate(self):
        usage = self.usage_class("test_unused_cancellation_and_expiry_restore_escrow")
        usage.setUp()
        fixture = SealingFixture(usage.chain, usage.validators, usage.keys)

        def certify(proposal):
            current = fixture.ledger
            body = current.transaction("compute", proposal["actor"], proposal["payload"], valid_for=1)
            fixture.include(ledger.envelope(body, usage.sign(proposal["actor"], ledger.tx_message(body))))
            usage.chain = fixture.ledger

        usage.certify = certify
        usage.seed()
        usage.send("member", "quote-licence", recipient="worker", rights=["operate"], until=80,
                   exclusive=False, revocable=True, price=7, deadline=70)
        quote = omega_assets.inspect(usage.chain, 1, usage.document, account="worker")["principal"]["paid_quote"]
        usage.send("worker", "buy-licence", quote=quote)

        start = usage.chain.height + 3
        first, second = usage.fund(usage.schedule("commissioning", start=start, end=start + 1))
        usage.clock(start - 1)
        usage.usage("member", "operate", first["job"], capability=1)
        usage.clock(start + 1)
        usage.usage("member", "submit", first["job"])
        usage.usage("reviewer", "review", first["job"], decision={"approve":False, "verdict":digest("testing", 1)})
        usage.usage("member", "dispute", first["job"], decision={"challenge":digest("testing", 2)})
        usage.usage("arbiter", "review", first["job"], decision={"approve":True, "verdict":digest("testing", 3)})
        usage.usage("worker", "accept", first["job"])
        usage.usage("worker", "settle", first["job"])
        # No approved second delivery. Advance beyond its exact expiry.
        usage.clock(second["expires"] + 1)
        usage.usage("worker", "refund", second["job"])

        def keys(roles):
            return {role: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for role in roles}

        reviewers = keys(production_profile.ROLES["commerce"])
        authorities = keys(f"owner-activation-{n}" for n in range(4))
        policy = {"schema":production_profile.POLICY, "scope":"commerce", "reviewers":{
            role:ledger.make_policy(bundle.values()) for role, bundle in reviewers.items()}}
        activation = {"schema":financial_gate.POLICY, "authorities":{
            role:ledger.make_policy(bundle.values()) for role, bundle in authorities.items()}}
        genesis = usage.chain.genesis
        destination = {**genesis, "native_asset":{"symbol":"LAB","decimals":0},
                       "compute_admission":digest("test", "separate core"),
                       "commerce_admission":production_profile.reviewer_pin(policy),
                       "financial_authority":financial_gate.policy_pin(activation),
                       "native_compute":{**genesis["native_compute"], "profile":native.COMMERCE_PROFILE},
                       "validator_economics":{"share_bps":1,"payees":dict(zip(usage.validators,
                                                    ["member","worker","reviewer","arbiter"], strict=True))}}
        target = StandardNativeLedger(destination, self.crypto)
        with self.assertRaisesRegex(ValueError, "dual commitment"):
            StandardNativeLedger({key:value for key,value in destination.items() if key != "commerce_admission"}, self.crypto)
        with self.assertRaisesRegex(ValueError, "own admission"):
            StandardNativeLedger({**destination, "commerce_admission":destination["compute_admission"]}, self.crypto)
        release, topology = "1"*40, "2"*64
        core = financial_gate.ReviewedCompute(target.chain_id, release, topology, digest("test","verified core"), frozenset())
        pins = {"chain_id":usage.chain.chain_id,"height":usage.chain.height,"tip":usage.chain.tip,
                "root":usage.chain.state_commitment()}
        engine = compute_commissioning
        manifest = {"schema":engine.MANIFEST, "topology":digest("testing","valueless topology"), "predecessor":None,
                    "financial_destination":{"chain":target.chain_id,"topology_sha256":topology},
                    "workload":{"minimum_accounts":4,"minimum_blocks":1,"maximum_p95_ms":100,"maximum_peak_process_bytes":1000,
                               "minimum_ops_per_minute":dict.fromkeys(engine.COMMERCE_OPERATIONS,1)}}
        _, commitment = commerce_admission.context_commitment(usage.chain, manifest, release)
        with TemporaryDirectory() as directory:
            source = Path(directory)
            (source/"seals").mkdir()
            wallet.write_json(source/"genesis.json",genesis)
            for index, item in enumerate(fixture.seals, 1):
                wallet.write_json(source/"seals"/f"{index:08}.json", item)
            files = {name: str(source/name) for name in production_profile.FILES["commerce"]}
            for path in files.values():
                Path(path).write_text("Disposable valueless verification fixture")
            observed = engine.resource_audit(source, pins, commerce=True)
            self.assertEqual(observed["commerce_operations"], {"licences":1,"usage_funding":1,"usage_operations":1,
                                                              "disputes":1,"reviews":2,"refunds":1,"settlements":1})
            wallet.write_json(Path(files["metering"]), observed, replace=True)
            sample = {"accounts":4,"blocks":pins["height"],"operations":dict.fromkeys(engine.COMMERCE_OPERATIONS,1),
                      "elapsed_ms":1000,"p95_ms":10,"peak_process_bytes":1000,"state_root":pins["root"],"tip":pins["tip"],
                      "restart_recovered":True}
            wallet.write_json(Path(files["performance"]), {"schema":engine.PERFORMANCE,"context":commitment,
                              "platforms":dict.fromkeys(engine.PLATFORMS,sample)}, replace=True)
            review = {"schema":production_profile.SCHEMA,"scope":"commerce","component":native.COMMERCE_PROFILE,
                      "chain":usage.chain.chain_id,"release":release,"deployment":commitment,"issued_at":5,"valid_until":50,
                      "evidence":{key:production_profile.artifact_commitment(path) for key,path in files.items()}}
            request = {"history":directory, "pins":pins, "manifest":manifest, "policy":policy, "files":files,
                       "dossier":{"statement":review,"signatures":{
                           role:wallet.sign_message(self.crypto,bundle,production_profile.signing_message(review))
                           for role,bundle in reviewers.items()}}}
            options = {"release":release,"topology":topology,"at_unix":10,"core_review":core}
            app = commerce_admission.verify(target, request, **options)
            with self.assertRaisesRegex(ValueError,"disjoint"):
                commerce_admission.verify(target, request, **options, protected_keys=app.reviewer_keys)
            statement = {"schema":financial_gate.APPROVAL,"chain_id":target.chain_id,"release":release,
                         "topology_sha256":topology,"issued_at":5,"valid_until":50,"review_evidence":{
                            "security":core.evidence_id,"commerce":app.evidence_id, **{key:digest("test",key)
                            for key in ("operators","hardware","recovery","economics")}}}
            approval = {"statement":statement,"approvals":{
                role:wallet.sign_message(self.crypto,bundle,financial_gate.message(statement))
                for role,bundle in authorities.items()}}
            activation_options = {"release_sha":release,"topology_sha256":topology,"at_unix":10,"compute_review":core}
            with self.assertRaisesRegex(ValueError,"commerce"):
                financial_gate.verify(target, activation, approval, **activation_options)
            checked = financial_gate.verify(target, activation, approval, **activation_options, commerce_review=app)
            self.assertEqual((checked.compute_review,checked.commerce_review),(core.evidence_id,app.evidence_id))

    def test_planner_produces_unsigned_scoped_draft_and_recovers_wallet_commit(self):
        cls = test_productive_completion.ProductiveCompletionTests
        cls.setUpClass()
        context = cls("test_financial_core_requires_destined_review_metering_and_separate_activation")
        context.setUp()
        head = context.chain
        step = {"kind":"wallet","id":"fund","after":[],
                "parameters":{"actor":"member","action":"job_commission","input":context.job}}
        catalogue = {"schema":planning.SCHEMA,"chain":head.chain_id,"owner":"member","principal":"worker",
                     "lifetime":10,"funds":context.job["amount"],"fees":head.genesis["native_compute"]["base_fee"],
                     "actions":[{"label":"Fund exactly one service","step":step}]}
        with self.assertRaisesRegex(ValueError,"enrolled action"):
            planning.draft(head,"member","verified service",catalogue,lambda brief: {"steps":["excess payment"]})
        proposed = planning.draft(head,"member","Vérifier une prestation autorisée",catalogue,lambda brief: {"steps":["fund"]})
        self.assertEqual(proposed["authority"],"unsigned-only")
        statement = proposed["statement"]
        with TemporaryDirectory() as directory, agent.Journal(Path(directory)/"journal",head.chain_id) as journal:
            mission = journal.stage_draft(head,statement)
            self.assertEqual(journal.drafts(head,"worker"),[])
            self.assertEqual(journal.planned(head,"member"),[])
            self.assertEqual(journal.enroll(head,statement,context.sign("member",agent.message(statement))),mission)
            self.assertEqual(journal.drafts(head,"member"),[])
            staged = journal.advance(head,mission)
            self.assertEqual(staged["status"],"pending")
            context.include("member","job_commission",context.job)
            history = NativeHistory(head.genesis,head.chain_id,
                                    lambda index:context.fixture.seals[index-1],retain_blocks=True)
            recovered,_ = history.advance(1,context.chain.tip)
            answer = journal.advance(recovered,mission,history=history)
            self.assertEqual(answer["status"],"complete")
            self.assertEqual(journal.planned(recovered,"member"),[mission])


class SupplierAdapterTests(unittest.TestCase):
    def test_enrolled_provider_receipt_pins_the_order_and_exact_request(self):
        observed = []
        order = digest("test", "order")

        def post(route, request, identity, *, context):
            observed.append((route, identity, request))
            return {"schema": supplier_cli.SCHEMA, "order": identity,
                    "request": digest("sovereign-supplier-provider-request-v1", request), "result": {"ok": True}}

        routes = {"reconcile": {"url": "https://supplier.example.test/reconcile",
                                 "ca": "/test/ca", "certificate": "/test/certificate", "key": "/test/key"}}
        with patch.object(supplier_cli, "create_default_context"):
            operate = supplier_cli.adapters(routes, post=post)
        self.assertEqual(operate(order, "reconcile", {"sample":"one"}), {"ok": True})
        self.assertEqual(observed[0][1], order)
        with self.assertRaisesRegex(ValueError, "no enrolled"):
            operate(order, "different-service", {})
        with patch.object(supplier_cli, "create_default_context"):
            wrong = supplier_cli.adapters(routes, post=lambda *args, **kwargs: {
                "schema": supplier_cli.SCHEMA, "order": digest("test", "other"), "request": order, "result": {}})
        with self.assertRaisesRegex(ValueError, "another order or request"):
            wrong(order, "reconcile", {})
