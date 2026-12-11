"""Valueless, local certification of the dynamic native roster verifier."""

from copy import deepcopy
import unittest

from cryptogenesis import codec, dynamic_roster_policy, dynamic_sov_roster, financial_gate, founder_authority
from cryptogenesis import governance, ledger, reserve_mandates, roster_funding, wallet
from cryptogenesis.sov_constitution import EVIDENCE, OPENING_ATOMS, ROSTER_BUDGET
from qualification.distributed_peer import leader, signed_message
from qualification.live_admission import _wire_intent
from qualification.native_history import NativeHistory
from qualification.unified_network import SUSTAINED_SEAL_FORMAT
from qualification.unified_rules import Routes, StandardNativeLedger, live_intents
from tests import test_sov_constitution


class DynamicSovRosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_sov_constitution.ConstitutionalFoundingTests.setUpClass()

    def setUp(self):
        fixture = test_sov_constitution.ConstitutionalFoundingTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.baseline, _, _, _ = fixture.chartered_founder_genesis()
        self.fixture = fixture
        self.keys = dict(fixture.keys)
        self.genesis = self.baseline.genesis
        self.genesis.update(validator_capacity=ledger.SOV_DYNAMIC_ROSTER_PROFILE,
                            validator_roster_review=deepcopy(fixture.policy))
        for name in ("entrant", "successor", "new-validator-0", "new-payee", "alternate-payee"):
            self.keys[name] = wallet.new_keys(fixture.crypto, ledger.PQ_ONLY_ALGORITHMS)
        for name in ("new-payee", "alternate-payee"):
            self.genesis["accounts"][name] = {"balance": 0, "policy": self.policy(name)}
        self.chain = StandardNativeLedger(self.genesis, fixture.crypto)
        self.seals = []

    def policy(self, name, version=1):
        return ledger.make_policy(self.keys[name].values(), threshold=2, version=version)

    def sign(self, name, message):
        return wallet.sign_message(self.fixture.crypto, self.keys[name], message)

    def certify(self, transaction, signers=None):
        parent = self.chain
        body = parent.prepare_block([transaction])
        roster = sorted(parent.state["validators"])
        seats = roster[:parent.quorum] if signers is None else signers
        certificate = {name: self.sign(name, parent.finality_message(body)) for name in seats}
        block = {"body": body, "certificate": certificate}
        rules = Routes(parent, [body], prepared_timeouts=True)
        commitment = rules.proposals[0]
        proposer = leader(roster, 0, body["height"])
        announcement = {"kind": "proposal", "validator": proposer, "round": 0, "proposal": commitment, "prior": -1}
        announcement["signatures"] = self.sign(proposer, signed_message(rules, announcement))
        proofs = {}
        for phase in ("prevote", "precommit"):
            signatures = {name: self.sign(name, signed_message(rules, {
                "kind": phase, "validator": name, "round": 0, "proposal": commitment,
            })) for name in seats}
            proofs[phase + "s"] = {"round": 0, "phase": phase, "proposal": commitment, "signatures": signatures}
        seal = {"format": SUSTAINED_SEAL_FORMAT, "anchor": rules.anchor, "proposal": announcement, **proofs,
                "timeouts": [], "prior_prevotes": None, "native_block": block,
                "candidates": [body], "lock_observations": []}
        self.seals.append(codec.canonical(seal, max_bytes=parent.round_envelope_budget))
        parent.commit(block)
        return block

    def scope(self, change, roster):
        operators = {name: {"routine_cost_atoms": "6", "recovery_cost_atoms": "2", "reserve_cap_atoms": "0"}
                     for name in roster}
        budget = {"schema": ROSTER_BUDGET, "chain_id": self.chain.chain_id, "reserve_mandate": None,
                  "evidence": {field: codec.digest("budget-fixture", field) for field in EVIDENCE},
                  "transition": [], "steady_state": {
                      "interval": "steady", "gross_fee_floor_atoms": "10000", "operators": operators,
                  }}
        payload = {"change": change, "topology_sha256": "a" * 64,
                   "review_evidence": codec.digest("roster-fixture", change), "budget": budget}
        if dynamic_roster_policy.FIELD in self.genesis:
            payload[dynamic_roster_policy.OPERATORS] = self.operator_evidence(roster)
        return payload

    def add_scope(self):
        change = {"kind": "add", "operator": "entrant", "payee": "new-payee", "policy": self.policy("entrant")}
        return self.scope(change, (*self.fixture.validators, "entrant"))

    def authorize(self, action, decision="authorize"):
        payload = {"decision": decision, "action": action, "evidence": codec.digest("founder-fixture", action)}
        if decision == "authorize":
            payload["through_height"] = action["valid_until"]
        founder = self.fixture.founder_policy["identity"]
        body = self.chain.transaction(founder_authority.KIND, founder, payload)
        return self.certify(ledger.envelope(body, signatures=self.sign(founder, founder_authority.message(body))))

    def request(self, payload, valid_for=20):
        return governance.prepare_request(self.chain, ledger.SOV_DYNAMIC_ROSTER_OPERATION, payload, valid_for=valid_for)

    def proofs(self, body, incoming=None, payee=None):
        requirements = self.chain.governance_requirements(body)
        next_roles = list(requirements["next_validators"])
        quorum = 2 * len(next_roles) // 3 + 1
        change = body["payload"]["change"]
        candidate = change.get("incoming", change.get("operator"))
        signer = {candidate: incoming} if incoming else {}

        def signed(name, purpose):
            return self.sign(name, dynamic_sov_roster.message(self.chain, body, purpose))

        return {"parent": self.chain.tip,
                "handoff": {name: signed(signer.get(name, name), "handoff") for name in next_roles[:quorum]},
                "review": {name: signed(name, "review") for name in self.fixture.authorities[:3]},
                "possession": signed(incoming, "possession") if incoming else {},
                "payee": signed(payee, "payee") if payee else {}}

    def envelope(self, body, proof):
        return ledger.envelope(body, proof=proof, approvals={
            name: self.sign(name, ledger.tx_message(body)) for name in list(self.chain.state["governors"])[:3]
        })

    def approved_request(self, payload):
        body = self.request(payload)["transaction"]
        self.authorize(body)
        request = self.request(payload, body["valid_until"] - self.chain.height)
        self.assertEqual(request["transaction"], body)
        return request

    def change(self, payload, incoming=None, payee=None):
        body = self.approved_request(payload)["transaction"]
        return self.certify(self.envelope(body, self.proofs(body, incoming, payee)))

    @staticmethod
    def operator_evidence(roster):
        return {name: {label: codec.digest("reviewed-operator-fixture", [name, label]) for label in
                       ("eligibility", "custody", "fault_domain", "transport")} for name in roster}

    def governed_profile(self, *, maximum, gap=0):
        policy = {"schema": dynamic_roster_policy.SCHEMA, "version": 1, "minimum_active": 4,
                  "maximum_active": maximum, "minimum_fault_domains": 4, "minimum_membership_block_gap": gap,
                  "eligibility_rules": codec.digest("roster-policy-fixture", "reviewed operator criteria")}
        self.genesis[dynamic_roster_policy.FIELD] = {
            "policy": policy, dynamic_roster_policy.OPERATORS: self.operator_evidence(self.fixture.validators),
        }
        self.chain = StandardNativeLedger(self.genesis, self.fixture.crypto)
        return policy

    def scheduled_policy(self, policy, *, height):
        state = self.chain.state
        change = {"kind": dynamic_roster_policy.STAGE, "policy": policy, "effective_height": height,
                  "effective_epoch": state[dynamic_roster_policy.FIELD]["policy_epoch"] + 1}
        return self.scope(change, state["validators"])

    def funded_profile(self, *, through=25, opt_in=True):
        if opt_in:
            self.genesis[roster_funding.FIELD] = roster_funding.PROFILE
        mandate = self.genesis["founder_authority"]["reserve_mandates"]["network-security"]
        mandate.update(recipients=["alternate-payee", "new-payee", "payee-3"], total_atoms=45,
                       per_payment_atoms=45, through_height=through)
        self.chain = StandardNativeLedger(self.genesis, self.fixture.crypto)

    def reserve_support(self, payload, operator, *, due, amount):
        budget = payload["budget"]
        mandate = self.chain.state["founder_authority"]["reserve_mandates"]["network-security"]
        budget["reserve_mandate"] = mandate["id"]
        operators = {name: {"routine_cost_atoms": "0", "recovery_cost_atoms": "0", "reserve_cap_atoms": "0"}
                     for name in budget["steady_state"]["operators"]}
        operators[operator] = {"routine_cost_atoms": str(amount), "recovery_cost_atoms": "0",
                               "reserve_cap_atoms": str(amount)}
        budget["transition"] = [{"interval": "support", "gross_fee_floor_atoms": "0", "payment_height": due,
                                 "operators": operators}]
        return payload

    def reserve_transfer(self, amount, *, payee="payee-3", liability=None):
        payload = {"to": payee, "amount": amount}
        if liability is not None:
            payload[roster_funding.PAYMENT_FIELD] = liability
        body = self.chain.transaction("transfer", "network-security", payload)
        message = ledger.tx_message(body)
        return ledger.envelope(body, signatures=self.sign("network-security", message), approvals={
            name: self.sign(name, message) for name in list(self.chain.state["governors"])[:3]
        })

    def founder_control(self, decision):
        founder = self.fixture.founder_policy["identity"]
        body = self.chain.transaction(founder_authority.KIND, founder, decision)
        return self.certify(ledger.envelope(body, signatures=self.sign(founder, founder_authority.message(body))))

    def test_outstanding_roster_support_survives_retirement_and_blocks_overlap(self):
        self.funded_profile()
        opening = self.chain.state["accounts"]["network-security"]["balance"]
        self.change(self.reserve_support(self.add_scope(), "validator-3", due=5, amount=12),
                    incoming="entrant", payee="new-payee")
        current = self.chain.state
        liability, commitment = next(iter(current[roster_funding.FIELD]["outstanding"].items()))
        self.assertEqual(current["validator_roster_scope"]["budget"], commitment["budget"])
        self.assertEqual(opening, current["accounts"]["network-security"]["balance"])
        self.assertEqual((12, 9, 5, "payee-3"),
                         (commitment["amount"], commitment["fee"], commitment["due_height"], commitment["recipient"]))

        retirement = {"kind": "retire", "operator": "validator-3"}
        survivors = [name for name in current["validators"] if name != "validator-3"]
        overlap = self.reserve_support(self.scope(retirement, survivors), "entrant", due=8, amount=18)
        with self.assertRaisesRegex(ledger.LedgerError, "earlier native roster funding commitments are still outstanding"):
            self.request(overlap)
        with self.assertRaisesRegex(ledger.LedgerError, "mandate capacity committed"):
            self.chain.prepare_block([self.reserve_transfer(17)])
        with self.assertRaisesRegex(ledger.LedgerError, "liability is not yet due"):
            self.chain.prepare_block([self.reserve_transfer(12, liability=liability)])
        self.assertEqual(current, self.chain.state)

        self.change(self.scope(retirement, survivors))
        self.assertEqual({liability: commitment}, self.chain.state[roster_funding.FIELD]["outstanding"])
        self.assertNotIn("validator-3", self.chain.state["validator_payees"])
        with self.assertRaisesRegex(ledger.LedgerError, "differs from the exact native roster liability"):
            self.chain.prepare_block([self.reserve_transfer(11, liability=liability)])
        incomplete = self.reserve_transfer(12, liability=liability)
        del incomplete["signatures"][ledger.PQ_ONLY_ALGORITHMS[0]]
        with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct active signature families"):
            self.chain.prepare_block([incomplete])
        self.certify(self.reserve_transfer(12, liability=liability))
        state = self.chain.state
        self.assertEqual(({}, 1), (state[roster_funding.FIELD]["outstanding"], state[roster_funding.FIELD]["settled_count"]))
        self.assertIsNotNone(state[roster_funding.FIELD]["settled_commitment"])
        self.assertEqual(opening - 21, state["accounts"]["network-security"]["balance"])
        self.assertEqual(12, state["accounts"]["payee-3"]["balance"])
        with self.assertRaisesRegex(ledger.LedgerError, "does not name an outstanding native roster liability"):
            self.chain.prepare_block([self.reserve_transfer(12, liability=liability)])

        replacement = {"kind": "replace", "operator": "validator-2", "incoming": "successor",
                       "policy": self.policy("successor"), "payee": "alternate-payee"}
        next_roster = ["successor" if name == "validator-2" else name for name in survivors]
        self.change(self.reserve_support(self.scope(replacement, next_roster), "successor", due=8, amount=4),
                    incoming="successor", payee="alternate-payee")
        self.assertEqual(1, len(self.chain.state[roster_funding.FIELD]["outstanding"]))
        observer = NativeHistory(self.genesis, self.chain.chain_id, lambda height: codec.loads(self.seals[height - 1]),
                                 retain_blocks=False, backend=self.fixture.crypto)
        self.addCleanup(observer.close)
        rebuilt, _ = observer.advance(self.chain.height, self.chain.tip)
        self.assertEqual(self.chain.state_commitment(), rebuilt.state_commitment())

    def test_overdue_support_retains_its_exact_identity_after_mandate_refresh(self):
        self.funded_profile(through=3)
        self.change(self.reserve_support(self.add_scope(), "validator-3", due=3, amount=12),
                    incoming="entrant", payee="new-payee")
        liability, original = next(iter(self.chain.state[roster_funding.FIELD]["outstanding"].items()))
        payment = self.chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 17})
        self.certify(ledger.envelope(payment, signatures=self.sign("founder", ledger.tx_message(payment))))
        with self.assertRaisesRegex(ledger.LedgerError, "outside its certified window"):
            self.chain.prepare_block([self.reserve_transfer(12, liability=liability)])

        old_mandate = self.chain.state["founder_authority"]["reserve_mandates"]["network-security"]
        terms = {**old_mandate["terms"], "from_height": 5, "through_height": 24}
        self.founder_control({"decision": reserve_mandates.SET, "role": "network-security",
                              "predecessor": old_mandate["id"], "expected_spent_atoms": 0, "terms": terms})
        fresh = self.chain.state["founder_authority"]["reserve_mandates"]["network-security"]
        self.assertNotEqual(fresh["id"], original["mandate"])
        self.assertEqual({liability: original}, self.chain.state[roster_funding.FIELD]["outstanding"])
        attempted = self.reserve_transfer(12, liability=liability)["body"]
        self.authorize(attempted, decision="veto")
        with self.assertRaisesRegex(ledger.LedgerError, "active.*veto|veto or institutional suspension"):
            self.chain.prepare_block([self.reserve_transfer(12, liability=liability)])
        self.founder_control({"decision": "withdraw_veto",
                              "effect": founder_authority._effect_id(founder_authority._effect(attempted,
                                                                                             reserve_profile=True))})
        self.certify(self.reserve_transfer(12, liability=liability))
        self.assertEqual({}, self.chain.state[roster_funding.FIELD]["outstanding"])

    def test_legacy_dynamic_funding_retains_its_existing_payload_and_state_shape(self):
        self.funded_profile(opt_in=False)
        self.change(self.reserve_support(self.add_scope(), "validator-3", due=5, amount=12),
                    incoming="entrant", payee="new-payee")
        self.assertNotIn(roster_funding.FIELD, self.chain.state)
        with self.assertRaisesRegex(ledger.LedgerError, "transfer payload has missing or unexpected fields"):
            self.chain.prepare_block([self.reserve_transfer(12, liability=codec.digest("legacy-control", "missing"))])

    def test_governed_policy_activates_at_certified_height_and_preserves_replay(self):
        initial = self.governed_profile(maximum=5)
        chain_id = self.chain.chain_id
        self.change(self.add_scope(), incoming="entrant", payee="new-payee")
        self.assertEqual(5, self.chain.validator_count)
        narrow = {**initial, "version": 2, "maximum_active": 4}
        with self.assertRaisesRegex(ledger.LedgerError, "outside the governed seat bounds"):
            self.request(self.scheduled_policy(narrow, height=self.chain.height + 3))

        retiring = "validator-3"
        survivors = [name for name in self.chain.state["validators"] if name != retiring]
        self.change(self.scope({"kind": "retire", "operator": retiring}, survivors))
        self.assertEqual(4, self.chain.validator_count)
        activation = self.chain.height + 3
        self.change(self.scheduled_policy(narrow, height=activation))
        record = self.chain.state[dynamic_roster_policy.FIELD]
        self.assertEqual(1, record["active"]["version"])
        self.assertEqual(activation, record["pending"]["effective_height"])
        self.assertEqual(0, record["policy_epoch"])

        add = {"kind": "add", "operator": "successor", "payee": "alternate-payee", "policy": self.policy("successor")}
        with self.assertRaisesRegex(ledger.LedgerError, "outside the governed seat bounds"):
            self.request(self.scope(add, [*survivors, "successor"]))
        self.assertEqual(1, self.chain.state[dynamic_roster_policy.FIELD]["active"]["version"])
        payment = self.chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 27})
        self.certify(ledger.envelope(payment, signatures=self.sign("founder", ledger.tx_message(payment))))
        record = self.chain.state[dynamic_roster_policy.FIELD]
        self.assertEqual((2, 1, activation), (record["active"]["version"], record["policy_epoch"], record["activated_height"]))
        self.assertIsNone(record["pending"])
        self.assertEqual(chain_id, self.chain.chain_id)
        self.assertEqual(OPENING_ATOMS, sum(row["balance"] for row in self.chain.state["accounts"].values()))
        observer = NativeHistory(self.genesis, chain_id, lambda height: codec.loads(self.seals[height - 1]),
                                 retain_blocks=False, backend=self.fixture.crypto)
        self.addCleanup(observer.close)
        rebuilt, _ = observer.advance(self.chain.height, self.chain.tip)
        self.assertEqual(self.chain.state_commitment(), rebuilt.state_commitment())

    def test_governed_pace_and_operator_review_apply_to_proposed_result(self):
        self.governed_profile(maximum=5, gap=6)
        payload = self.add_scope()
        evidence = payload[dynamic_roster_policy.OPERATORS]
        reserved = evidence["entrant"].copy()
        del evidence["entrant"]["custody"]
        with self.assertRaisesRegex(ledger.LedgerError, "reviewed operator eligibility"):
            self.request(payload)
        evidence["entrant"] = {**reserved, "fault_domain": evidence["validator-0"]["fault_domain"]}
        with self.assertRaisesRegex(ledger.LedgerError, "fault budget"):
            self.request(payload)
        self.change(self.add_scope(), incoming="entrant", payee="new-payee")
        before = self.chain.state_commitment()
        survivors = [name for name in self.chain.state["validators"] if name != "validator-3"]
        with self.assertRaisesRegex(ledger.LedgerError, "earlier than the certified policy allows"):
            self.request(self.scope({"kind": "retire", "operator": "validator-3"}, survivors))
        self.assertEqual(before, self.chain.state_commitment())

    def test_pending_bounds_can_be_cancelled_through_the_same_quorums(self):
        initial = self.governed_profile(maximum=6)
        candidate = {**initial, "version": 2, "maximum_active": 4}
        self.change(self.scheduled_policy(candidate, height=8))
        with self.assertRaisesRegex(ledger.LedgerError, "outside the governed seat bounds"):
            self.request(self.add_scope())
        roster = self.chain.state["validators"]
        wrong = {"kind": dynamic_roster_policy.CANCEL, "version": 2, "effective_epoch": 2}
        with self.assertRaisesRegex(ledger.LedgerError, "does not name the current staged roster policy"):
            self.request(self.scope(wrong, roster))
        self.change(self.scope({**wrong, "effective_epoch": 1}, roster))
        self.assertIsNone(self.chain.state[dynamic_roster_policy.FIELD]["pending"])
        self.change(self.add_scope(), incoming="entrant", payee="new-payee")
        self.assertEqual(5, self.chain.validator_count)

    def test_add_retire_replace_rotate_keep_one_chain_and_replay(self):
        initial_chain_id = self.chain.chain_id
        original_accounts = self.chain.state["accounts"]
        pending = self.chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 23})
        pending_payment = ledger.envelope(pending, signatures=self.sign("founder", ledger.tx_message(pending)))

        request = self.approved_request(self.add_scope())
        reviewed = governance.inspect_request(self.chain, request)
        proof = self.proofs(request["transaction"], incoming="entrant", payee="new-payee")
        fragments = []
        for name in list(self.chain.state["governors"])[:3]:
            path = self.fixture.root / f"{name}.json"
            wallet.save_wallet(path, self.keys[name])
            for algorithm in ledger.PQ_ONLY_ALGORITHMS:
                fragments.append(governance.sign_request(self.chain, request, reviewed["request_id"],
                                                         path, name, algorithm))
        transaction = governance.combine_fragments(
            self.chain, request, reviewed["request_id"], fragments, roster_proof=proof,
        )
        body = self.chain.prepare_block([transaction])
        with self.assertRaisesRegex(ledger.LedgerError, "outside governed live admission"):
            live_intents(self.chain, body, standard=True, governed=True)
        with self.assertRaisesRegex(ledger.LedgerError, "outside standard live admission"):
            _wire_intent(transaction, governed=True, standard=True)
        addition = self.certify(transaction)
        self.assertNotIn("entrant", addition["certificate"])
        self.assertEqual(self.chain.state["accounts"], original_accounts)
        self.assertEqual((5, 4), (self.chain.validator_count, self.chain.quorum))
        validators = list(self.chain.state["validators"])
        self.certify(pending_payment, signers=[*validators[:3], "entrant"])
        settled = self.chain.state["accounts"]
        self.assertEqual(1, settled["founder"]["nonce"])
        self.assertGreaterEqual(settled["payee-0"]["balance"], 23)

        departing = "validator-3"
        survivors = [name for name in validators if name != departing]
        self.change(self.scope({"kind": "retire", "operator": departing}, survivors))
        self.assertIn(departing, self.chain.state["retired_validators"])
        self.assertEqual((4, 3), (self.chain.validator_count, self.chain.quorum))

        outgoing = "validator-2"
        replacement = {"kind": "replace", "operator": outgoing, "incoming": "successor",
                       "policy": self.policy("successor"), "payee": "alternate-payee"}
        next_roster = [name for name in survivors if name != outgoing] + ["successor"]
        self.change(self.scope(replacement, next_roster), incoming="successor", payee="alternate-payee")
        self.assertIn(outgoing, self.chain.state["retired_validators"])
        self.assertEqual("alternate-payee", self.chain.state["validator_payees"]["successor"])

        old_keys = self.chain.state["validators"]["validator-0"]["keys"]
        rotation = {"kind": "rotate", "operator": "validator-0", "policy": self.policy("new-validator-0", version=2)}
        self.change(self.scope(rotation, next_roster), incoming="new-validator-0")
        self.assertEqual(2, self.chain.state["validators"]["validator-0"]["version"])
        retired_keys = {codec.digest("revoked-validator-key", key) for key in old_keys.values()}
        self.assertTrue(retired_keys.issubset(self.chain.state["revoked_validator_keys"]))
        self.assertEqual(initial_chain_id, self.chain.chain_id)
        self.assertEqual(settled, self.chain.state["accounts"])
        self.assertEqual(OPENING_ATOMS, sum(row["balance"] for row in settled.values()))
        self.assertEqual(4, self.chain.state["validator_roster_scope"]["epoch"])
        with self.assertRaises(ledger.LedgerError):
            self.chain.prepare_block([transaction])

        next_payment = self.chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 11})
        signed_payment = ledger.envelope(
            next_payment, signatures=self.sign("founder", ledger.tx_message(next_payment)),
        )
        proposal = self.chain.prepare_block([signed_payment])
        old_policy_vote = {"validator": "validator-0", "block_id": ledger.block_id(proposal),
                           "signatures": self.sign("validator-0", self.chain.finality_message(proposal))}
        with self.assertRaises(ledger.LedgerError):
            self.chain.validate_vote(proposal, old_policy_vote)
        self.keys["validator-0"] = self.keys["new-validator-0"]
        self.certify(signed_payment, signers=["validator-0", "validator-1", "successor"])
        history = NativeHistory(self.genesis, self.chain.chain_id, lambda height: codec.loads(self.seals[height - 1]),
                                retain_blocks=False, backend=self.fixture.crypto)
        self.addCleanup(history.close)
        checkpoint = {"height": addition["body"]["height"], "block_id": ledger.block_id(addition["body"]),
                      "chain_id": self.chain.chain_id}
        observer, _ = history.advance(self.chain.height, self.chain.tip, checkpoint=checkpoint)
        self.assertEqual((self.chain.tip, self.chain.state_commitment()), (observer.tip, observer.state_commitment()))

    def test_governors_need_founder_permit_and_both_certified_roster_quorums(self):
        body = self.request(self.add_scope())["transaction"]
        proof = self.proofs(body, incoming="entrant", payee="new-payee")
        with self.assertRaisesRegex(ledger.LedgerError, "effective certified founder approval"):
            self.chain.prepare_block([self.envelope(body, proof)])
        self.authorize(body)
        proof = self.proofs(body, incoming="entrant", payee="new-payee")
        before = (self.chain.tip, self.chain.state_commitment())
        for part, error in (("parent", "current certified parent"), ("handoff", "distinct validator approvals"),
                            ("review", "independent financial review quorum"), ("possession", "every new key"),
                            ("payee", "every new key")):
            incomplete = deepcopy(proof)
            if part == "parent":
                incomplete[part] = self.chain.chain_id
            else:
                incomplete[part].pop(next(iter(incomplete[part])))
            with self.subTest(part=part), self.assertRaisesRegex(ledger.LedgerError, error):
                self.chain.prepare_block([self.envelope(body, incomplete)])
        candidate = self.chain.prepare_block([self.envelope(body, proof)])
        signers = list(self.chain.state["validators"])[:2]
        missing_old_quorum = {"body": candidate, "certificate": {
            name: self.sign(name, self.chain.finality_message(candidate)) for name in signers
        }}
        with self.assertRaisesRegex(ledger.LedgerError, "distinct validator approvals"):
            self.chain.commit(missing_old_quorum)
        self.assertEqual(before, (self.chain.tip, self.chain.state_commitment()))

    def test_veto_and_review_boundaries(self):
        payload = self.add_scope()
        self.authorize(self.request(payload)["transaction"], decision="veto")
        payload["topology_sha256"] = "b" * 64
        with self.assertRaisesRegex(ledger.LedgerError, "founder veto"):
            self.authorize(self.request(payload)["transaction"])
        wrong_roster = deepcopy(payload)
        del wrong_roster["budget"]["steady_state"]["operators"]["entrant"]
        with self.assertRaisesRegex(ledger.LedgerError, "budget roster"):
            self.request(wrong_roster)
        reused_identity = deepcopy(payload)
        reused_identity["change"]["operator"] = self.fixture.authorities[0]
        with self.assertRaisesRegex(ledger.LedgerError, "fresh independent identity"):
            self.request(reused_identity)

    def test_profile_fences_native_startup_and_legacy_mutations(self):
        scope = {"release_sha": self.fixture.release, "topology_sha256": self.fixture.topology, "at_unix": 100}
        with self.assertRaisesRegex(ledger.LedgerError, "separate qualified enrollment"):
            financial_gate.verify(self.chain, self.fixture.policy, {}, **scope)
        with self.assertRaisesRegex(ledger.LedgerError, "separate qualified enrollment"):
            financial_gate.inspect_founding(self.chain, self.fixture.policy, {}, **scope)
        with self.assertRaisesRegex(ledger.LedgerError, "not enrolled"):
            governance.prepare_request(self.baseline, ledger.SOV_DYNAMIC_ROSTER_OPERATION, self.add_scope())
        with self.assertRaisesRegex(ledger.LedgerError, "independently reviewed transition"):
            governance.prepare_request(self.chain, "retire_validator", {"outgoing": "validator-0"})
        alternate = deepcopy(self.genesis)
        alternate["validator_roster_review"]["authorities"]["authority-0"] = self.policy("alternate-payee")
        with self.assertRaisesRegex(ledger.LedgerError, "genesis-pinned"):
            StandardNativeLedger(alternate, self.fixture.crypto)
        alternate = {**self.genesis, "native_asset": {"symbol": "TEST", "decimals": 0}}
        with self.assertRaisesRegex(ledger.LedgerError, "separate chartered financial profile"):
            StandardNativeLedger(alternate, self.fixture.crypto)
