"""Check the exact released source and temporary test-only review identities."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import manager_constructor_audit as audit


HERE = Path(__file__).resolve().parent
SOURCE = os.environ.get("AGIJOBMANAGER_RELEASE_SOURCE")
SOLIDITY = Path(SOURCE).read_bytes() if SOURCE else None
FIXTURE_POLICY = {"version": 1, "threshold": 2,
                  "keys": {"ml-dsa-65": "fixture-ml-dsa-key", "slh-dsa-sha2-128f": "fixture-slh-dsa-key"}}
FREEZE = b'{"selection":"fixture-prospective-cases"}'
RUNTIME = "60006000fd"


def deployment_for(scope):
    token = scope["token"]
    return audit.canonical({
        "native_chain_id": scope["native_chain_id"], "checkpoint": token["deployment_checkpoint"],
        "address": token["address"], "decimals": token["decimals"], "runtime_hex": RUNTIME,
    })


def inputs_for(scope):
    return (audit.canonical({"native_chain_id": scope["native_chain_id"], "genesis_state_root": scope["genesis_state_root"],
                             "compute_id": 14, "policy": FIXTURE_POLICY}), FREEZE, deployment_for(scope))


def scope_for(chain=78_956_723, token="0x" + "a1" * 20):
    scope = {
        "schema": audit.SCOPE_SCHEMA,
        "environment": "isolated-valueless",
        "native_chain_id": f"{chain:016x}" + "3" * 80 + ":" + "4" * 96,
        "numeric_chain_id": str(chain),
        "genesis_state_root": "5" * 96 + ":" + "6" * 96,
        "proposer_controller": "fixture-builder",
        "governor_address": audit.NATIVE_ADDRESS_PREFIX + "000000000000000e",
        "governor_policy_sha256": audit.digest(audit.canonical(FIXTURE_POLICY)),
        "comparison_freeze_sha256": audit.digest(FREEZE),
        "sovereign_revision": "9" * 40,
        "token": {"address": token, "decimals": 6, "runtime_sha256": audit.digest(bytes.fromhex(RUNTIME)),
                  "deployment_checkpoint": {"height": 7, "block_id": "a" * 96 + ":" + "b" * 96,
                                            "state_root": "c" * 96 + ":" + "d" * 96}},
    }
    scope["token"]["deployment_evidence_sha256"] = audit.digest(deployment_for(scope))
    return scope


def propose(pins):
    return audit.build_proposal(SOLIDITY, audit.RELEASE_SOURCE_SHA256, pins, *inputs_for(audit.parse(pins)))


@unittest.skipUnless(SOURCE, "Set AGIJOBMANAGER_RELEASE_SOURCE to the exact immutable Solidity file")
class ConstructorScopeTests(unittest.TestCase):
    def test_exact_one_constructor_insertion_preserves_upstream_refusal(self):
        pins = audit.canonical(scope_for())
        proposal, changed = propose(pins)
        proof = proposal["proof"]
        start = proof["insertion_offset"]
        end = start + proof["insertion_bytes"]
        self.assertEqual(changed[:start] + changed[end:], SOLIDITY)
        self.assertEqual(audit.digest(changed[:start]), proof["unchanged_prefix_sha256"])
        self.assertEqual(audit.digest(changed[end:]), proof["unchanged_suffix_sha256"])
        self.assertIn(b"block.chainid == 78956723", changed[start:end])
        self.assertIn(b'hex"' + b"a1" * 20 + b'"', changed[start:end])
        self.assertTrue(changed[end:].startswith(audit.FALLBACK))
        self.assertTrue(all(not line.startswith("-") for line in proposal["unified_diff"].splitlines()[2:]))
        self.assertEqual(proposal["status"], "UNAPPROVED_DRAFT")
        self.assertFalse(proposal["signed_execution_authorized"])

    def test_refuses_changed_source_even_when_caller_supplies_new_hash(self):
        modified = SOLIDITY + b"\n"
        with self.assertRaisesRegex(ValueError, "pinned"):
            audit.build_proposal(modified, audit.digest(modified), audit.canonical(scope_for()), *inputs_for(scope_for()))

    def test_refuses_original_network_ids_and_mismatched_native_projection(self):
        for chain in (0, 1, 1337, 31337, 11155111):
            with self.subTest(chain=chain), self.assertRaisesRegex(ValueError, "numeric chain"):
                audit.scope_from(audit.canonical(scope_for(chain)))
        pins = scope_for()
        pins["numeric_chain_id"] = "78956724"
        with self.assertRaisesRegex(ValueError, "numeric chain"):
            audit.scope_from(audit.canonical(pins))

    def test_refuses_non_valueless_scope_and_invalid_mock_token(self):
        for field, value in (("address", "0x" + "0" * 40), ("decimals", 18), ("runtime_sha256", "bad")):
            with self.subTest(field=field):
                pins = scope_for()
                pins["token"][field] = value
                with self.assertRaisesRegex(ValueError, "six decimals"):
                    audit.scope_from(audit.canonical(pins))
        pins = scope_for()
        pins["environment"] = "live"
        with self.assertRaisesRegex(ValueError, "isolated valueless"):
            audit.scope_from(audit.canonical(pins))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.parse(b'{"environment":"isolated-valueless","environment":"live"}')

    def test_rejects_wrong_governor_policy_revision_comparison_and_deployment_pin(self):
        scope = scope_for()
        governor, freeze, deployment = inputs_for(scope)
        for address in ("0x" + "0" * 40, "0x" + "a1" * 20, audit.NATIVE_ADDRESS_PREFIX + "0" * 16):
            with self.subTest(address=address), self.assertRaisesRegex(ValueError, "governor"):
                audit.scope_from(audit.canonical({**scope, "governor_address": address}))
        with self.assertRaisesRegex(ValueError, "SOVEREIGN revision"):
            audit.scope_from(audit.canonical({**scope, "sovereign_revision": "unknown"}))
        swapped_governor = audit.canonical({**audit.parse(governor), "compute_id": 15})
        with self.assertRaisesRegex(ValueError, "public account"):
            audit.bound_evidence(scope, swapped_governor, freeze, deployment)
        wrong_policy = audit.canonical({**audit.parse(governor), "policy": {**FIXTURE_POLICY, "version": 2}})
        with self.assertRaisesRegex(ValueError, "public policy"):
            audit.bound_evidence(scope, wrong_policy, freeze, deployment)
        with self.assertRaisesRegex(ValueError, "comparison freeze"):
            audit.bound_evidence(scope, governor, freeze + b"\n", deployment)
        wrong_deployment = audit.canonical({**audit.parse(deployment), "checkpoint": {**scope["token"]["deployment_checkpoint"], "height": 8}})
        with self.assertRaisesRegex(ValueError, "deployment evidence"):
            audit.bound_evidence(scope, governor, freeze, wrong_deployment)
        claimed = {**scope, "token": {**scope["token"], "deployment_evidence_sha256": audit.digest(wrong_deployment)}}
        with self.assertRaisesRegex(ValueError, "readback does not match"):
            audit.bound_evidence(claimed, governor, freeze, wrong_deployment)


@unittest.skipUnless(SOURCE, "Set AGIJOBMANAGER_RELEASE_SOURCE to the exact immutable Solidity file")
class DetachedApprovalTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="manager-constructor-tests-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.secret = self.root / "fixture-key.pem"
        self.public = self.root / "fixture-key.der"
        self.openssl("genpkey", "-algorithm", "ED25519", "-out", self.secret)
        self.openssl("pkey", "-in", self.secret, "-pubout", "-outform", "DER", "-out", self.public)
        self.pins = audit.canonical(scope_for())
        self.proposal, self.adapted = propose(self.pins)
        self.policy = {
            "schema": audit.POLICY_SCHEMA,
            "proposer_controller": "fixture-builder",
            "reviewer_controller": "fixture-reviewer",
            "reviewer_key_sha256": audit.digest(self.public.read_bytes()),
        }

    def openssl(self, *args):
        subprocess.run(["openssl", *map(str, args)], capture_output=True, check=True, timeout=10)

    def signature(self, proposal, pin):
        message = self.root / "fixture-approval.bin"
        signature = self.root / "fixture-approval.sig"
        message.write_bytes(audit.approval_message(proposal, pin))
        self.openssl("pkeyutl", "-sign", "-rawin", "-inkey", self.secret, "-in", message, "-out", signature)
        return signature.read_bytes()

    def test_signature_is_bound_to_exact_chain_token_and_scope_bytes(self):
        policy = audit.canonical(self.policy)
        pin = audit.digest(policy)
        key = self.public.read_bytes()
        signature = self.signature(self.proposal, pin)
        approved = audit.verify_approval(self.proposal, policy, pin, key, signature)
        self.assertEqual(approved["adapted_source_sha256"], audit.digest(self.adapted))
        self.assertEqual(approved["fixture_scope"], scope_for())
        self.assertFalse(approved["deployment_authorized"])
        self.assertFalse(approved["native_governance_credit"])
        self.assertFalse(approved["signed_execution_authorized"])
        alternate_revision = {**scope_for(), "sovereign_revision": "8" * 40}
        for pins in (audit.canonical(scope_for(99_103)), audit.canonical(scope_for(token="0x" + "b2" * 20)),
                     self.pins + b"\n", audit.canonical(alternate_revision)):
            proposal, _ = propose(pins)
            with self.assertRaisesRegex(ValueError, "signature"):
                audit.verify_approval(proposal, policy, pin, key, signature)

    def test_refuses_same_administration_and_mismatched_policy_or_key(self):
        policy = audit.canonical(self.policy)
        pin = audit.digest(policy)
        same_admin = deepcopy(self.policy)
        same_admin["reviewer_controller"] = same_admin["proposer_controller"]
        changed = audit.canonical(same_admin)
        signature = self.signature(self.proposal, pin)
        with self.assertRaisesRegex(ValueError, "supplied pin"):
            audit.verify_approval(self.proposal, changed, pin, self.public.read_bytes(), signature)
        with self.assertRaisesRegex(ValueError, "separately administered"):
            audit.verify_approval(self.proposal, changed, audit.digest(changed), self.public.read_bytes(), signature)
        alternate_key = audit.KEY_PREFIX + b"x" * 32
        with self.assertRaisesRegex(ValueError, "reviewer Ed25519 key"):
            audit.verify_approval(self.proposal, policy, pin, alternate_key, signature)
        rotated = audit.canonical({**self.policy, "reviewer_controller": "successor-fixture-reviewer"})
        with self.assertRaisesRegex(ValueError, "signature"):
            audit.verify_approval(self.proposal, rotated, audit.digest(rotated), self.public.read_bytes(), signature)

    def test_cli_exports_only_after_exact_approval_and_never_overwrites(self):
        policy = audit.canonical(self.policy)
        pin = audit.digest(policy)
        key = self.public
        sig = self.root / "approval.sig"
        saved = self.root / "proposal.json"
        policy_path = self.root / "policy.json"
        scope = self.root / "pins.json"
        governor = self.root / "governor.json"
        freeze = self.root / "freeze.json"
        deployment = self.root / "deployment.json"
        message = self.root / "review.bin"
        candidate = self.root / "manager.sol"
        policy_path.write_bytes(policy)
        scope.write_bytes(self.pins)
        for path, raw in zip((governor, freeze, deployment), inputs_for(scope_for()), strict=True):
            path.write_bytes(raw)
        sig.write_bytes(b"0" * 64)
        cli = [sys.executable, "-B", str(HERE / "manager_constructor_audit.py")]
        common = ["--source", SOURCE, "--source-sha256", audit.RELEASE_SOURCE_SHA256, "--pins", str(scope),
                  "--governor-public-record", str(governor), "--comparison-freeze", str(freeze),
                  "--mock-deployment-readback", str(deployment)]
        review = common + ["--proposal", str(saved), "--review-policy-sha256", pin]
        full = review + ["--review-policy", str(policy_path), "--reviewer-key", str(key), "--approval-signature", str(sig)]
        subprocess.run(cli + ["propose"] + common + ["--output", str(saved)], capture_output=True, timeout=10, check=True)
        self.assertEqual(saved.read_bytes(), audit.canonical(self.proposal) + b"\n")
        subprocess.run(cli + ["review-message"] + review + ["--output", str(message)],
                       capture_output=True, timeout=10, check=True)
        self.assertEqual(message.read_bytes(), audit.approval_message(self.proposal, pin))
        cmd = cli + ["export-approved-source"] + full + ["--output", str(candidate)]
        rejected = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(b"reviewer signature", rejected.stderr)
        self.assertFalse(candidate.exists())
        sig.write_bytes(self.signature(self.proposal, pin))
        altered_draft = {**self.proposal, "status": "APPROVED"}
        saved.write_bytes(audit.canonical(altered_draft) + b"\n")
        rejected = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(b"exact regeneration", rejected.stderr)
        self.assertFalse(candidate.exists())
        saved.write_bytes(audit.canonical(self.proposal) + b"\n")
        checked = subprocess.run(cli + ["audit-approval"] + full, capture_output=True, timeout=10, check=True)
        self.assertEqual(json.loads(checked.stdout)["authority"], "offline-constructor-source-review-only")
        self.assertFalse(candidate.exists())
        accepted = subprocess.run(cmd, capture_output=True, timeout=10, check=True)
        self.assertEqual(candidate.read_bytes(), self.adapted)
        self.assertEqual(json.loads(accepted.stdout)["status"], "PASS")
        again = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(again.returncode, 1)
        self.assertEqual(candidate.read_bytes(), self.adapted)


if __name__ == "__main__":
    unittest.main()
