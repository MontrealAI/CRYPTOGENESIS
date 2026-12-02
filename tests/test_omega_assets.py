from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import assets, native, omega_assets, omega_graph, omega_protocol
from tests import test_completion_profile


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Linux worker is required")
class OmegaAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_completion_profile.SovereignCompletionTests
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"]["omega_assets"] = omega_protocol.PROFILE

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.document = {"schema": omega_assets.SCHEMA, "type": "instrument", "version": "v1",
                         "rights": digest("test-terms", "explicit digital operating grant"),
                         "implementation": digest("test-code", "auditable replay tool"),
                         "capabilities": ["replay-history"]}

    def sign(self, who, data):
        return wallet.sign_message(self.crypto, self.keys[who], data)

    def certify(self, proposal):
        actor = proposal["actor"]
        body = self.chain.transaction("compute", actor, proposal["payload"], valid_for=1)
        item = ledger.envelope(body, self.sign(actor, ledger.tx_message(body)))
        block = self.chain.prepare_block([item])
        self.chain.commit({"body": block, "certificate": {v: self.sign(v, ledger.block_message(block))
                                                          for v in self.validators[:3]}})

    def send(self, actor, action, **values):
        self.certify(omega_assets.prepare(self.chain, actor, action, 1, values)["proposal"])

    def register(self):
        self.send("member", "register", description=self.document)

    def licence(self, *, target="worker", expires=30, exclusive=False, revocable=True):
        self.send("member", "offer-licence", recipient=target, rights=["operate"], until=expires,
                  exclusive=exclusive, revocable=revocable)
        view = omega_assets.inspect(self.chain, 1, self.document, account=target)
        self.send(target, "accept-licence", exact_terms=view["principal"]["offer_terms"])

    def test_sealed_ownership_carries_licences_and_issuer_has_no_upgrade(self):
        self.register()
        self.licence(revocable=False)
        self.send("worker", "operate", capability=1)
        with self.assertRaisesRegex(ValueError, "refuses"):
            omega_assets.prepare(self.chain, "reviewer", "acquire", 1, {})
        self.send("member", "offer-transfer", recipient="reviewer")
        self.send("reviewer", "acquire")
        self.send("worker", "operate", capability=1)
        view = omega_assets.inspect(self.chain, 1, self.document, account="worker")
        self.assertEqual(view["ownership_revision"], 2)
        self.assertTrue(view["principal"]["can_operate"])
        self.assertEqual(view["principal"]["operation_sequence"], 2)
        with self.assertRaisesRegex(ValueError, "refuses"):
            omega_assets.prepare(self.chain, "reviewer", "revoke-licence", 1, {"recipient": "worker"})
        record = self.chain.state["compute"]["contracts"]["1"]
        proposal = {"actor": "member", "payload": {"action": "upgrade", "input": {"contract": 1, "epoch": 1,
                     "code": record["code"], "module": assets.module(), "dependencies": {}, "migration": None}}}
        with self.assertRaisesRegex(ValueError, "sealed"):
            self.certify(proposal)

    def test_only_certified_height_supplies_expiration(self):
        self.register()
        self.licence(expires=5, exclusive=True)
        with self.assertRaisesRegex(ValueError, "refuses"):
            omega_assets.prepare(self.chain, "member", "operate", 1, {"capability": 1})
        active = omega_assets.prepare(self.chain, "worker", "operate", 1, {"capability": 1})["proposal"]
        poison = deepcopy(active)
        poison["payload"]["input"]["call"]["args"][2] = 1
        with self.assertRaisesRegex(ValueError, "certified height"):
            self.certify(poison)
        self.certify(active)
        with self.assertRaisesRegex(ValueError, "refuses"):
            omega_assets.prepare(self.chain, "worker", "operate", 1, {"capability": 1})
        self.send("member", "operate", capability=1)
        self.send("member", "retire")
        with self.assertRaisesRegex(ValueError, "refuses"):
            omega_assets.prepare(self.chain, "member", "operate", 1, {"capability": 1})

    def test_proof_and_graph_keep_rights_evidence_and_availability_distinct(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "instrument"
            raw.write_bytes(b"public reproducible instrument fixture")
            commitment = omega_assets.artifact_commitment(raw)
            raw.rename(root / (commitment.replace(":", "-") + ".artifact"))
            self.document["implementation"] = commitment
            self.register()
            catalogue = [{"contract": 1, "description": self.document}]
            graph = omega_graph.discover(self.chain, catalogue, "replay-history", "member", artifact_root=root)
            self.assertEqual(graph["blocked"][0]["controls"], ["qualified-evidence"])
            proof = omega_assets.prove(self.chain, 1, self.document)
            pins = {"chain_id": self.chain.chain_id, "height": 1, "tip": self.chain.tip, "root": self.chain.state_commitment()}
            view = omega_assets.verify(proof, genesis=self.genesis, pins=pins)
            self.assertEqual(view["qualification"], "unestablished")
            proof["description"] = {**self.document, "version": "counterfeit"}
            with self.assertRaisesRegex(ValueError, "description"):
                omega_assets.verify(proof, genesis=self.genesis, pins=pins)

    def test_legacy_profile_cannot_claim_asset_immutability(self):
        genesis = deepcopy(self.genesis)
        del genesis["native_compute"]["omega_assets"]
        chain = StandardNativeLedger(genesis, self.crypto)
        with self.assertRaisesRegex(ValueError, "did not enable"):
            omega_assets.prepare(chain, "member", "register", 1, {"description": self.document})

    def test_native_key_rotation_preserves_the_asset_owner(self):
        self.register()
        prior = omega_assets.inspect(self.chain, 1, self.document, account="member")
        replacement = wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS)
        policy = ledger.make_policy(replacement.values(), version=2)
        body = self.chain.transaction("rotate", "member", {"policy": policy}, valid_for=1)
        item = ledger.envelope(body, self.sign("member", ledger.tx_message(body)),
                               proof=wallet.sign_message(self.crypto, replacement, ledger.proof_message(body)))
        block = self.chain.prepare_block([item])
        self.chain.commit({"body": block, "certificate": {v: self.sign(v, ledger.block_message(block))
                                                           for v in self.validators[:3]}})
        observed = omega_assets.inspect(self.chain, 1, self.document, account="member")
        self.assertEqual((observed["id"], observed["owner_id"]), (prior["id"], prior["owner_id"]))
        self.assertTrue(observed["principal"]["can_operate"])
        proposed = omega_assets.prepare(self.chain, "member", "operate", 1, {"capability": 1})["proposal"]
        body = self.chain.transaction("compute", "member", proposed["payload"], valid_for=1)
        with self.assertRaises(ValueError):
            self.chain.prepare_block([ledger.envelope(body, self.sign("member", ledger.tx_message(body)))])
        self.chain.prepare_block([ledger.envelope(body, wallet.sign_message(self.crypto, replacement, ledger.tx_message(body)))])
