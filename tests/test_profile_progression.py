from copy import deepcopy
import sys
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from cryptogenesis import ledger, profile_progression as rules
from cryptogenesis.codec import digest
from qualification import compute_commissioning, profile_progression as campaign
from qualification.checkpoint_sync import _validate_state
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native, omega_assets, omega_protocol
from sovereign_compute.batch_campaign import material


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux runtime required")
class ProfileProgressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.seats, cls.keys, cls.genesis = material()
        cls.reviews = campaign.enroll(cls.genesis, cls.crypto)
        cls.governors = {k: cls.keys[k] for k in sorted(cls.genesis["governors"])[:3]}
        cls.release = "a" * 40
        cls.evidence = digest("test", "valueless stage endorsement")

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)

    def permit(self, stage):
        return campaign.endorsement(self.chain, stage, self.release, self.evidence, self.reviews[stage], self.governors)

    def test_new_genesis_is_explicit_and_cannot_change_existing_histories(self):
        legacy = deepcopy(self.genesis)
        del legacy[rules.FIELD]
        prior = StandardNativeLedger(legacy, self.crypto)
        self.assertNotEqual(prior.chain_id, self.chain.chain_id)
        self.assertTrue(prior.compute_config())
        with self.assertRaisesRegex(ValueError, "no further profile"):
            prior.governance_requirements(prior.transaction(rules.KIND, "governance", {}))
        incompatible = deepcopy(self.genesis)
        incompatible["native_asset"] = {"symbol": "LAB", "decimals": 0}
        incompatible["financial_authority"] = self.evidence
        incompatible["validator_economics"] = {"share_bps": 100, "payees": dict(zip(self.seats, sorted(incompatible["accounts"])[:4]))}
        with self.assertRaises(ValueError):
            StandardNativeLedger(incompatible, self.crypto)

    def test_foundation_operates_before_compute_runtime_is_available(self):
        with patch.object(native, "engine", side_effect=AssertionError("unexpected runtime load")):
            chain = StandardNativeLedger(self.genesis, self.crypto)
            self.assertIsNone(chain.compute_config())
            self.assertNotIn("compute", chain.state)
            self.assertEqual(chain.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 1})["payload"]["fee"], 2)
            with self.assertRaisesRegex(ValueError, "disabled"):
                chain.transaction("compute", "sponsor-0", {"action": "job_cancel", "input": {}})

    def test_staged_shadow_cannot_replace_financial_admission_evidence(self):
        request = {"schema": compute_commissioning.MANIFEST, "topology": self.evidence, "predecessor": None,
                   "workload": {}, "financial_destination": {"chain": self.chain.chain_id, "topology_sha256": "a" * 64}}
        with self.assertRaisesRegex(ValueError, "separately qualified fresh-genesis"):
            compute_commissioning.campaign_context(self.chain, request, release=self.release)

    def test_stage_keys_are_separate_from_governors_accounts_and_each_other(self):
        genesis = deepcopy(self.genesis)
        genesis[rules.FIELD]["compute"] = genesis[rules.FIELD]["commerce"]
        with self.assertRaisesRegex(ValueError, "reuse"):
            StandardNativeLedger(genesis, self.crypto)
        with self.assertRaisesRegex(ValueError, "reserved for separate"):
            self.chain._ensure_distinct_keys(self.chain.state, self.genesis[rules.FIELD]["commerce"])

    def test_wrong_stage_stale_state_mixed_block_and_missing_signatures_are_refused(self):
        core = self.permit("compute")
        with self.assertRaisesRegex(ValueError, "next stage"):
            self.chain.prepare_block([self.permit("commerce")])
        wrong_head = deepcopy(core["body"])
        wrong_head["payload"]["state_root"] = self.evidence
        with self.assertRaisesRegex(ValueError, "current head"):
            self.chain.governance_requirements(wrong_head)
        for field in ("approvals", "proof"):
            broken = {**core, field: {}}
            with self.assertRaises(ValueError):
                self.chain.prepare_block([broken])
        with self.assertRaisesRegex(ValueError, "own block"):
            self.chain.prepare_block([core, core])
        self.assertEqual(self.chain.height, 0)

    def test_wallet_exposes_only_certified_current_application_features(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from cryptogenesis.wallet_app import WalletApplication
        from cryptogenesis.wallet_sdk import Vault
        from qualification.wallet_journey import SealingFixture

        with TemporaryDirectory() as root:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), Vault(root, self.crypto), proposal_inbox=root)
            for stage in (None, "compute", "commerce"):
                if stage:
                    network = SealingFixture(self.chain, self.seats, self.keys)
                    network.include(self.permit(stage))
                    self.chain = network.ledger
                overview = app.overview({"account": "sponsor-0"})
                self.assertEqual(overview["compute_enabled"], bool(stage))
                self.assertEqual(overview["proposal_inbox"], bool(stage))
                self.assertEqual(overview["omega_commerce_enabled"], stage == "commerce")
                self.assertEqual(overview["omega_enabled"], stage == "commerce")

    def test_sealed_template_admission_and_snapshot_stage_agree(self):
        packet = self.permit("compute")
        block = self.chain.prepare_block([packet])
        certificate = {name: campaign.wallet.sign_message(self.crypto, self.keys[name], ledger.block_message(block))
                       for name in self.seats[:3]}
        self.chain.commit({"body": block, "certificate": certificate})
        _validate_state(self.chain, self.chain.state, self.chain.height)
        with self.assertRaisesRegex(ValueError, "next stage"):
            self.chain.prepare_block([self.permit("compute")])
        with self.assertRaisesRegex(ValueError, "did not enable"):
            omega_assets.prepare(self.chain, "sponsor-0", "register", 1, {})
        forged = self.chain.state
        forged[rules.HISTORY].clear()
        with self.assertRaisesRegex(ValueError, "admitted profile"):
            _validate_state(self.chain, forged, self.chain.height)
        module = omega_protocol.make_module(self.evidence)
        with self.assertRaisesRegex(ValueError, "requires commerce"):
            native._run(self.chain, self.chain.state, "sponsor-0", "deploy", {"contract": 1, "module": module}, 2)
