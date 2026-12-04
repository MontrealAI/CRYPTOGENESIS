"""Certified successor Prague deployment and historical receipt continuity."""

from copy import deepcopy
from importlib.util import find_spec
import re
from subprocess import check_output
import unittest

from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native_sdk, omega_campaign, prague
from sovereign_compute import prague_resource_execution as successor, prague_resources as policy


def create_program(size):
    return f"61{size:04x}61000d5f3961{size:04x}5ff3" + "00" * size


@unittest.skipUnless(find_spec("ethereum") is not None, "run the pinned Universal Programmability environment")
class PragueResourceExecutionTests(unittest.TestCase):
    def test_governed_creation_keeps_old_receipts_and_exact_state(self):
        source = check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        self.assertRegex(source, re.compile(r"^[0-9a-f]{40}$"))
        crypto, validators, keys, genesis = batch_campaign.material()
        omega_campaign.policies(genesis)
        owner = "sponsor-0"
        genesis["accounts"][owner]["balance"] = 90_000_000
        reviewers = {component: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for component in registry.BASE}
        evidence = digest("r12-prague-resource-test-v1", source)
        genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
            "active": {component: registry.descriptor(implementation, source, evidence, evidence, evidence)
                       for component, implementation in registry.BASE.items()},
            "reviewers": {component: ledger.make_policy(pair.values()) for component, pair in reviewers.items()}}
        fixture = SealingFixture(StandardNativeLedger(genesis, crypto), validators, keys)
        supply = sdk.native_supply(fixture.ledger)["total"]

        def govern(implementation, specification):
            chain = fixture.ledger
            prior = registry.active(chain.state, "evm")
            candidate = registry.descriptor(implementation, source, prague.dependencies(), specification, evidence)
            tx = chain.transaction(registry.KIND, "governance", {
                "component": "evm", "previous": digest("evolution-capability-v1", prior), "successor": candidate,
                "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
                "constitution": evolution_constitution.pin(),
            }, valid_for=1)
            approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(tx))
                         for name in sorted(genesis["governors"])[:chain.quorum]}
            proof = wallet.sign_message(crypto, reviewers["evm"], ledger.proof_message(tx))
            fixture.include(ledger.envelope(tx, approvals=approvals, proof=proof))

        def create(size, gas):
            chain = fixture.ledger
            proposal = native_sdk.proposal(chain, owner, "evm_create", {"data": create_program(size), "gas": gas, "value": 0})
            tx = chain.transaction("compute", owner, proposal["payload"], valid_for=1)
            packet = ledger.envelope(tx, wallet.sign_message(crypto, keys[owner], ledger.tx_message(tx)))
            fixture.include(packet)
            identifier = transaction_id(packet)
            return identifier, fixture.ledger.state["compute"]["receipts"][identifier]

        govern(evm.PROFILE, evm.specification())
        old_id, old = create(64, 200_000)
        self.assertEqual(old["evm"]["output"], "00" * 64)
        with self.assertRaisesRegex(ledger.LedgerError, "does not support the requested Prague edge"):
            govern(policy.PROFILE, successor.specification())
        govern(prague.PROFILE, prague.specification())
        with self.assertRaisesRegex(ledger.LedgerError, "gas"):
            create(24_537, 6_000_000)
        govern(policy.PROFILE, successor.specification())
        self.assertEqual(fixture.ledger.compute_config()["evm"], policy.PROFILE)
        with self.assertRaisesRegex(ledger.LedgerError, "gas"):
            create(24_537, policy.MAX_CREATE_GAS + 1)
        new_id, deployed = create(24_537, 6_000_000)
        self.assertEqual(deployed["status"], "committed")
        self.assertEqual(deployed["evm_profile"], policy.PROFILE)
        receipt = deployed["evm"]
        self.assertEqual((receipt["output"], receipt["gas_used"]), ("", 4_913_167))
        address = receipt["address"]
        self.assertEqual(receipt["creation"], {"runtime_bytes": 24_537, "code_commitment": evm.code_commitment("00" * 24_537)})
        self.assertLess(len(canonical(receipt)), 500)
        head = state_head(fixture.ledger)
        proof = native_sdk.record_proof(fixture.ledger, "evm", address)
        record = native_sdk.verify_record_proof(proof, head["state_root"], "evm", address)
        self.assertEqual(record["code"], "00" * 24_537)
        bad = deepcopy(receipt)
        bad["output"] = "00"
        with self.assertRaisesRegex(ledger.LedgerError, "second copy"):
            successor.validate_receipt(bad, "evm_create")
        caller = fixture.ledger.state["accounts"][owner]
        wrong = deepcopy(receipt)
        wrong["creation"]["runtime_bytes"] -= 1
        # The worker's CREATE runs using the predecessor nonce, before the native block consumes it.
        with self.assertRaises(ledger.LedgerError):
            successor._validate_creation(wrong, {address: record}, {}, {**caller, "nonce": caller["nonce"] - 1})

        reader = NativeHistory(genesis, head["chain_id"], lambda height: fixture.seals[height - 1], retain_blocks=False)
        try:
            restored, _ = reader.advance(head["height"], head["block_id"])
            self.assertEqual(state_head(restored), head)
            self.assertEqual(sdk.native_supply(restored)["total"], supply)
            self.assertEqual(restored.state["compute"]["receipts"][old_id], old)
            self.assertEqual(restored.state["compute"]["receipts"][new_id], deployed)
        finally:
            reader.close()
