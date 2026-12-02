from base64 import b64decode
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis import ledger, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification import compute_commissioning, production_profile
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, assets, handoff, isolated_vm, native, runtime
from tests import test_economic_genesis


@unittest.skipUnless(find_spec("wasmtime") and sys.platform == "linux", "strict Compute requires Linux and Wasmtime")
class SovereignCompletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_economic_genesis.EconomicGenesisTests
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"].update(profile=native.STRICT_PROFILE, compile_byte_fee=2)
        cls.job = {**fixture.terms, "expires": 30}

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)

    def packet(self, action, inputs, actor="member"):
        body = self.chain.transaction("compute", actor, {"action": action, "input": inputs}, valid_for=1)
        return ledger.envelope(body, self.sign(actor, ledger.tx_message(body)))

    def sign(self, actor, body):
        return wallet.sign_message(self.crypto, self.keys[actor], body)

    def commit(self, packet):
        block = self.chain.prepare_block([packet])
        votes = {actor: self.sign(actor, ledger.block_message(block)) for actor in self.validators[:3]}
        certificate = {"body": block, "certificate": votes}
        self.chain.commit(certificate)
        return certificate

    def test_strict_admission_and_compilation_charge_preserve_native_supply(self):
        fields = '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0)' \
                 ' (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1)'
        initial = self.chain.state
        for resource in ("(memory 1 2)", "(table 1 2 funcref)"):
            module = runtime.compile_contract(f"(module {resource} {fields})")
            isolated_vm.validate(module)
            with self.assertRaisesRegex(ValueError, "rejected"):
                self.commit(self.packet("deploy", {"contract": 1, "module": module}))
            self.assertEqual(self.chain.state, initial)
        module = assets.module()
        item = self.packet("deploy", {"contract": 1, "module": module})
        fee = 2 + 2 * len(b64decode(module))
        self.assertEqual(item["body"]["payload"]["fee"], fee)
        self.commit(item)
        self.assertEqual(self.chain.state["accounts"]["member"]["balance"], initial["accounts"]["member"]["balance"] - fee)
        self.assertEqual(self.chain.state["accounts"]["collector"]["balance"], initial["accounts"]["collector"]["balance"] + fee)
        native.validate_snapshot(self.chain, self.chain.state, self.chain.height)
        malformed = {**self.genesis, "financial_authority": self.job["spec"],
                     "native_asset": {"symbol": "UNIT", "decimals": 0},
                     "validator_economics": {"share_bps": 1, "payees": {}}}
        with self.assertRaisesRegex(ValueError, "valueless sustained"):
            StandardNativeLedger(malformed, self.crypto)

    def test_exact_effect_cache_is_immutable_bounded_and_does_not_cache_failures(self):
        inputs = ({"1": {"module": assets.module(), "code": assets.CODE, "epoch": 1, "balance": 0,
                         "owner": 1, "words": {}}}, 1, 1, 1, (1, 1, 100), 500, "11", {})
        memo = isolated_vm._EffectMemo(32768, 1)
        with patch.object(isolated_vm, "_EFFECTS", memo):
            with patch.object(isolated_vm, "_request", side_effect=isolated_vm.WorkerUnavailable("stopped")):
                with self.assertRaisesRegex(isolated_vm.WorkerUnavailable, "stopped"):
                    isolated_vm.execute(*inputs, strict=True)
            effects = isolated_vm.execute(*inputs, strict=True)
            expected = deepcopy(effects)
            effects["words"]["1"].clear()
            with patch.object(isolated_vm, "_request", side_effect=isolated_vm.WorkerUnavailable("stopped")):
                self.assertEqual(isolated_vm.execute(*inputs, strict=True), expected)
                with self.assertRaisesRegex(isolated_vm.WorkerUnavailable, "stopped"):
                    isolated_vm.execute(*inputs, strict=False)
            isolated_vm.execute(*inputs, strict=False)
            self.assertEqual(len(memo.results), 1)
            with patch.object(isolated_vm, "_request", side_effect=isolated_vm.WorkerUnavailable("stopped")):
                with self.assertRaisesRegex(isolated_vm.WorkerUnavailable, "stopped"):
                    isolated_vm.execute(*inputs, strict=True)

    def test_signed_agent_plan_recovers_through_wallet_and_certified_receipt(self):
        commission = self.packet("job_commission", self.job)
        candidate = StandardNativeLedger(self.genesis, self.crypto)
        native.apply(candidate, state := candidate.state, commission, 1)
        job = state["compute"]["jobs"][self.job["job"]]
        mandate = {"schema": agent.SCHEMA, "chain": self.chain.chain_id, "owner": "member", "principal": "worker",
                   "policy_version": 1, "objective": digest("test-objective", "verify scoped escrow"),
                   "expires": 8, "funds": self.job["amount"], "fees": 2,
                   "steps": [{"id": "commission", "after": [], "kind": "wallet",
                              "parameters": {"actor": "member", "action": "job_commission", "input": self.job}},
                             {"id": "verify-escrow", "after": ["commission"], "kind": "verify",
                              "parameters": {"section": "jobs", "key": self.job["job"],
                                             "value_commitment": digest("sovereign-agent-verified-value-v1", job)}}]}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with agent.Journal(root / "agent", self.chain.chain_id) as journal:
                underfunded = {**mandate, "funds": mandate["funds"] - 1}
                with self.assertRaisesRegex(ValueError, "budget"):
                    journal.enroll(self.chain, underfunded, self.sign("member", agent.message(underfunded)))
                with self.assertRaises(ValueError):
                    journal.enroll(self.chain, mandate, self.sign("worker", agent.message(mandate)))
                mission = journal.enroll(self.chain, mandate, self.sign("member", agent.message(mandate)))
                original = journal.next(self.chain, mission)
                protected = {"schema": handoff.TRANSPORT, "document": canonical(original["handoff"]).decode("ascii")}
                self.assertEqual(journal.match_handoff(self.chain, mission, "commission", protected), original["handoff"])
                other = deepcopy(original["handoff"])
                other["proposal"]["payload"]["input"]["amount"] += 1
                with self.assertRaisesRegex(ValueError, "authorized exact"):
                    journal.match_handoff(self.chain, mission, "commission", other)
                with self.assertRaises(ValueError):
                    journal.confirm(self.chain, mission, "commission", commission)
            with agent.Journal(root / "agent", self.chain.chain_id) as journal, handoff.Inbox(root / "inbox") as inbox:
                self.assertEqual(journal.next(self.chain, mission), original)
                reference = inbox.deliver(original["handoff"])
                self.assertEqual(inbox.deliver(original["handoff"]), reference)
                app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(root / "vault"),
                                        proposal_inbox=root / "inbox")
                reviewed = app.review_handoff({"id": reference, "account": "member"})
                self.assertEqual(loads(reviewed["request"])["transaction"], commission["body"])
                self.commit(commission)
                self.assertEqual(journal.next(self.chain, mission)["status"], "awaiting-certified-outcome")
                with self.assertRaisesRegex(ValueError, "authorized exact"):
                    journal.match_handoff(self.chain, mission, "commission", protected)
                resolved = journal.confirm(self.chain, mission, "commission", commission)
                self.assertEqual(resolved, journal.confirm(self.chain, mission, "commission", commission))
                self.assertEqual(journal.next(self.chain, mission)["status"], "complete")
                journal.revoke(self.chain, mission, self.sign("member", agent.revoke_message(self.chain.chain_id, mission)))
                with self.assertRaisesRegex(ValueError, "revoked"):
                    journal.next(self.chain, mission)

    def test_agent_retries_only_after_the_eligible_block_proves_absence(self):
        mandate = {"schema": agent.SCHEMA, "chain": self.chain.chain_id, "owner": "member", "principal": "worker",
                   "policy_version": 1, "objective": digest("test-objective", "verify safe retry"), "expires": 8,
                   "funds": self.job["amount"], "fees": 2,
                   "steps": [{"id": "commission", "after": [], "kind": "wallet",
                              "parameters": {"actor": "member", "action": "job_commission", "input": self.job}}]}
        with TemporaryDirectory() as directory, agent.Journal(Path(directory), self.chain.chain_id) as journal:
            mission = journal.enroll(self.chain, mandate, self.sign("member", agent.message(mandate)))
            original = journal.next(self.chain, mission)
            checked = self.commit(self.packet("job_commission", {**self.job, "job": "different-job"}))
            recovered = journal.recover_absence(SimpleNamespace(ledger=self.chain, blocks=[checked]), mission, "commission")
            self.assertEqual(recovered, {"status": "expired-and-absent", "height": 1})
            following = journal.next(self.chain, mission)
            self.assertNotEqual(following["handoff"]["simulation"]["head"], original["handoff"]["simulation"]["head"])
            self.assertEqual(following["handoff"]["proposal"], original["handoff"]["proposal"])

    def test_aged_out_agent_receipt_is_recovered_without_reducing_verified_height(self):
        mandate = {"schema": agent.SCHEMA, "chain": self.chain.chain_id, "owner": "member", "principal": "worker",
                   "policy_version": 1, "objective": digest("test-objective", "reconstruct an aged out receipt"),
                   "expires": 8, "funds": self.job["amount"], "fees": 2,
                   "steps": [{"id": "commission", "after": [], "kind": "wallet",
                              "parameters": {"actor": "member", "action": "job_commission", "input": self.job}}]}
        with TemporaryDirectory() as directory, agent.Journal(Path(directory), self.chain.chain_id) as journal:
            mission = journal.enroll(self.chain, mandate, self.sign("member", agent.message(mandate)))
            journal.next(self.chain, mission)
            first = self.packet("job_commission", self.job)
            source = SealingFixture(self.chain, self.validators, self.keys)
            with patch.object(native, "MAX_RECEIPTS", 1):
                source.include(first)
                self.chain = source.ledger
                source.include(self.packet("job_commission", {**self.job, "job": "next"}))
                history = NativeHistory(self.genesis, self.chain.chain_id, lambda height: source.seals[height - 1],
                                        retain_blocks=False)
                head, _ = history.advance(2, source.ledger.tip)
                self.assertEqual(journal.next(head, mission)["status"], "awaiting-certified-outcome")
                with self.assertRaises(ValueError):
                    journal.confirm(head, mission, "commission", first)
                observed = journal.confirm(head, mission, "commission", first, history=history)
                self.assertEqual(observed["status"], "complete")
                with self.assertRaisesRegex(ValueError, "stale"):
                    journal.confirm(self.chain, mission, "commission", first)

    def test_visible_wallet_revocation_enforces_the_actual_owner(self):
        self.commit(self.packet("deploy", {"contract": 1, "module": assets.module()}))
        grant = {"grant": "narrow-permission", "agent": "worker", "contract": 1, "code": assets.CODE,
                 "epoch": 1, "operation": 1, "args": [1, 1, 100], "per_use": 10, "limit": 30,
                 "expires": 15, "dependencies": {}}
        self.commit(self.packet("grant", grant))
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(Path(directory) / "vault"))
            action = {"account": "member", "grant": grant["grant"]}
            reviewed = app.prepare_grant_revoke(action)
            self.assertEqual((reviewed["review"]["grantee"], reviewed["review"]["grant_remaining"]), ("worker", "30"))
            with self.assertRaisesRegex(ValueError, "owner"):
                app.prepare_grant_revoke({**action, "account": "worker"})
            cancel = self.packet("revoke", {"grant": grant["grant"]})
            self.assertEqual(cancel["body"], loads(reviewed["request"])["transaction"])
            self.commit(cancel)
            self.assertTrue(self.chain.state["compute"]["grants"][grant["grant"]]["revoked"])

    def test_commissioning_dossier_binds_source_profile_workload_and_replayed_root(self):
        self.commit(self.packet("job_commission", self.job))
        engine = compute_commissioning
        roles = sorted(production_profile.ROLES["execution"])
        keys = {role: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for role in roles}
        policy = {"schema": production_profile.POLICY, "scope": "execution",
                  "reviewers": {role: ledger.make_policy(bundle.values()) for role, bundle in keys.items()}}
        release = "1" * 40
        manifest = {"schema": engine.MANIFEST, "topology": digest("fixture", "topology"), "predecessor": None,
                    "workload": {"minimum_accounts": 4, "minimum_blocks": 1, "maximum_p95_ms": 10,
                                 "maximum_peak_process_bytes": 1000,
                                 "minimum_ops_per_minute": {arm: 1 for arm in engine.OPERATIONS}}}
        context = digest("sovereign-strict-compute-commissioning-v1", engine.campaign_context(self.chain, manifest, release=release))
        with TemporaryDirectory() as directory:
            files = {name: Path(directory) / name for name in production_profile.FILES["execution"]}
            for key, path in files.items():
                path.write_text(f"local commissioning control {key}")
            observed = {"accounts": 4, "blocks": 1, "elapsed_ms": 1000, "p95_ms": 9, "peak_process_bytes": 999,
                        "operations": {arm: 1 for arm in engine.OPERATIONS}, "tip": self.chain.tip,
                        "state_root": self.chain.state_commitment(), "restart_recovered": True}
            report = {"schema": engine.PERFORMANCE, "context": context, "platforms": {arm: deepcopy(observed) for arm in engine.PLATFORMS}}

            def signed_report(performance):
                wallet.write_json(files["performance"], performance, replace=True)
                statement = {"schema": production_profile.SCHEMA, "scope": "execution", "component": native.STRICT_PROFILE,
                             "chain": self.chain.chain_id, "release": release, "deployment": context, "issued_at": 5,
                             "valid_until": 50, "evidence": {name: production_profile.artifact_commitment(path) for name, path in files.items()}}
                value = {"statement": statement, "signatures": {role: wallet.sign_message(self.crypto, bundle,
                         production_profile.signing_message(statement)) for role, bundle in keys.items()}}
                return engine.verify(self.chain, manifest, policy, production_profile.reviewer_pin(policy), value,
                                     files, release=release, now=10)

            self.assertEqual(signed_report(report)["financial_activation"], "held")
            arm = report["platforms"]["linux-arm64"]
            arm["accounts"] = len(self.chain.state["accounts"]) + 1
            with self.assertRaisesRegex(ValueError, "observed accounts"):
                signed_report(report)
            arm["accounts"] = observed["accounts"]
            arm["elapsed_ms"] = arm["p95_ms"] - 1
            with self.assertRaisesRegex(ValueError, "observed finality"):
                signed_report(report)
            arm["elapsed_ms"] = observed["elapsed_ms"]
            report["platforms"]["linux-arm64"]["state_root"] = digest("fixture", "substituted root")
            with self.assertRaisesRegex(ValueError, "same certified history"):
                signed_report(report)
