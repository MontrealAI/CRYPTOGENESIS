"""Certify the explicit Prague execution edge and exact native resource accounting."""

from copy import deepcopy
import unittest

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, sdk, state_pages, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    batch_campaign, evm, evm_review, native, native_sdk, omega_campaign, prague,
    prague_resource_execution, prague_resources,
)


SOURCE = "6d362c7ab53aff466230e085f240e6c76c8c19b2"
OWNER = "sponsor-0"
DEPLOY = "evm_create"


def copying_constructor(size):
    return f"61{size:04x}61000d5f3961{size:04x}5ff3" + "00" * size


class PragueResourceGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend, seats, keys, genesis = batch_campaign.material(StandardCrypto())
        omega_campaign.policies(genesis)
        genesis["accounts"][OWNER]["balance"] += 30_000_000
        reviewers = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        cls.evidence = digest("prague-governed-resource-test", SOURCE)
        genesis[registry.FIELD] = {
            "constitution": evolution_constitution.pin(),
            "active": {name: registry.descriptor(profile, SOURCE, cls.evidence, cls.evidence, cls.evidence)
                       for name, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
        }
        cls.backend, cls.keys, cls.reviewer = backend, keys, reviewers["evm"]
        fixture = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
        fixture.include(cls.admission(fixture.ledger, evm.PROFILE, evm.specification()))
        cls.legacy = fixture.ledger
        fixture.include(cls.admission(fixture.ledger, prague.PROFILE, prague.specification()))
        cls.sparse = fixture.ledger
        cls.before = cls.include_creation(fixture, copying_constructor(64), evm.MAX_GAS)
        fixture.include(cls.admission(fixture.ledger, prague_resources.PROFILE, prague_resource_execution.specification()))
        cls.successor = fixture.ledger
        cls.after = cls.include_creation(fixture, copying_constructor(24_537), prague_resources.MAX_CREATE_GAS)
        cls.terminal = fixture.ledger

    @classmethod
    def admission(cls, chain, profile, specification, *, dependencies=None, count=None, review=True):
        active = registry.active(chain.state, "evm")
        terms = {"component": "evm", "successor": registry.descriptor(
            profile, SOURCE, dependencies or prague.dependencies(), specification, cls.evidence),
            "previous": digest("evolution-capability-v1", active), "constitution": evolution_constitution.pin(),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}
        body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
        approvers = sorted(chain.state["governors"])[:chain.quorum if count is None else count]
        approvals = {member: wallet.sign_message(cls.backend, cls.keys[member], ledger.tx_message(body))
                     for member in approvers}
        proof = wallet.sign_message(cls.backend, cls.reviewer, ledger.proof_message(body)) if review else {}
        return ledger.envelope(body, approvals=approvals, proof=proof)

    @classmethod
    def include_creation(cls, fixture, data, gas):
        chain = fixture.ledger
        payload = native_sdk.proposal(chain, OWNER, DEPLOY, {"gas": gas, "data": data, "value": 0})["payload"]
        body = chain.transaction("compute", OWNER, payload, valid_for=1)
        packet = ledger.envelope(body, wallet.sign_message(cls.backend, cls.keys[OWNER], ledger.tx_message(body)))
        fixture.include(packet)
        receipt = fixture.ledger.state["compute"]["receipts"][transaction_id(packet)]
        if receipt["status"] != "committed":
            raise AssertionError("registered benign deployment did not commit")
        return receipt

    def test_exact_predecessor_and_quorum(self):
        with self.assertRaisesRegex(ledger.LedgerError, "requested Prague edge"):
            self.legacy.prepare_block([
                self.admission(self.legacy, prague_resources.PROFILE, prague_resource_execution.specification())
            ])
        for terms in ({"specification": self.evidence}, {"dependencies": self.evidence}):
            with self.subTest(terms=terms), self.assertRaisesRegex(ledger.LedgerError, "reviewed adapter"):
                self.sparse.prepare_block([self.admission(self.sparse, prague_resources.PROFILE, **{
                    "specification": prague_resource_execution.specification(), **terms,
                })])
        active = prague_resource_execution.specification()
        for incomplete in ({"count": self.sparse.quorum - 1}, {"review": False}):
            with self.subTest(incomplete=incomplete), self.assertRaises(ledger.LedgerError):
                self.sparse.prepare_block([self.admission(self.sparse, prague_resources.PROFILE, active, **incomplete)])
        self.assertEqual(self.sparse.compute_config()["evm"], prague.PROFILE)
        self.assertEqual(self.successor.compute_config()["evm"], prague_resources.PROFILE)
        self.assertEqual(sdk.native_supply(self.sparse)["total"], sdk.native_supply(self.terminal)["total"])

    def test_exact_gas_fee_and_signed_wallet_review(self):
        maximum = prague_resources.MAX_CREATE_GAS
        inputs = {"gas": maximum, "data": copying_constructor(64), "value": 0}
        with self.assertRaises(ledger.LedgerError):
            native_sdk.proposal(self.sparse, OWNER, DEPLOY, inputs)
        proposal = native_sdk.proposal(self.successor, OWNER, DEPLOY, inputs)["payload"]
        config = self.successor.compute_config()
        expected = config["base_fee"] + maximum * config["fuel_price"] + config["compile_byte_fee"] * 77
        self.assertEqual(proposal["fee"], expected)
        self.assertEqual(proposal["input"]["runtime"], prague_resources.PROFILE)
        review = evm_review.signing_review(self.successor, proposal)
        self.assertEqual(review["evm_runtime"], prague_resources.PROFILE)
        self.assertEqual(review["evm_gas"], str(maximum))
        for altered in (
            {"input": {**proposal["input"], "gas": maximum + 1}},
            {"input": {**proposal["input"], "runtime": prague.PROFILE}},
            {"input": inputs},
            {"batch": True},
            {"action": "evm_wasm_atomic"},
            {"action": "evm_call", "input": {"runtime": prague_resources.PROFILE, "gas": evm.MAX_GAS + 1,
                              "data": "", "value": 0, "to": "01" * 20, "code": self.evidence}},
        ):
            with self.subTest(altered=altered), self.assertRaises(ledger.LedgerError):
                native.required_fee(config, {**proposal, **altered})

    def test_snapshot_retains_both_exact_receipt_envelopes(self):
        self.assertNotIn("evm_profile", self.before)
        self.assertEqual(self.after["evm_profile"], prague_resources.PROFILE)
        self.assertEqual(self.after["evm"]["creation"]["runtime_bytes"], 24_537)
        state = self.terminal.state
        self.assertEqual(state_pages.index(state)["schema"], state_pages.SPARSE_EVM_COMPUTE_SCHEMA)
        registry.validate_snapshot(self.terminal.genesis, state, self.terminal.height)
        native.validate_snapshot(self.terminal, state, self.terminal.height)
        altered = deepcopy(state)
        for receipt in altered["compute"]["receipts"].values():
            if receipt == self.after:
                del receipt["evm_profile"]
        with self.assertRaisesRegex(ledger.LedgerError, "activation height"):
            native.validate_snapshot(self.terminal, altered, self.terminal.height)
