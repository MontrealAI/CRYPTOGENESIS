"""Certify held eligible-registry admission and voluntary exit on disposable history."""

from copy import deepcopy
import unittest

from cryptogenesis import codec, dynamic_sov_roster, financial_gate, governance, history, ledger, state_pages, wallet
from cryptogenesis import native_committee_handoff as committee
from cryptogenesis import validator_registry_governance as managed
from cryptogenesis.validator_registry import ValidatorRegistry
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from tests import test_native_committee_handoff


class ManagedRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_committee_handoff.NativeCommitteeHandoffTests.setUpClass()

    def setUp(self):
        fixture = test_native_committee_handoff.NativeCommitteeHandoffTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        roster = fixture.roster
        founders = roster.genesis["validator_economics"]["payees"]
        operators = {role: self.stable_operator(role) for role in founders}
        evidence = roster.operator_evidence(founders)
        registry = ValidatorRegistry()
        for role, payee in founders.items():
            registry = registry.add(managed.member_record(role, roster.policy(role), operators[role], evidence[role], payee))
        self.initial_registry = registry
        roster.genesis[committee.FIELD].update(
            schema=managed.SCHEMA, registry=registry.summary, maximum_committee_size=7,
            minimum_domains=4, founding_operators=operators,
        )
        del roster.genesis[committee.FIELD]["committee_size"]
        fixture.registry = registry
        fixture.payees = {**founders, "entrant": "new-payee", "successor": "alternate-payee"}
        fixture.chain = roster.chain = StandardNativeLedger(roster.genesis, roster.fixture.crypto)
        self.fixture, self.roster, self.chain = fixture, roster, roster.chain

    @staticmethod
    def stable_operator(role):
        return codec.digest("test-managed-validator-operator", role)

    def admission(self, role="entrant", *, key_holder=None, transport=None):
        registry = self.fixture.registry
        evidence = self.roster.operator_evidence([role])[role]
        pin = codec.digest("native-committee-transport-leaf-v1", codec.digest("test-validator-leaf", role))
        evidence["transport"] = pin if transport is None else transport
        change = {"kind": managed.REGISTER, "role": role, "prior_registry": registry.summary,
                  "proof": registry.prove_role(role), "signing_policy": self.roster.policy(key_holder or role),
                  "operator": self.stable_operator(role), "operator_evidence": evidence,
                  "payee": self.fixture.payees[role]}
        return self.roster.scope(change, self.chain.state["validators"])

    def exit(self, role="entrant"):
        registry = self.fixture.registry
        change = {"kind": managed.EXIT, "role": role, "prior_registry": registry.summary,
                  "proof": registry.prove_role(role), "signing_policy": self.roster.policy(role)}
        return self.roster.scope(change, self.chain.state["validators"])

    def edit_proofs(self, body, role="entrant"):
        roster = self.roster
        return {"parent": self.chain.tip, "handoff": {},
                "review": {name: roster.sign(name, dynamic_sov_roster.message(self.chain, body, "review"))
                           for name in roster.fixture.authorities[:3]},
                "possession": roster.sign(role, dynamic_sov_roster.message(self.chain, body, "possession")),
                "payee": roster.sign(self.fixture.payees[role], dynamic_sov_roster.message(self.chain, body, "payee"))}

    def admit(self, payload, *, verify_authority=False):
        change = payload["change"]
        member = managed.member_record(change["role"], change["signing_policy"], change["operator"],
                                       change["operator_evidence"], change["payee"])
        body = self.roster.approved_request(payload)["transaction"]
        proof = self.edit_proofs(body, change["role"])
        if verify_authority:
            rejected_proofs = (
                ("current certified parent", {**proof, "parent": self.chain.chain_id}),
                ("proof of possession", {**proof, "possession": {}}),
                ("invalid cryptographic signature", {**proof, "payee": self.roster.sign(
                    "alternate-payee", dynamic_sov_roster.message(self.chain, body, "payee"),
                )}),
            )
            for message, rejected in rejected_proofs:
                with self.assertRaisesRegex(ledger.LedgerError, message):
                    self.chain.prepare_block([self.roster.envelope(body, rejected)])
        block = self.roster.certify(self.roster.envelope(body, proof))
        self.fixture.registry = self.fixture.registry.add(member)
        return block

    def test_admission_is_separate_from_voting_and_replayed_under_a_witness(self):
        chain, roster = self.chain, self.roster
        before = chain.state
        self.assertEqual(before[committee.FIELD]["registry"], self.initial_registry.summary)
        request = self.fixture.seed_scope(1, "11" * 32, size=5)
        with self.assertRaisesRegex(ledger.LedgerError, "approved next committee size"):
            roster.request(request)

        admission = self.admission()
        incorrect = deepcopy(admission)
        incorrect["change"]["proof"]["ordinal"] = (incorrect["change"]["proof"]["ordinal"] + 1) % 4
        with self.assertRaisesRegex(ledger.LedgerError, "selected ordinal"):
            roster.request(incorrect)
        incorrect = deepcopy(admission)
        incorrect["change"]["prior_registry"]["count"] += 1
        with self.assertRaisesRegex(ledger.LedgerError, "certified predecessor"):
            roster.request(incorrect)
        admitted = self.admit(admission, verify_authority=True)
        after = chain.state
        self.assertEqual(after[committee.FIELD]["registry"], self.fixture.registry.summary)
        self.assertEqual((4, 5), (before[committee.FIELD]["registry"]["count"], after[committee.FIELD]["registry"]["count"]))
        for field in ("validators", "validator_payees", "accounts", "fee_fraction", "reward_cursor"):
            self.assertEqual(before[field], after[field])
        self.assertNotIn("entrant", admitted["certificate"])
        self.assertFalse(after[managed.FIELD]["entrant"]["exited"])
        gate = {"release_sha": roster.fixture.release, "topology_sha256": roster.fixture.topology, "at_unix": 100}
        with self.assertRaisesRegex(ledger.LedgerError, "separate qualified enrollment"):
            financial_gate.verify(chain, roster.fixture.policy, {}, **gate)

        payment = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 3})
        signed = ledger.envelope(payment, signatures=roster.sign("founder", ledger.tx_message(payment)))
        proposal = chain.prepare_block([signed])
        with self.assertRaises(ledger.LedgerError):
            chain.validate_vote(proposal, {"validator": "entrant", "block_id": ledger.block_id(proposal),
                                          "signatures": roster.sign("entrant", chain.finality_message(proposal))})

        entropy_body = roster.approved_request(self.fixture.seed_scope(1, "11" * 32, size=5))["transaction"]
        roster.certify(roster.envelope(entropy_body, self.fixture.seed_proof(entropy_body)))
        self.assertEqual(self.fixture.registry.summary, chain.state[committee.FIELD]["pending_entropy"]["registry"])
        for edit in (self.exit(), self.admission("successor")):
            with self.assertRaisesRegex(ledger.LedgerError, "during a certified committee draw"):
                roster.request(edit)

        cutover = self.fixture.rotate_scope()
        cutover["operator_evidence"]["entrant"] = admission["change"]["operator_evidence"]
        body = roster.approved_request(cutover)["transaction"]
        proof = roster.proofs(body)
        if "entrant" not in proof["handoff"]:
            proof["possession"] = {"entrant": roster.sign("entrant", dynamic_sov_roster.message(chain, body, "possession"))}
        proof["payee"] = {"entrant": roster.sign("new-payee", dynamic_sov_roster.message(chain, body, "payee"))}
        roster.certify(roster.envelope(body, proof))
        self.assertIn("entrant", chain.state["validators"])
        with self.assertRaisesRegex(ledger.LedgerError, "inactive validator roles"):
            roster.request(self.exit())
        roster.certify(signed, signers=["entrant", "validator-0", "validator-1", "validator-2"])
        observer = self.witness_readback(chain)
        self.assertEqual(chain.state, observer.state)
        self.assertEqual(chain.state_commitment(), observer.state_commitment())

    def witness_readback(self, chain):
        """Authenticate a locally separate dual-family witness proof and replay all native seals."""
        roster = self.roster
        backend = roster.fixture.crypto
        witnesses = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in ("witness-a", "witness-b")}
        policy = {"schema": history.POLICY, "chain_id": chain.chain_id, "version": 1, "witness_threshold": 2,
                  "witnesses": {name: {field: value for field, value in ledger.make_policy(bundle.values()).items()
                                       if field != "version"} for name, bundle in witnesses.items()},
                  "minimum_height": 1, "maximum_age_seconds": 60}
        pin = history.policy_digest(policy)
        statement = {"schema": history.STATEMENT, "chain_id": chain.chain_id, "policy_digest": pin, "policy_version": 1,
                     "height": chain.height, "block_id": chain.tip, "state_root": chain.state_commitment(),
                     "issued_at": 100, "valid_until": 150}
        bundle = {"schema": history.BUNDLE, "statement": statement, "approvals": {
            name: wallet.sign_message(backend, keys, history.checkpoint_message(statement))
            for name, keys in witnesses.items()
        }}
        anchor, witness_keys = history.authenticate(policy, pin, bundle, at_unix=110, backend=backend)
        history.require_dual_family_witnesses(policy)
        reader = NativeHistory(roster.genesis, chain.chain_id, lambda height: codec.loads(roster.seals[height - 1]),
                               retain_blocks=False, backend=backend, witness_keys=witness_keys)
        self.addCleanup(reader.close)
        observer, _ = reader.advance(chain.height, chain.tip, checkpoint=anchor)
        return observer

    def test_voluntary_inactive_exit_preserves_keys_and_owner_across_snapshot_restore(self):
        chain, roster = self.chain, self.roster
        admission = self.admission()
        self.admit(admission)
        registry_before_exit = self.fixture.registry.summary
        initial_payouts = chain.state["validator_payees"]
        reservation = chain.state[managed.FIELD]["entrant"]

        account = "new-payee"
        rotation = chain.transaction("rotate", account, {"policy": roster.policy("new-validator-0", version=2)})
        rotate = ledger.envelope(rotation, signatures=roster.sign(account, ledger.tx_message(rotation)),
                                 proof=roster.sign("new-validator-0", ledger.proof_message(rotation)))
        roster.certify(rotate)
        roster.keys[account] = roster.keys["new-validator-0"]
        self.assertEqual(account, chain.state[managed.FIELD]["entrant"]["payee"])

        body = roster.approved_request(self.exit())["transaction"]
        proof = self.edit_proofs(body)
        incomplete = {**proof, "payee": {}}
        with self.assertRaisesRegex(ledger.LedgerError, "proof of possession"):
            chain.prepare_block([roster.envelope(body, incomplete)])
        self.assertEqual(registry_before_exit, chain.state[committee.FIELD]["registry"])
        roster.certify(roster.envelope(body, proof))
        self.fixture.registry = self.initial_registry
        self.assertEqual(self.initial_registry.summary, chain.state[committee.FIELD]["registry"])
        self.assertEqual({**reservation, "exited": True}, chain.state[managed.FIELD]["entrant"])
        self.assertEqual(initial_payouts, chain.state["validator_payees"])
        self.assertEqual(2, chain.state["accounts"][account]["policy"]["version"])
        with self.assertRaisesRegex(ledger.LedgerError, "fresh independent role"):
            roster.request(self.admission())
        with self.assertRaisesRegex(ledger.LedgerError, "key is reserved"):
            roster.request(self.admission("successor", key_holder="entrant"))
        with self.assertRaisesRegex(ledger.LedgerError, "transport credential"):
            roster.request(self.admission("successor", transport=reservation["transport"]))
        bad_recovery = chain.transaction("set_recovery", "payee-0", {"policy": roster.policy("entrant")})
        signed = ledger.envelope(bad_recovery, signatures=roster.sign("payee-0", ledger.tx_message(bad_recovery)),
                                 proof=roster.sign("entrant", ledger.proof_message(bad_recovery)))
        with self.assertRaisesRegex(ledger.LedgerError, "key is reserved"):
            chain.prepare_block([signed])
        with self.assertRaisesRegex(ledger.LedgerError, "fresh independent identity"):
            governance.prepare_request(chain, "replace_governor", {"outgoing": "governor-0", "incoming": "entrant",
                                                                   "policy": roster.policy("successor")})

        manifest = state_pages.index(chain.state)
        clean_pages = dict(state_pages.snapshot_objects(chain.state, manifest))
        restored = state_pages.restore(manifest, clean_pages.__getitem__)
        self.assertEqual(chain.state, restored)
        self.assertEqual(chain.state_commitment(), chain.state_commitment(restored))
        last = manifest["pages"][-1]
        bad_page = deepcopy(clean_pages[last])
        bad_page[0][1]["exited"] = not bad_page[0][1]["exited"]
        with self.assertRaisesRegex(ValueError, "authenticated index"):
            state_pages.restore(manifest, {**clean_pages, last: bad_page}.__getitem__)
        self.assertEqual(chain.state_commitment(), self.witness_readback(chain).state_commitment())

    def test_managed_bootstrap_rejects_preloaded_inactive_authority(self):
        genesis = deepcopy(self.roster.genesis)
        change = self.admission()["change"]
        member = managed.member_record(change["role"], change["signing_policy"], change["operator"],
                                       change["operator_evidence"], change["payee"])
        genesis[committee.FIELD]["registry"] = self.initial_registry.add(member).summary
        with self.assertRaisesRegex(ledger.LedgerError, "exactly the reviewed founding validators"):
            StandardNativeLedger(genesis, self.roster.fixture.crypto)

    def test_role_veto_survives_unrelated_registry_growth(self):
        roster = self.roster
        held = roster.request(self.admission())["transaction"]
        roster.authorize(held, decision="veto")
        self.admit(self.admission("successor"))
        updated = roster.request(self.admission())["transaction"]
        self.assertNotEqual(held["payload"]["change"]["prior_registry"], updated["payload"]["change"]["prior_registry"])
        with self.assertRaisesRegex(ledger.LedgerError, "founder veto"):
            roster.authorize(updated)
        self.assertNotIn("entrant", self.chain.state[managed.FIELD])
