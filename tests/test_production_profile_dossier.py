from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest
from qualification import production_profile as review
from qualification.unified_rules import StandardNativeLedger
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class ProfileDossierTests(unittest.TestCase):
    def test_review_roles_bind_exact_source_files_and_deployment(self):
        fixture = test_native_compute.NativeComputeTests
        fixture.setUpClass()
        chain = StandardNativeLedger(fixture.genesis, fixture.crypto)
        scope = "execution"
        keys = {role: wallet.new_keys(fixture.crypto, ledger.PQ_ONLY_ALGORITHMS) for role in review.ROLES[scope]}
        policy = {"schema": review.POLICY, "scope": scope, "reviewers": {
            name: ledger.make_policy(material.values()) for name, material in keys.items()}}
        release = "1" * 40
        deployment = digest("immutable-fixture", "deployment")
        with TemporaryDirectory() as root:
            files = {name: Path(root) / name for name in review.FILES[scope]}
            for name, path in files.items():
                path.write_text(name + "\n")
            statement = {"schema": review.SCHEMA, "scope": scope, "component": "candidate-compute-profile",
                         "chain": chain.chain_id, "release": release, "deployment": deployment,
                         "issued_at": 100, "valid_until": 200,
                         "evidence": {name: review.artifact_commitment(path) for name, path in files.items()}}
            packet = {"statement": statement, "signatures": {
                name: wallet.sign_message(fixture.crypto, material, review.signing_message(statement))
                for name, material in keys.items()}}
            pin = review.reviewer_pin(policy)
            inputs = {"release": release, "deployment": deployment, "now": 110}
            receipt = review.verify(chain, policy, pin, packet, files, **inputs)
            self.assertEqual(receipt["financial_authority"], "none")
            with self.assertRaises(ValueError):
                review.verify(chain, policy, pin, packet, files, **{**inputs, "release": "2" * 40})
            missing = deepcopy(packet)
            missing["signatures"].pop("operations")
            with self.assertRaises(ValueError):
                review.verify(chain, policy, pin, missing, files, **inputs)
            files["runtime"].write_text("substituted")
            with self.assertRaisesRegex(ValueError, "runtime"):
                review.verify(chain, policy, pin, packet, files, **inputs)
