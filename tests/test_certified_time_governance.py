"""Governed Unix-time header, exact state commitments and keyless replay."""

from contextlib import closing
from copy import deepcopy
import unittest
from unittest.mock import patch

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import _validate_state, state_head
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    batch_campaign, evm, native_sdk, omega_campaign, prague, prague_resource_execution,
    prague_resources, prague_temporal_execution, prague_temporal_intent,
)


SOURCE = "ff8942df92cbd35d1e6588569a825b8d55187645"
ANCHOR = 1_800_000_000


class CertifiedTimeGovernance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend, cls.seats, cls.keys, genesis = batch_campaign.material(StandardCrypto())
        omega_campaign.policies(genesis)
        genesis["accounts"]["sponsor-0"]["balance"] += 9_000_000
        cls.evidence = digest("certified-time-review-test", SOURCE)
        reviewers = {name: wallet.new_keys(cls.backend, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        cls.reviewers = reviewers
        cls.reviewer = reviewers["evm"]
        genesis[registry.FIELD] = {
            "constitution": evolution_constitution.pin(),
            "active": {name: registry.descriptor(profile, SOURCE, cls.evidence, cls.evidence, cls.evidence)
                       for name, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
        }
        genesis["certified_time"] = {"anchor": ANCHOR, "max_clock_error": 2, "max_staleness": 20}
        cls.genesis = genesis
        fixture = SealingFixture(StandardNativeLedger(genesis, cls.backend), cls.seats, cls.keys)
        cls.initial = fixture.ledger
        for profile, specification in ((evm.PROFILE, evm.specification()), (prague.PROFILE, prague.specification()),
                                       (prague_resources.PROFILE, prague_resource_execution.specification())):
            fixture.include(cls.admission(fixture.ledger, profile, specification))
        cls.resource = fixture.ledger
        fixture.include(cls.admission(fixture.ledger, prague_temporal_intent.PROFILE,
                                      prague_temporal_execution.specification()))
        cls.activation = fixture.ledger
        for timestamp in (ANCHOR + 50, ANCHOR + 50, ANCHOR + 57):
            fixture.include(cls.payment(fixture.ledger), timestamp=timestamp)
        cls.seals = fixture.seals
        cls.terminal = fixture.ledger

    @classmethod
    def admission(cls, chain, profile, spec):
        terms = {
            "component": "evm", "successor": registry.descriptor(profile, SOURCE, prague.dependencies(), spec, cls.evidence),
            "constitution": evolution_constitution.pin(),
            "previous": digest("evolution-capability-v1", registry.active(chain.state, "evm")),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
        }
        body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
        approvals = {name: wallet.sign_message(cls.backend, cls.keys[name], ledger.tx_message(body))
                     for name in sorted(chain.state["governors"])[:chain.quorum]}
        review = wallet.sign_message(cls.backend, cls.reviewer, ledger.proof_message(body))
        return ledger.envelope(body, approvals=approvals, proof=review)

    @classmethod
    def payment(cls, chain):
        body = chain.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 1})
        return ledger.envelope(body, wallet.sign_message(cls.backend, cls.keys["sponsor-0"], ledger.tx_message(body)))

    def test_header_and_state_are_bound_after_the_activation_block(self):
        self.assertFalse(self.resource.requires_certified_time)
        self.assertTrue(self.activation.requires_certified_time)
        self.assertNotIn("timestamp", self.seals[3]["native_block"]["body"])
        self.assertEqual(self.activation.state["certified_time"], {
            "timestamp": ANCHOR, "slot": 0, "height": 0, "activation_height": 4,
        })
        for i, timestamp in enumerate((ANCHOR + 50, ANCHOR + 50, ANCHOR + 57), 4):
            body = self.seals[i]["native_block"]["body"]
            self.assertEqual((body["timestamp"], body["slot"]), (timestamp, timestamp - ANCHOR))
        self.assertEqual(self.terminal.state["certified_time"], {
            "timestamp": ANCHOR + 57, "slot": 57, "height": 7, "activation_height": 4,
        })
        with self.assertRaises(ledger.LedgerError):
            self.activation.prepare_block([self.payment(self.activation)])
        with self.assertRaisesRegex(ledger.LedgerError, "not been activated"):
            self.resource.prepare_block([self.payment(self.resource)], timestamp=ANCHOR)
        with self.assertRaisesRegex(ledger.LedgerError, "backward"):
            self.terminal.prepare_block([self.payment(self.terminal)], timestamp=ANCHOR + 56)
        body = self.seals[4]["native_block"]["body"]
        with self.assertRaisesRegex(ledger.LedgerError, "slot disagree"):
            self.activation.validate_proposal({**body, "slot": body["slot"] + 1})
        altered = {**body, "slot": body["slot"] + 1, "timestamp": body["timestamp"] + 1}
        with self.assertRaisesRegex(ledger.LedgerError, "state commitment mismatch"):
            self.activation.validate_proposal(altered)
        self.assertNotEqual(ledger.block_id(body), ledger.block_id(altered))

    def test_live_legacy_code_blocks_the_temporal_admission(self):
        fixture = SealingFixture(self.resource, self.seats, self.keys)
        terms = native_sdk.proposal(fixture.ledger, "sponsor-0", "evm_create",
                                    {"gas": 100_000, "value": 0, "data": "6001600a60003960016000f300"})["payload"]
        body = fixture.ledger.transaction("compute", "sponsor-0", terms, valid_for=1)
        fixture.include(ledger.envelope(body, wallet.sign_message(self.backend, self.keys["sponsor-0"],
                                                                  ledger.tx_message(body))))
        self.assertTrue(fixture.ledger.state["compute"]["evm"])
        transition = self.admission(fixture.ledger, prague_temporal_intent.PROFILE,
                                    prague_temporal_execution.specification())
        with self.assertRaisesRegex(ledger.LedgerError, "empty legacy EVM state"):
            fixture.ledger.prepare_block([transition])

    def test_legacy_revert_receipt_survives_temporal_admission(self):
        fixture = SealingFixture(self.resource, self.seats, self.keys)
        terms = native_sdk.proposal(fixture.ledger, "sponsor-0", "evm_create",
                                    {"gas": 100_000, "value": 0, "data": "60006000fd"})["payload"]
        body = fixture.ledger.transaction("compute", "sponsor-0", terms, valid_for=1)
        packet = ledger.envelope(body, wallet.sign_message(self.backend, self.keys["sponsor-0"],
                                                          ledger.tx_message(body)))
        fixture.include(packet)
        txid = transaction_id(packet)
        prior = fixture.ledger.state["compute"]["receipts"][txid]
        self.assertEqual(prior["status"], "reverted")
        self.assertEqual(prior["evm_profile"], prague_resources.PROFILE)
        fixture.include(self.admission(fixture.ledger, prague_temporal_intent.PROFILE,
                                       prague_temporal_execution.specification()))
        fixture.include(self.payment(fixture.ledger), timestamp=ANCHOR + 61)
        self.assertEqual(fixture.ledger.state["compute"]["receipts"][txid], prior)
        _validate_state(StandardNativeLedger(self.genesis, self.backend), fixture.ledger.state, fixture.ledger.height)

    def test_snapshots_and_keyless_replay_do_not_read_wall_clock(self):
        target = state_head(self.terminal)
        with patch("cryptogenesis.certified_time.time.time_ns", side_effect=AssertionError("used local clock")):
            with closing(NativeHistory(self.genesis, target["chain_id"], lambda h: self.seals[h - 1])) as replay:
                chain, _ = replay.advance(target["height"], target["block_id"])
                self.assertEqual(state_head(chain), target)
                self.assertEqual(chain.state["certified_time"], self.terminal.state["certified_time"])
        for head in (self.resource, self.activation, self.terminal):
            _validate_state(StandardNativeLedger(self.genesis, self.backend), head.state, head.height)
        altered = deepcopy(self.terminal.state)
        altered["certified_time"]["slot"] += 1
        with self.assertRaisesRegex(ledger.LedgerError, "slot disagree"):
            _validate_state(StandardNativeLedger(self.genesis, self.backend), altered, self.terminal.height)
