"""Certified founder authority tests using disposable dual-PQ keys."""

from contextlib import closing
from copy import deepcopy
from functools import cached_property
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import (
    codec, founder_authority, founder_continuity, genesis_ceremony, history, ledger,
    reserve_mandates, sov_constitution, wallet,
)
from qualification.live_admission import TransferQueue, _wire_intent
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger, live_intents
from qualification.wallet_journey import SealingFixture


class FounderAuthorityTests(unittest.TestCase):
    validators = tuple(f"validator-{index}" for index in range(4))
    governors = tuple(f"governor-{index}" for index in range(4))
    payees = tuple(f"payee-{index}" for index in range(4))
    allocations = {role: role for role, _ in sov_constitution.ALLOCATION_BPS}
    founder = "founding-authority"
    successor = "designated-successor"
    evidence = codec.digest("disposable-review", "founding-authority-test")

    @classmethod
    def setUpClass(cls):
        cls.crypto = StandardCrypto()
        identities = (*cls.validators, *cls.governors, *cls.payees, *cls.allocations,
                      cls.founder, cls.successor, "rotated-founder", "contingency-witness", "fees",
                      "alternate-successor", "alternate-witness", "steward", "steward-witness",
                      "after-window-witness", "after-window-standby", "after-window-unrelated")
        cls.keys = {name: wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS) for name in identities}
        cls.policies = {name: ledger.make_policy(keys.values()) for name, keys in cls.keys.items()}
        cls.genesis = ledger.make_genesis(
            {**{name: {"balance": 10**14 * bps, "policy": cls.policies[name]}
                for name, bps in sov_constitution.ALLOCATION_BPS},
             **{name: {"balance": 0, "policy": cls.policies[name]} for name in (*cls.payees, "fees")}},
            {name: cls.policies[name] for name in cls.validators},
            "Disposable Founder Authority fixture", pq_only=True, validator_replacement=True,
            native_rounds=True, sustained_rounds=True, governors={name: cls.policies[name] for name in cls.governors},
            native_asset={"symbol": "SOV", "decimals": 9},
            native_fees={"collector": "fees", "transfer": 9, "registration": 14, "sponsorship": ledger.FEE_SPONSORSHIP},
            validator_economics={"share_bps": 3_333, "payees": dict(zip(cls.validators, cls.payees, strict=True))},
            financial_authority=cls.evidence,
            founder_authority={"schema": founder_authority.SCHEMA, "identity": cls.founder,
                               "policy": cls.policies[cls.founder], "allocation_accounts": cls.allocations},
        )

    @cached_property
    def chain(self):
        return StandardNativeLedger(self.genesis, self.crypto)

    @cached_property
    def blocks(self):
        return []

    def sign(self, identity, message):
        return wallet.sign_message(self.crypto, self.keys[identity], message)

    def approvals(self, message):
        return {name: self.sign(name, message) for name in self.governors[:3]}

    def certify(self, item):
        proposal = self.chain.prepare_block([item])
        live_intents(self.chain, proposal, standard=True, governed=True)
        message = self.chain.finality_message(proposal)
        seal = {"body": proposal, "certificate": {name: self.sign(name, message) for name in self.validators[:3]}}
        self.chain.commit(seal)
        self.blocks.append(seal)

    def payment(self, source="treasury", payee="payee-0", amount=100, *, valid_for=12):
        return self.chain.transaction("transfer", source, {"to": payee, "amount": amount}, valid_for=valid_for)

    def spending_envelope(self, body, *, committee=True, proof=None):
        message = ledger.tx_message(body)
        return ledger.envelope(body, self.sign(body["actor"], message), proof,
                               self.approvals(message) if committee else None)

    def control(self, payload, *, holder=None, proof_by=None, committee=False, signed_by=None):
        identity = self.chain.state[founder_authority.FIELD]["identity"] if holder is None else holder
        body = self.chain.transaction(founder_authority.KIND, identity, payload)
        message = founder_authority.message(body)
        proof = self.sign(proof_by, founder_authority.possession_message(body)) if proof_by else None
        return ledger.envelope(body, self.sign(signed_by or identity, message), proof,
                               self.approvals(message) if committee else None)

    def decide(self, kind, action, *, through_height=None):
        payload = {"decision": kind, "action": action, "evidence": self.evidence}
        if kind == "authorize":
            payload["through_height"] = through_height if through_height is not None else action["valid_until"]
        self.certify(self.control(payload))

    def assert_refused(self, item, pattern):
        candidate = self.chain.state_commitment()
        with self.assertRaisesRegex(ledger.LedgerError, pattern):
            self.chain.prepare_block([item])
        self.assertEqual(self.chain.state_commitment(), candidate)

    def test_exact_custodian_quorum_and_founder_approval_fund_one_action(self):
        action = self.payment()
        self.assert_refused(self.spending_envelope(action), "effective certified founder approval")
        self.decide("authorize", action)
        self.assert_refused(self.spending_envelope(action, committee=False), "distinct governor approvals")
        self.assert_refused(self.spending_envelope(self.payment(valid_for=20)), "effective certified founder approval")
        before = self.chain.state["accounts"]["treasury"]["balance"]
        self.certify(self.spending_envelope(action))
        self.assertEqual(self.chain.state["accounts"]["treasury"]["balance"], before - 109)
        self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()), 10**18)
        self.assert_refused(self.spending_envelope(action), "effective certified founder approval")
        public_reader = StandardNativeLedger(self.genesis, StandardCrypto())
        for seal in self.blocks:
            public_reader.commit(seal)
        self.assertEqual(public_reader.state_commitment(), self.chain.state_commitment())

    def test_founder_authorization_must_be_certified_in_a_prior_block(self):
        action = self.payment()
        approval = self.control({"decision": "authorize", "action": action, "evidence": self.evidence,
                                 "through_height": action["valid_until"]})
        payment = self.spending_envelope(action)
        with self.assertRaisesRegex(ledger.LedgerError, "effective certified founder approval"):
            self.chain.prepare_block([approval, payment])
        self.assertEqual(self.chain.state[founder_authority.FIELD]["nonce"], 0)
        self.certify(approval)
        self.certify(payment)

    def test_standalone_founder_authorization_honors_its_signed_start_height(self):
        action = self.payment()
        self.certify(self.control({"decision": "authorize", "action": action, "evidence": self.evidence,
                                   "from_height": 3, "through_height": 3}))
        payment = self.spending_envelope(action)
        self.assert_refused(payment, "effective certified founder approval")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.certify(payment)
        self.assertEqual(self.chain.height, 3)

    def reserve_genesis(self, **terms):
        genesis = deepcopy(self.genesis)
        genesis[founder_authority.FIELD].update({
            "schema": reserve_mandates.SCHEMA,
            reserve_mandates.FIELD: {
                role: {"purpose": codec.digest("reviewed-reserve-purpose", role), "recipients": ["payee-0"],
                       "from_height": 1, "through_height": 20, "total_atoms": 250, "per_payment_atoms": 150, **terms}
                for role in reserve_mandates.ROLES
            },
        })
        return genesis

    def reserve_mandate(self, role="treasury"):
        return self.chain.state[founder_authority.FIELD][reserve_mandates.FIELD][self.allocations[role]]

    def test_reserve_mandate_certifies_capped_spending_with_custody_and_quorum(self):
        genesis = self.reserve_genesis()
        self.chain = StandardNativeLedger(genesis, self.crypto)
        fixture = SealingFixture(self.chain, self.validators, self.keys)
        action = self.payment()
        self.assertEqual(action["payload"][reserve_mandates.PAYMENT_FIELD], self.reserve_mandate()["id"])
        missing = deepcopy(action)
        del missing["payload"][reserve_mandates.PAYMENT_FIELD]
        self.assert_refused(self.spending_envelope(missing), "exact certified mandate")
        self.assert_refused(self.spending_envelope(action, committee=False), "distinct governor approvals")
        self.assert_refused(self.spending_envelope(self.payment(payee="payee-1")), "outside the signed reserve mandate")
        self.assert_refused(self.spending_envelope(self.payment(amount=142)), "signed spending ceiling")
        delegated = self.chain.transaction("transfer", "treasury", {
            "to": "payee-0", "amount": 100, "fee_sponsor": {"account": "founder", "nonce": 0, "policy_version": 1},
        })
        self.assert_refused(self.spending_envelope(delegated), "exact certified mandate")
        with TemporaryDirectory() as directory, closing(TransferQueue(Path(directory) / "queue.db", self.chain)) as queue:
            self.assertTrue(queue.admit(self.chain, self.spending_envelope(action))["accepted"])
        for _ in range(2):
            fixture.include(self.spending_envelope(self.payment()))
            self.chain = fixture.ledger
        self.assertEqual(self.reserve_mandate()["spent_atoms"], 218)
        self.assert_refused(self.spending_envelope(self.payment(amount=24)), "signed spending ceiling")
        self.assertEqual(self.chain.state[founder_authority.FIELD]["nonce"], 0)
        with closing(NativeHistory(genesis, self.chain.chain_id, lambda height: fixture.seals[height - 1],
                                   retain_blocks=False)) as replay:
            recovered, _ = replay.advance(self.chain.height, self.chain.tip)
            self.assertEqual(recovered.state_commitment(), self.chain.state_commitment())
        self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()), 10**18)

    def test_reserve_mandate_revocation_and_replacement_bind_exact_reviewed_state(self):
        self.chain = StandardNativeLedger(self.reserve_genesis(from_height=2), self.crypto)
        old = self.reserve_mandate()
        self.assert_refused(self.spending_envelope(self.payment()), "outside its certified window")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.certify(self.spending_envelope(self.payment(amount=30)))
        pending = self.spending_envelope(self.payment())
        self.certify(self.control({"decision": reserve_mandates.REVOKE, "role": "treasury", "predecessor": old["id"]}))
        self.assert_refused(pending, "reserve mandate is revoked")
        replacement = {"decision": reserve_mandates.SET, "role": "treasury", "predecessor": old["id"],
                       "expected_spent_atoms": 0,
                       "terms": {**old["terms"], "from_height": 5, "through_height": 5}}
        self.assert_refused(self.control(replacement), "reserve spending changed")
        replacement["expected_spent_atoms"] = 39
        self.certify(self.control(replacement))
        self.assertNotEqual(self.reserve_mandate()["id"], old["id"])
        self.assert_refused(pending, "exact certified mandate")
        self.certify(self.spending_envelope(self.payment(amount=10)))
        self.assert_refused(self.spending_envelope(self.payment(amount=10)), "outside its certified window")
        self.assertEqual(self.reserve_mandate()["spent_atoms"], 19)

    def test_reserve_mandate_cannot_reauthorize_a_vetoed_recipient_from_another_reserve(self):
        self.chain = StandardNativeLedger(self.reserve_genesis(), self.crypto)
        self.decide("veto", self.payment())
        for reserve in ("treasury", "ecosystem"):
            self.assert_refused(self.spending_envelope(self.payment(source=reserve, amount=25)), "founder veto")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=25), committee=False))
        veto, = self.chain.state[founder_authority.FIELD]["vetoes"]
        self.certify(self.control({"decision": "withdraw_veto", "effect": veto}))
        self.certify(self.spending_envelope(self.payment(source="ecosystem", amount=25)))
        self.assertEqual(self.reserve_mandate("ecosystem")["spent_atoms"], 34)

    def test_opening_reserve_mandates_require_every_allocation_and_actual_funding(self):
        genesis = self.reserve_genesis()
        policies = genesis[founder_authority.FIELD][reserve_mandates.FIELD]
        del policies["network-security"]
        with self.assertRaisesRegex(ledger.LedgerError, "opening constitutional reserve mandates"):
            StandardNativeLedger(genesis, self.crypto)
        genesis = self.reserve_genesis(total_atoms=sov_constitution.OPENING_ATOMS)
        with self.assertRaisesRegex(ledger.LedgerError, "reserve mandate ceiling"):
            StandardNativeLedger(genesis, self.crypto)

    def test_founder_succession_preserves_spent_reserve_budget_and_active_veto(self):
        self.chain = StandardNativeLedger(self.reserve_genesis(), self.crypto)
        self.certify(self.spending_envelope(self.payment()))
        self.decide("veto", self.payment())
        mandate = self.reserve_mandate()
        designation = self.designate(self.successor, self.successor)
        self.certify(self.recovery(designation, key_name=self.successor))
        self.assertEqual(self.reserve_mandate(), mandate)
        self.assertEqual(self.reserve_mandate()["spent_atoms"], 109)
        self.assert_refused(self.spending_envelope(self.payment(amount=25)), "founder veto")

    def test_new_governance_kind_requires_explicit_constitutional_enrollment(self):
        action = self.chain.transaction("advance_profile", "governance", {"stage": "unqualified"})
        approval = self.control({"decision": "authorize", "action": action, "evidence": self.evidence,
                                 "through_height": action["valid_until"]})
        self.assert_refused(approval, "supported discretionary action")
        envelope = ledger.envelope(action, approvals=self.approvals(ledger.tx_message(action)))
        self.assert_refused(envelope, "no enrolled constitutional authorization path")

    def test_live_admission_and_durable_queue_enforce_the_current_control(self):
        action = self.payment()
        item = self.spending_envelope(action)
        with self.assertRaisesRegex(ValueError, "live transfers cannot include"):
            _wire_intent(item, governed=True, standard=False)
        self.assertGreater(len(_wire_intent(item, governed=True, standard=True)), 64 * 1024)
        with TemporaryDirectory() as directory, closing(TransferQueue(Path(directory) / "queue.db", self.chain)) as queue:
            with self.assertRaisesRegex(ValueError, "effective certified founder approval"):
                queue.admit(self.chain, item)
            self.decide("authorize", action)
            self.assertTrue(queue.admit(self.chain, item)["accepted"])
            self.assertEqual(queue.pending(), [item])
            self.decide("veto", action)
            queue.prune(self.chain)
            self.assertEqual(queue.pending(), [])

    def test_founder_veto_orders_before_execution_and_survives_new_envelopes(self):
        action = self.payment()
        self.decide("authorize", action)
        self.decide("veto", action)
        self.assert_refused(self.spending_envelope(action), "veto")
        equivalent = self.payment(source="ecosystem", valid_for=65)
        self.assert_refused(self.spending_envelope(equivalent), "veto")
        attempt = self.control({"decision": "authorize", "action": equivalent, "evidence": self.evidence,
                                "through_height": equivalent["valid_until"]})
        self.assert_refused(attempt, "veto")
        effect = next(iter(self.chain.state[founder_authority.FIELD]["vetoes"]))
        self.certify(self.control({"decision": "withdraw_veto", "effect": effect}))
        self.assert_refused(self.spending_envelope(action), "effective certified founder approval")
        self.decide("authorize", equivalent)
        self.certify(self.spending_envelope(equivalent))
        self.assertEqual(self.chain.state["accounts"]["payee-0"]["balance"], 101)

    def test_personal_ownership_and_fee_distribution_continue_under_suspension(self):
        self.certify(self.control({"decision": "suspend"}))
        ordinary = self.payment("founder", amount=200)
        self.certify(self.spending_envelope(ordinary, committee=False))
        self.assertEqual(self.chain.state["accounts"]["founder"]["balance"], 52_200_000 * 10**9 - 209)
        self.assertEqual(self.chain.state["accounts"]["payee-0"]["balance"], 201)
        self.assertGreater(self.chain.state["accounts"]["fees"]["balance"], 0)
        self.assert_refused(self.spending_envelope(self.payment()), "veto or institutional suspension")

    def test_founder_key_and_institutional_custody_are_separate(self):
        self.assert_refused(self.control({"decision": "suspend"}, signed_by="founder"), "invalid cryptographic signature")
        share = self.chain.state["accounts"]["treasury"]
        sponsored = self.chain.transaction("transfer", "founder", {
            "to": "payee-0", "amount": 2,
            "fee_sponsor": {"account": "treasury", "nonce": share["nonce"], "policy_version": share["policy"]["version"]},
        })
        self.assert_refused(self.spending_envelope(sponsored, committee=False), "third-party fee sponsor")
        replacement = ledger.make_policy(self.keys["rotated-founder"].values(), version=2)
        rotation = self.chain.transaction("rotate", "treasury", {"policy": replacement})
        custody = self.spending_envelope(rotation, proof=self.sign("rotated-founder", ledger.proof_message(rotation)))
        self.assert_refused(custody, "effective certified founder approval")
        self.decide("authorize", rotation)
        self.certify(custody)
        self.assertEqual(self.chain.state["accounts"]["treasury"]["policy"], replacement)

    def test_governance_quorum_requires_founder_and_existing_possession(self):
        validator, payee = self.validators[0], self.payees[1]
        other = self.chain.transaction("set_validator_payee", "governance", {"validator": validator, "payee": payee})
        self.assert_refused(ledger.envelope(other, approvals=self.approvals(ledger.tx_message(other))),
                            "effective certified founder approval")
        source = self.chain.transaction("rotate_governor", "governance", {
            "governor": self.governors[0],
            "policy": ledger.make_policy(self.keys["rotated-founder"].values(), version=2),
        })
        self.decide("authorize", source)
        quorum = self.approvals(ledger.tx_message(source))
        self.assert_refused(ledger.envelope(source, approvals=quorum), "requires every new key")
        proof = self.sign("rotated-founder", ledger.proof_message(source))
        self.certify(ledger.envelope(source, proof=proof, approvals=quorum))

    def test_designated_successor_preserves_veto_and_invalidates_old_approvals(self):
        vetoed, approved = self.payment(amount=150), self.payment(amount=300)
        self.decide("veto", vetoed)
        self.decide("authorize", approved)
        transition = {"decision": "succeed", "identity": self.successor,
                      "policy": ledger.make_policy(self.keys[self.successor].values(), version=2),
                      "evidence": self.evidence}
        self.assert_refused(self.control(transition, proof_by=self.successor), "distinct governor approvals")
        self.assert_refused(self.control(transition, committee=True), "requires every new key")
        prior = self.control({"decision": "suspend"})
        self.certify(self.control(transition, proof_by=self.successor, committee=True))
        self.assert_refused(prior, "generation, nonce or holder")
        self.assert_refused(self.spending_envelope(approved), "effective certified founder approval")
        self.assert_refused(self.spending_envelope(vetoed), "veto")
        self.assertEqual(self.chain.state[founder_authority.FIELD]["identity"], self.successor)

    def test_founder_permit_expires_and_preflight_checks_current_successor_scope(self):
        action = self.payment()
        self.decide("authorize", action, through_height=2)
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.assert_refused(self.spending_envelope(action), "effective certified founder approval")
        successor = {"kind": founder_authority.SUCCESSOR, "predecessor": self.evidence, "release": "a" * 40,
                     "topology_sha256": "b" * 64, "release_manifest_sha256": "c" * 64}
        statement = {**successor, "checkpoint": {"height": self.chain.height}}
        with self.assertRaisesRegex(ledger.LedgerError, "effective certified founder approval"):
            founder_authority.verify_operational_successor(self.chain.state, statement)
        self.decide("authorize", successor, through_height=10)
        statement["checkpoint"]["height"] = self.chain.height
        with self.assertRaisesRegex(ledger.LedgerError, "effective certified founder approval"):
            founder_authority.verify_operational_successor(self.chain.state, statement)
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        statement["checkpoint"]["height"] = self.chain.height
        founder_authority.verify_operational_successor(self.chain.state, statement)
        self.decide("veto", successor)
        statement["checkpoint"]["height"] = self.chain.height
        with self.assertRaisesRegex(ledger.LedgerError, "veto"):
            founder_authority.verify_operational_successor(self.chain.state, statement)

    def test_successor_consumes_certified_authority_and_extends_the_current_deployment(self):
        self.chain = StandardNativeLedger(self.reserve_genesis(), self.crypto)
        first = {"kind": founder_authority.SUCCESSOR, "predecessor": self.chain.chain_id, "release": "a" * 40,
                 "topology_sha256": "b" * 64, "release_manifest_sha256": "c" * 64}

        def activation(action, *, parent=None):
            return {"decision": founder_authority.ACTIVATE_SUCCESSOR, "action": action,
                    "parent": self.chain.tip if parent is None else parent}

        self.assert_refused(self.control(activation(first), committee=True), "effective certified founder approval")
        self.decide("authorize", first, through_height=8)
        self.assert_refused(self.control(activation(first, parent=self.chain.chain_id), committee=True), "current certified parent")
        self.assert_refused(self.control(activation(first)), "distinct governor approvals")
        self.assert_refused(self.control(activation(first), committee=True, signed_by=self.successor), "signature")
        other_manifest = {**first, "release_manifest_sha256": "d" * 64}
        self.assert_refused(self.control(activation(other_manifest), committee=True), "effective certified founder approval")
        payment = self.spending_envelope(self.payment(source="founder"), committee=False)
        with self.assertRaisesRegex(ledger.LedgerError, "certified in its own block"):
            self.chain.prepare_block([self.control(activation(first), committee=True), payment])
        balances = self.chain.state["accounts"]
        mandates = self.chain.state[founder_authority.FIELD]["reserve_mandates"]
        self.certify(self.control(activation(first), committee=True))
        certified = founder_authority.operational_deployment(self.chain.state)
        self.assertEqual(certified["predecessor"], self.chain.chain_id)
        self.assertEqual(certified["height"], self.chain.height)
        self.assertEqual(self.chain.state[founder_authority.FIELD]["permits"], {})
        self.assertEqual(self.chain.state["accounts"], balances)
        self.assertEqual(self.chain.state[founder_authority.FIELD]["reserve_mandates"], mandates)
        self.assert_refused(self.control(activation(first), committee=True), "current certified predecessor")
        second = {**other_manifest, "predecessor": certified["id"]}
        self.decide("authorize", second, through_height=20)
        self.decide("veto", second)
        self.assert_refused(self.control(activation(second), committee=True), "veto")
        transition = {"decision": "succeed", "identity": self.successor,
                      "policy": ledger.make_policy(self.keys[self.successor].values(), version=2),
                      "evidence": self.evidence}
        self.certify(self.control(transition, proof_by=self.successor, committee=True))
        self.assertEqual(founder_authority.operational_deployment(self.chain.state), certified)
        self.assert_refused(self.control(activation(second), committee=True), "veto")
        third = {**second, "release": "e" * 40}
        self.decide("authorize", third, through_height=20)
        self.certify(self.control(activation(third), committee=True))
        deployed = founder_authority.operational_deployment(self.chain.state)
        self.assertEqual(deployed["predecessor"], certified["id"])
        replayed = StandardNativeLedger(self.chain.genesis, self.crypto)
        for certificate in self.blocks:
            replayed.commit(certificate)
        self.assertEqual(replayed.tip, self.chain.tip)
        self.assertEqual(founder_authority.operational_deployment(replayed.state), deployed)

    def test_schedule_can_execute_identical_payments_at_separate_heights(self):
        first = self.payment(amount=330)
        second = {**first, "nonce": first["nonce"] + 1}
        schedule = {"decision": "authorize_schedule", "entries": [
            {"action": first, "evidence": self.evidence, "from_height": 2, "through_height": 3},
            {"action": second, "evidence": self.evidence, "from_height": 4, "through_height": 6},
        ]}
        self.certify(self.control(schedule))
        self.certify(self.spending_envelope(first))
        self.assert_refused(self.spending_envelope(second), "effective certified founder approval")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.certify(self.spending_envelope(second))
        self.assertEqual(self.chain.state[founder_authority.FIELD]["nonce"], 1)
        self.assertEqual(self.chain.state[founder_authority.FIELD]["permits"], {})

    def designate(self, identity, key_name, *, delay=2, duration=6):
        first = self.chain.height + delay
        plan = {"decision": "designate_contingency", "identity": identity,
                "policy": ledger.make_policy(self.keys[key_name].values(), version=2),
                "witness_policy": self.policies["contingency-witness"], "evidence": self.evidence,
                "not_before": first, "through_height": first + duration}
        self.certify(self.control(plan, proof_by=key_name, committee=True))
        return self.chain.state[founder_authority.FIELD]["contingency"]["id"]

    def recovery(self, designation, *, key_name=None, witness="contingency-witness", committee=True):
        return self.control({"decision": "recover_contingency", "designation": designation, "evidence": self.evidence},
                            signed_by=witness, proof_by=key_name, committee=committee)

    def charter(self):
        self.genesis = self.reserve_genesis()
        self.genesis[founder_authority.FIELD].update({
            "schema": founder_continuity.SCHEMA,
            founder_continuity.CHARTER: self.evidence,
        })

    def new_designation(self, candidate, witness, mode, events, *, priority=0, through=60, payments=(),
                        identity=None, post_window_witness=None):
        authority = self.chain.state[founder_authority.FIELD]
        proposal = {
            "identity": identity or candidate, "policy": self.policies[candidate],
            "witness_policy": self.policies[witness], "mode": mode, "events": events, "priority": priority,
            "not_before": self.chain.height + 2, "through_height": through, "evidence": self.evidence,
            "payment_intents": [codec.digest("founder-exact-native-intent-v1", action) for action in payments],
        }
        if post_window_witness is not None:
            proposal[founder_continuity.POST_WINDOW_POLICY] = self.policies[post_window_witness]
        body = self.chain.transaction(founder_authority.KIND, authority["identity"], {
            "decision": founder_continuity.ENROLL, "parent": self.chain.tip, "replaces": None,
            "designation": proposal,
        })
        message = founder_authority.message(body)
        possession = founder_authority.possession_message(body)
        proof = {
            "recipient": self.sign(candidate, possession), "witness": self.sign(witness, possession),
        }
        if post_window_witness is not None:
            proof["post_window_witness"] = self.sign(post_window_witness, possession)
        signed = ledger.envelope(body, self.sign(authority["identity"], message), proof, self.approvals(message))
        self.certify(signed)
        return codec.digest("founder-continuity-designation-v1", body)

    def continuity_decision(self, decision, designation, witness, *, recipient=None, **fields):
        return self.control({"decision": decision, "parent": self.chain.tip, "designation": designation,
                             "evidence": self.evidence, **fields}, signed_by=witness, proof_by=recipient, committee=True)

    def activate_designation(self, designation, witness, candidate, *, event, displaced=()):
        return self.continuity_decision(
            founder_continuity.ACTIVATE, designation, witness, recipient=candidate,
            event=event, displaced=sorted(displaced), fallback_evidence=self.evidence if displaced else None,
        )

    def test_chartered_alternates_dispute_and_second_generation_replay(self):
        self.charter()
        primary = self.new_designation(self.successor, "contingency-witness", "succession", ["death"], through=2)
        backup = self.new_designation("alternate-successor", "alternate-witness", "succession",
                                      ["death", "permanent-incapacity"], priority=1)
        def activate():
            return self.activate_designation(backup, "alternate-witness", "alternate-successor",
                                             event="death", displaced=[primary])
        self.assert_refused(self.activate_designation(backup, "alternate-witness", "alternate-successor", event="death"),
                            "evidence for every higher designation")
        self.assert_refused(self.activate_designation(primary, "contingency-witness", self.successor, event="death"),
                            "outside their certified window")
        stale = activate()
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.assert_refused(stale, "exact certified predecessor")
        self.decide("veto", self.payment(amount=50))
        hold = self.continuity_decision(founder_continuity.HOLD, backup, "alternate-witness", case=None)
        self.certify(hold)
        self.assert_refused(activate(), "separate certified resolution")
        authority = self.chain.state[founder_authority.FIELD]
        case = authority[founder_continuity.FIELD]["dispute"]["case"]
        self.certify(self.continuity_decision(founder_continuity.RESOLVE, backup, "alternate-witness", case=case))
        private = self.chain.state["accounts"]["founder"]
        self.certify(activate())
        authority = self.chain.state[founder_authority.FIELD]
        self.assertEqual(authority["identity"], "alternate-successor")
        self.assertEqual(authority["generation"], 2)
        self.assertEqual(len(authority["vetoes"]), 1)
        self.assertEqual(authority[founder_continuity.FIELD]["designations"], {})
        later = self.new_designation(self.successor, "contingency-witness", "succession", ["permanent-incapacity"])
        self.certify(self.activate_designation(later, "contingency-witness", self.successor, event="permanent-incapacity"))
        self.assertEqual(self.chain.state[founder_authority.FIELD]["generation"], 3)
        self.assertEqual(self.chain.state[founder_authority.FIELD]["identity"], self.successor)
        self.assertEqual(self.chain.state["accounts"]["founder"], private)
        self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()), 10**18)
        reader = StandardNativeLedger(self.genesis, StandardCrypto())
        for seal in self.blocks:
            reader.commit(seal)
        self.assertEqual(reader.state_commitment(), self.chain.state_commitment())

    def test_chartered_stewardship_is_bounded_and_restores_the_same_holder(self):
        self.charter()
        self.certify(self.spending_envelope(self.payment(source="founder", payee="fees", amount=500), committee=False))
        payment = self.payment(source="fees", amount=100)
        second = {**payment, "nonce": payment["nonce"] + 1}
        standing = {**second, "payload": {**second["payload"], "amount": 50}}
        self.decide("authorize", standing)
        designation = self.new_designation("steward", "steward-witness", "stewardship",
                                           ["temporary-incapacity"], payments=[payment, second, standing])
        self.certify(self.activate_designation(designation, "steward-witness", "steward", event="temporary-incapacity"))
        self.assert_refused(self.control({"decision": "resume"}), "active undisputed holder")
        self.assert_refused(self.control({"decision": "resume"}, signed_by="steward"), "active undisputed holder")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=10), committee=False))

        def permit(action):
            return self.control({
                "decision": founder_continuity.AUTHORIZE, "parent": self.chain.tip, "designation": designation,
                "action": action, "evidence": self.evidence, "through_height": payment["valid_until"],
            }, signed_by="steward")

        self.assert_refused(permit(self.payment(source="fees", amount=125)), "outside the remaining exact mandate")
        self.assert_refused(permit(standing), "preserve the existing certified authorization")
        self.certify(permit(payment))
        self.assert_refused(self.spending_envelope(payment, committee=False), "distinct governor approvals")
        self.certify(self.spending_envelope(payment))
        self.assert_refused(permit(payment), "outside the remaining exact mandate")
        self.certify(permit(second))
        restored = self.continuity_decision(founder_continuity.RESTORE, designation, "steward-witness",
                                            recipient=self.founder, case=designation)
        self.certify(restored)
        self.assert_refused(self.spending_envelope(second), "effective certified founder approval")
        self.assert_refused(permit(second), "no matching certified continuity designation")
        self.certify(self.spending_envelope(standing))
        status = self.chain.state[founder_authority.FIELD]
        self.assertEqual(status["identity"], self.founder)
        self.assertEqual(status["generation"], 1)
        self.assertIsNone(status[founder_continuity.FIELD]["stewardship"])

    def test_chartered_restoration_uses_current_witness_after_original_credential_expires(self):
        self.charter()
        original = self.new_designation("steward", "steward-witness", "stewardship",
                                        ["temporary-incapacity"], through=3)
        standby = self.new_designation("alternate-successor", "alternate-witness", "stewardship",
                                       ["temporary-incapacity"], priority=1)
        self.certify(self.activate_designation(original, "steward-witness", "steward", event="temporary-incapacity"))
        self.assertEqual(self.chain.height, 3)
        before = deepcopy(self.chain.state)

        def restore(designation, witness, *, case=original, holder_proof=self.founder):
            return self.control({
                "decision": founder_continuity.RESTORE, "parent": self.chain.tip,
                "designation": designation, "evidence": self.evidence, "case": case,
            }, signed_by=witness, proof_by=holder_proof, committee=True)

        self.assert_refused(restore(original, "steward-witness"), "outside their certified window")
        self.assert_refused(restore(standby, "steward-witness"), "invalid cryptographic signature")
        self.assert_refused(restore(standby, "alternate-witness", case=standby), "active stewardship")
        self.assert_refused(restore(standby, "alternate-witness", holder_proof="alternate-successor"),
                            "invalid cryptographic signature")
        under_quorum = restore(standby, "alternate-witness")
        del under_quorum["approvals"][self.governors[0]]
        self.assert_refused(under_quorum, "3 distinct governor approvals")

        self.certify(restore(standby, "alternate-witness"))
        authority = self.chain.state[founder_authority.FIELD]
        before_authority = before[founder_authority.FIELD]
        for field in ("identity", "generation", "policy"):
            self.assertEqual(authority[field], before_authority[field])
        self.assertEqual(self.chain.state["accounts"], before["accounts"])
        self.assertEqual(self.chain.state["governors"], before["governors"])
        self.assertIsNone(authority[founder_continuity.FIELD]["stewardship"])
        self.assertNotIn(original, authority[founder_continuity.FIELD]["designations"])

        reader = StandardNativeLedger(self.chain.genesis, StandardCrypto())
        for block in self.blocks:
            reader.commit(block)
        self.assertEqual(reader.state_commitment(), self.chain.state_commitment())

    def test_chartered_hold_resolves_after_all_activation_windows_expire(self):
        self.charter()
        self.decide("veto", self.payment(amount=50))
        original = self.new_designation(self.successor, "contingency-witness", "succession",
                                        ["death", "retirement"], through=6,
                                        post_window_witness="after-window-witness")
        standby = self.new_designation("alternate-successor", "alternate-witness", "succession",
                                       ["death"], priority=1, through=6,
                                       post_window_witness="after-window-standby")
        unrelated = self.new_designation("steward", "steward-witness", "succession", ["retirement"],
                                         priority=1, through=6, post_window_witness="after-window-unrelated")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.assert_refused(self.continuity_decision(founder_continuity.HOLD, original, "contingency-witness",
                                                    case=None), "exact event")
        self.certify(self.continuity_decision(founder_continuity.HOLD, original, "contingency-witness",
                                             case=None, event="death"))
        self.assertEqual(self.chain.height, 6)
        before_authority = self.chain.state[founder_authority.FIELD]
        case = before_authority[founder_continuity.FIELD]["dispute"]["case"]

        def resolve(designation, witness, *, case_id=case):
            return self.continuity_decision(founder_continuity.RESOLVE, designation, witness, case=case_id)

        stale = resolve(original, "after-window-witness")
        self.certify(self.spending_envelope(self.payment(source="founder", amount=2), committee=False))
        self.assert_refused(stale, "exact certified predecessor")
        self.assert_refused(resolve(original, "after-window-witness", case_id=original), "exact held contingency case")
        self.assert_refused(resolve(unrelated, "after-window-unrelated"), "witness for the held contingency")
        self.assert_refused(resolve(original, self.governors[0]), "invalid cryptographic signature")
        self.assert_refused(resolve(original, "contingency-witness"), "invalid cryptographic signature")
        self.assert_refused(self.activate_designation(original, "after-window-witness", self.successor,
                                                      event="death"), "separate certified resolution")
        before_accounts = self.chain.state["accounts"]
        self.certify(resolve(standby, "after-window-standby"))
        authority = self.chain.state[founder_authority.FIELD]
        self.assertIsNone(authority[founder_continuity.FIELD]["dispute"])
        for field in ("identity", "policy", "generation", "vetoes", "permits"):
            self.assertEqual(authority[field], before_authority[field])
        self.assertEqual(self.chain.state["accounts"], before_accounts)
        self.assertEqual(sum(row["balance"] for row in before_accounts.values()), sov_constitution.OPENING_ATOMS)
        self.assert_refused(self.activate_designation(original, "after-window-witness", self.successor,
                                                      event="death"), "outside their certified window")
        self.assert_refused(self.continuity_decision(founder_continuity.HOLD, original, "after-window-witness",
                                                    case=None, event="death"), "outside their certified window")
        self.assert_refused(self.spending_envelope(self.payment(amount=50)), "veto")
        reader = StandardNativeLedger(self.genesis, StandardCrypto())
        for block in self.blocks:
            reader.commit(block)
        self.assertEqual(reader.state_commitment(), self.chain.state_commitment())

    def test_chartered_expired_stewardship_can_restore_only_the_proven_incumbent(self):
        self.charter()
        self.certify(self.spending_envelope(self.payment(source="founder", payee="fees", amount=500),
                                            committee=False))
        payment = self.payment(source="fees", amount=100)
        standing = {**payment, "payload": {**payment["payload"], "amount": 50}}
        self.decide("authorize", standing)
        designation = self.new_designation("steward", "steward-witness", "stewardship", ["temporary-incapacity"],
                                           through=6, payments=[payment], post_window_witness="after-window-witness")
        self.certify(self.activate_designation(designation, "steward-witness", "steward", event="temporary-incapacity"))
        self.certify(self.control({
            "decision": founder_continuity.AUTHORIZE, "parent": self.chain.tip, "designation": designation,
            "action": payment, "evidence": self.evidence, "through_height": 6,
        }, signed_by="steward"))
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        self.assertEqual(self.chain.height, 6)

        def restore(witness, *, incumbent=self.founder):
            return self.continuity_decision(founder_continuity.RESTORE, designation, witness,
                                            recipient=incumbent, case=designation)

        self.assert_refused(restore("steward-witness"), "invalid cryptographic signature")
        self.assert_refused(restore("after-window-witness", incumbent="steward"), "invalid cryptographic signature")
        insufficient_quorum = restore("after-window-witness")
        del insufficient_quorum["approvals"][self.governors[0]]
        self.assert_refused(insufficient_quorum, "3 distinct governor approvals")
        self.assert_refused(self.spending_envelope(payment), "effective certified founder approval")
        self.certify(restore("after-window-witness"))
        authority = self.chain.state[founder_authority.FIELD]
        self.assertEqual((authority["identity"], authority["generation"]), (self.founder, 1))
        self.assertIsNone(authority[founder_continuity.FIELD]["stewardship"])
        self.assertEqual(len(authority["permits"]), 1)
        self.certify(self.spending_envelope(standing))
        self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()),
                         sov_constitution.OPENING_ATOMS)
        reader = StandardNativeLedger(self.genesis, StandardCrypto())
        for block in self.blocks:
            reader.commit(block)
        self.assertEqual(reader.state_commitment(), self.chain.state_commitment())

    def test_chartered_expired_dispute_without_lawful_witness_stays_held(self):
        self.charter()
        with self.assertRaisesRegex(ledger.LedgerError, "recipient and witnesses require distinct credentials"):
            self.new_designation(self.successor, "contingency-witness", "succession", ["death"], through=2,
                                 post_window_witness="contingency-witness")
        designation = self.new_designation(self.successor, "contingency-witness", "succession", ["death"], through=2)
        self.certify(self.continuity_decision(founder_continuity.HOLD, designation, "contingency-witness", case=None))
        self.assertEqual(self.chain.height, 2)
        self.certify(self.spending_envelope(self.payment(source="founder", amount=1), committee=False))
        authority = self.chain.state[founder_authority.FIELD]
        case = authority[founder_continuity.FIELD]["dispute"]["case"]
        self.assert_refused(self.continuity_decision(founder_continuity.RESOLVE, designation,
                                                    "contingency-witness", case=case), "outside their certified window")
        self.assert_refused(self.control({"decision": "resume"}, committee=True), "active undisputed holder")
        reader = StandardNativeLedger(self.genesis, StandardCrypto())
        for block in self.blocks:
            reader.commit(block)
        self.assertEqual(reader.state_commitment(), self.chain.state_commitment())

    def test_chartered_same_holder_rekey_preserves_other_designations(self):
        self.charter()
        succession = self.new_designation(self.successor, "contingency-witness", "succession", ["retirement"])
        recovery = self.new_designation("rotated-founder", "alternate-witness", "recovery",
                                        ["credential-compromise"], identity=self.founder)
        self.certify(self.activate_designation(recovery, "alternate-witness", "rotated-founder",
                                                event="credential-compromise"))
        authority = self.chain.state[founder_authority.FIELD]
        self.assertEqual((authority["identity"], authority["generation"]), (self.founder, 2))
        self.assertEqual(set(authority[founder_continuity.FIELD]["designations"]), {succession})
        self.assert_refused(self.activate_designation(succession, "contingency-witness", self.successor,
                                                      event="retirement"), "invalid cryptographic signature")
        self.certify(self.activate_designation(succession, "rotated-founder", self.successor, event="retirement"))
        self.assertEqual(self.chain.state[founder_authority.FIELD]["identity"], self.successor)

    def test_designated_successor_can_recover_without_current_key_after_public_replay(self):
        self.decide("veto", self.payment(amount=50))
        self.decide("authorize", self.payment(amount=100))
        designation = self.designate(self.successor, self.successor, delay=3)
        self.assert_refused(self.recovery(designation, key_name=self.successor), "outside its certified activation window")
        ordinary = self.spending_envelope(self.payment(source="founder", amount=7), committee=False)
        self.certify(ordinary)
        stale = self.control({"decision": "resume"})
        self.assert_refused(self.recovery(designation, key_name=self.successor, committee=False), "governor approvals")
        self.assert_refused(self.recovery(designation, key_name=self.successor, witness=self.governors[0]),
                            "invalid cryptographic signature")
        self.assert_refused(self.recovery(designation, key_name="rotated-founder"), "invalid cryptographic signature")
        private = self.chain.state["accounts"]["founder"]
        self.certify(self.recovery(designation, key_name=self.successor))
        recovered = self.chain.state[founder_authority.FIELD]
        self.assertEqual(recovered["identity"], self.successor)
        self.assertEqual(recovered["generation"], 2)
        self.assertEqual(recovered["permits"], {})
        self.assertNotIn("contingency", recovered)
        self.assert_refused(stale, "generation, nonce or holder")
        self.assert_refused(self.spending_envelope(self.payment(amount=50)), "veto")
        self.assertEqual(self.chain.state["accounts"]["founder"], private)
        self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()), 10**18)
        cold = StandardNativeLedger(self.genesis, StandardCrypto())
        for signed_block in self.blocks:
            cold.commit(signed_block)
        self.assertEqual(cold.state_commitment(), self.chain.state_commitment())

    def test_same_holder_recovery_and_revocation_of_old_credentials(self):
        designation = self.designate(self.founder, "rotated-founder")
        self.certify(self.recovery(designation, key_name="rotated-founder"))
        self.assertEqual(self.chain.state[founder_authority.FIELD]["identity"], self.founder)
        self.assert_refused(self.control({"decision": "suspend"}), "invalid cryptographic signature")
        self.certify(self.control({"decision": "suspend"}, signed_by="rotated-founder"))
        sponsor = self.chain.transaction("sponsor_account", "founder",
            {"account": "rekey-elsewhere", "amount": 0, "policy": self.policies[self.founder]})
        self.assert_refused(self.spending_envelope(sponsor, committee=False),
                            "key is reserved for constitutional founder authority")

    def test_expired_contingency_confers_no_authority(self):
        designation = self.designate(self.successor, self.successor, duration=0)
        ordinary = self.spending_envelope(self.payment(source="founder", amount=3), committee=False)
        self.certify(ordinary)
        self.assert_refused(self.recovery(designation, key_name=self.successor), "outside its certified activation window")
        self.assertEqual(self.chain.state[founder_authority.FIELD]["identity"], self.founder)

    def test_contingency_reserves_credentials_and_can_be_canceled(self):
        designation = self.designate(self.successor, self.successor)
        account = self.chain.transaction("sponsor_account", "founder",
            {"account": self.successor, "amount": 0, "policy": self.policies["rotated-founder"]})
        self.assert_refused(self.spending_envelope(account, committee=False), "identity is reserved")
        other = self.chain.transaction("sponsor_account", "founder",
            {"account": "other-holder", "amount": 0, "policy": self.policies[self.successor]})
        self.assert_refused(self.spending_envelope(other, committee=False), "key is reserved")
        self.certify(self.control({"decision": "cancel_contingency", "designation": designation}))
        self.assert_refused(self.recovery(designation, key_name=self.successor), "no matching certified founder contingency")

    def test_checkpoint_witnesses_are_separate_from_current_and_contingent_founder_roles(self):
        founder_keys = set(self.policies[self.founder]["keys"].values())
        with self.assertRaisesRegex(history.HistoryError, "reused by a ledger role"):
            history._check_no_role_overlap(self.chain.state, founder_keys)

        fixture = SealingFixture(self.chain, self.validators, self.keys)
        fixture.include(self.control({
            "decision": "designate_contingency",
            "identity": self.successor,
            "policy": ledger.make_policy(self.keys[self.successor].values(), version=2),
            "witness_policy": self.policies["contingency-witness"],
            "evidence": self.evidence,
            "not_before": 2,
            "through_height": 8,
        }, proof_by=self.successor, committee=True))
        self.chain = fixture.ledger
        designation = self.chain.state[founder_authority.FIELD]["contingency"]["id"]
        fixture.include(self.control({"decision": "cancel_contingency", "designation": designation}))
        self.assertNotIn("contingency", fixture.ledger.state[founder_authority.FIELD])

        def read_seal(height):
            return fixture.seals[height - 1]

        for identity in (self.successor, "contingency-witness"):
            with self.subTest(identity=identity):
                keys = set(self.policies[identity]["keys"].values())
                with closing(NativeHistory(self.genesis, self.chain.chain_id, read_seal,
                                           retain_blocks=False, backend=self.crypto, witness_keys=keys)) as replay:
                    with self.assertRaisesRegex(history.HistoryError, "reused by a ledger role"):
                        replay.advance(fixture.ledger.height, fixture.ledger.tip)
                    self.assertEqual(replay.ledger.height, 0)
        independent_keys = set(self.policies["rotated-founder"]["keys"].values())
        with closing(NativeHistory(self.genesis, self.chain.chain_id, read_seal, retain_blocks=False,
                                   backend=self.crypto, witness_keys=independent_keys)) as replay:
            accepted, _ = replay.advance(fixture.ledger.height, fixture.ledger.tip)
            self.assertEqual(accepted.state_commitment(), fixture.ledger.state_commitment())

    def test_institutional_enrollment_requires_custodian_and_independent_quorum(self):
        name = "rotated-founder"
        new = self.chain.transaction("sponsor_account", "founder",
                                     {"account": name, "amount": 0, "policy": self.policies[name]})
        self.certify(self.spending_envelope(new, committee=False, proof=self.sign(name, ledger.proof_message(new))))
        declare = {"decision": "enroll_institution", "account": name, "evidence": self.evidence}
        self.assert_refused(self.control(declare, committee=True), "requires every new key")
        self.assert_refused(self.control(declare, proof_by=name), "distinct governor approvals")
        self.certify(self.control(declare, proof_by=name, committee=True))
        grant = self.payment(source="founder", payee=name, amount=900)
        self.certify(self.spending_envelope(grant, committee=False))
        self.assert_refused(self.spending_envelope(self.payment(source=name)), "effective certified founder approval")

    def test_genesis_requires_exact_allocation_bindings_and_founder_consent(self):
        changed = deepcopy(self.genesis)
        changed["accounts"]["treasury"]["balance"] += 1
        changed["accounts"]["founder"]["balance"] -= 1
        with self.assertRaisesRegex(ledger.LedgerError, "exact opening supply and allocation"):
            StandardNativeLedger(changed, self.crypto)
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "chain_id": self.chain.chain_id,
                     "genesis": self.genesis, "ports": dict(zip(self.validators, range(18000, 18004), strict=True))}
        roles = [("validator", name) for name in self.validators] + [("governor", name) for name in self.governors]
        roles += [("owner", name) for name in self.genesis["accounts"]]
        approvals = []
        for role, identity in [*roles, ("founder", self.founder)]:
            statement = genesis_ceremony.statement(self.chain, candidate, role, identity)
            signatures = self.sign(identity, genesis_ceremony.DOMAIN + codec.canonical(statement))
            approvals.append({"statement": statement, "signatures": signatures})
        bundle = {"chain_id": self.chain.chain_id, "ports": candidate["ports"], "approvals": approvals[:-1]}
        with self.assertRaisesRegex(ValueError, "constitutional founder must attest"):
            genesis_ceremony.verify_native_consents(self.chain, bundle)
        genesis_ceremony.verify_native_consents(self.chain, {**bundle, "approvals": approvals})
