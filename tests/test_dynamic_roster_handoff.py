"""Exercise witnessed topology readback on a valueless, genuinely certified SOV history."""

from hashlib import sha256
from unittest import TestCase

from cryptogenesis import codec, dynamic_roster_policy, dynamic_sov_roster, history, history_renewal, ledger, wallet
from cryptogenesis import native_committee_handoff as committee, validator_registry_governance
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.validator_registry import ValidatorRegistry, committee_ordinals
from qualification import dynamic_roster_handoff
from qualification.unified_rules import StandardNativeLedger
from tests import test_dynamic_sov_roster


class DynamicRosterHandoffTests(TestCase):
    @classmethod
    def setUpClass(cls):
        test_dynamic_sov_roster.DynamicSovRosterTests.setUpClass()

    def setUp(self):
        case = test_dynamic_sov_roster.DynamicSovRosterTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.case = case
        self.initial = sorted(case.chain.state["validators"])
        self.policy, self.keys = history_renewal._fixture_policy(
            case.chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, case.fixture.crypto)
        self.policy_pin = history.policy_digest(self.policy)

    def topology(self, name, roles, *, rotated=()):
        path = self.case.fixture.root / (name + ".json")
        peers = {
            role: {"address": "127.0.0.1", "port": 25000 + index, "name": "localhost",
                   "pin": sha256((role + ("-new" if role in rotated else "")).encode()).hexdigest()}
            for index, role in enumerate(sorted(roles))
        }
        wallet.write_json(path, {
            "format": "cryptogenesis.peer-topology.v1", "chain_id": self.case.chain.chain_id,
            "peers": peers, "observer_pins": [sha256(b"witness-transport").hexdigest()],
        })
        return path, sha256(path.read_bytes()).hexdigest()

    def checkpoint(self):
        chain = self.case.chain
        statement = {"schema": history.STATEMENT, "chain_id": chain.chain_id, "policy_digest": self.policy_pin,
                     "policy_version": 1, "height": chain.height, "block_id": chain.tip,
                     "state_root": chain.state_commitment(), "issued_at": 50 + chain.height,
                     "valid_until": 100}
        return {"schema": history.BUNDLE, "statement": statement, "approvals": {
            name: wallet.sign_message(self.case.fixture.crypto, keys, history.checkpoint_message(statement))
            for name, keys in list(self.keys.items())[:self.policy["witness_threshold"]]
        }}

    def verify(self, prior, successor, retained=None):
        return dynamic_roster_handoff.verify(
            self.case.genesis, lambda height: codec.loads(self.case.seals[height - 1]),
            self.policy, self.policy_pin, self.checkpoint(), *prior, successor,
            at_unix=80, retained=retained, backend=self.case.fixture.crypto)

    def test_witnessed_growth_and_retirement_use_the_certified_topologies(self):
        case = self.case
        initial = self.topology("initial", self.initial)
        expanded_roles = [*self.initial, "entrant"]
        expanded = self.topology("expanded", expanded_roles)
        payload = case.add_scope()
        payload["topology_sha256"] = expanded[1]
        case.change(payload, incoming="entrant", payee="new-payee")
        growth = self.verify(initial, expanded[0])
        self.assertEqual((growth["old_quorum"], growth["new_quorum"], growth["joined"]), (3, 4, ["entrant"]))
        self.assertFalse(growth["voting_authorized"])
        with self.assertRaisesRegex(ValueError, "topology differs"):
            self.verify(initial, initial[0])

        shrunk = self.topology("shrunk", self.initial)
        payload = case.scope({"kind": "retire", "operator": "entrant"}, self.initial)
        payload["topology_sha256"] = shrunk[1]
        case.change(payload)
        retired = self.verify(expanded, shrunk[0], growth["checkpoint"])
        self.assertEqual((retired["old_quorum"], retired["new_quorum"], retired["retired"]), (4, 3, ["entrant"]))
        self.assertEqual(retired["checkpoint"]["chain_id"], growth["checkpoint"]["chain_id"])
        with self.assertRaisesRegex(ValueError, "predecessor topology pin differs"):
            self.verify(initial, shrunk[0], growth["checkpoint"])

    def test_a_certified_rotation_cannot_reuse_the_old_transport_leaf(self):
        old = self.topology("old", self.initial)
        case = self.case
        change = {"kind": "rotate", "operator": "validator-0", "policy": case.policy("new-validator-0", version=2)}
        payload = case.scope(change, self.initial)
        payload["topology_sha256"] = old[1]
        case.change(payload, incoming="new-validator-0")
        with self.assertRaisesRegex(ValueError, "retired or rotated certificate leaf"):
            self.verify(old, old[0])

    def test_a_verified_rotation_fences_the_previous_leaf(self):
        old = self.topology("old", self.initial)
        new = self.topology("new", self.initial, rotated=("validator-0",))
        case = self.case
        change = {"kind": "rotate", "operator": "validator-0", "policy": case.policy("new-validator-0", version=2)}
        payload = case.scope(change, self.initial)
        payload["topology_sha256"] = new[1]
        case.change(payload, incoming="new-validator-0")
        receipt = self.verify(old, new[0])
        self.assertEqual(receipt["rotated"], ["validator-0"])
        self.assertNotEqual(receipt["topology_sha256"], receipt["previous_topology_sha256"])

    def test_a_financial_roster_reviewer_cannot_also_supply_the_checkpoint_witness_key(self):
        reviewers = self.case.chain.state["validator_roster_reviewers"]
        key = next(iter(next(iter(reviewers.values()))["keys"].values()))
        with self.assertRaisesRegex(ValueError, "witness key is reused by a ledger role"):
            history._check_no_role_overlap(self.case.chain.state, {key})

    def test_cutover_refuses_a_checkpoint_policy_without_both_native_families(self):
        old = self.topology("old", self.initial)
        new = self.topology("new", [*self.initial, "entrant"])
        payload = self.case.add_scope()
        payload["topology_sha256"] = new[1]
        self.case.change(payload, incoming="entrant", payee="new-payee")
        self.policy, self.keys = history_renewal._fixture_policy(
            self.case.chain.chain_id, 1, ("ed25519", ledger.PQ_ONLY_ALGORITHMS[0]), self.case.fixture.crypto)
        self.policy_pin = history.policy_digest(self.policy)
        with self.assertRaisesRegex(ValueError, "requires both post-quantum witness families"):
            self.verify(old, new[0])

    def committee_cutover(self, *, wrong_leaf=False):
        case = self.case
        case.governed_profile(maximum=5)
        entrants = {"entrant": "new-payee", "successor": "alternate-payee"}
        payees = {**{role: f"payee-{i}" for i, role in enumerate(self.initial[:3])}, **entrants}

        def reviewed(roles):
            evidence = case.operator_evidence(roles)
            for role, entry in evidence.items():
                entry["transport"] = codec.digest("native-committee-transport-leaf-v1",
                                                  sha256(role.encode()).hexdigest())
            return evidence

        registry = ValidatorRegistry()
        member_evidence = reviewed(payees)
        for role, payee in payees.items():
            evidence = member_evidence[role]
            registry = registry.add({
                "role": role,
                "operator": codec.digest("topology-test-operator", role),
                "fault_domain": evidence["fault_domain"],
                "transport": evidence["transport"],
                "enrollment": committee.operator_commitment(evidence, payee),
                "signing_policy": committee.signing_policy_commitment(role, case.policy(role)),
            })
        reviewers = [f"entropy-reviewer-{i}" for i in range(4)]
        for reviewer in reviewers:
            case.keys[reviewer] = wallet.new_keys(case.fixture.crypto, ledger.PQ_ONLY_ALGORITHMS)
        case.genesis[dynamic_roster_policy.FIELD][dynamic_roster_policy.OPERATORS] = reviewed(self.initial)
        case.genesis[committee.FIELD] = {
            "schema": committee.BOUNDED_SCHEMA, "registry": registry.summary,
            "maximum_committee_size": 5, "minimum_domains": 4,
            committee.REVIEWERS: {role: case.policy(role) for role in reviewers},
        }
        case.chain = chain = StandardNativeLedger(case.genesis, case.fixture.crypto)
        self.policy, self.keys = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS,
                                                               case.fixture.crypto)
        self.policy_pin = history.policy_digest(self.policy)
        prior = self.topology("initial-committee", self.initial)
        selection = {"kind": committee.COMMIT, "selection_epoch": 1, "committee_size": 5,
                     "seed": "26" * 32, "sizing_evidence": codec.digest("topology-test-size", 5)}
        scope = case.scope(selection, self.initial)
        scope[dynamic_roster_policy.OPERATORS] = reviewed(self.initial)
        body = case.approved_request(scope)["transaction"]
        proof = case.proofs(body)
        proof[committee.ENTROPY] = {role: case.sign(role, committee.entropy_message(chain, body))
                                    for role in reviewers[:3]}
        case.certify(case.envelope(body, proof))

        pending = chain.state[committee.FIELD]["pending_entropy"]
        ordinals = committee_ordinals(registry.summary, 5, chain_id=chain.chain_id, parent=pending["parent"],
                                    policy=pending["policy"], epoch=1, seed=pending["seed"])
        selected = {"kind": committee.ROTATE, "selection_epoch": 1,
                    "proofs": [registry.prove(index) for index in ordinals],
                    "members": {role: {"policy": case.policy(role), "payee": payee}
                                for role, payee in payees.items()}}
        successor = self.topology("rotated-committee", payees, rotated=("entrant",) if wrong_leaf else ())
        scope = case.scope(selected, payees)
        scope.update({dynamic_roster_policy.OPERATORS: member_evidence, "topology_sha256": successor[1]})
        body = case.approved_request(scope)["transaction"]
        proof = case.proofs(body)
        proof["possession"] = {role: case.sign(role, dynamic_sov_roster.message(chain, body, "possession"))
                               for role in entrants.keys() - proof["handoff"].keys()}
        proof["payee"] = {role: case.sign(payee, dynamic_sov_roster.message(chain, body, "payee"))
                          for role, payee in entrants.items()}
        case.certify(case.envelope(body, proof))
        return prior, successor

    def test_witnessed_committee_rotation_authenticates_transport_and_departing_roles(self):
        prior, successor = self.committee_cutover()
        receipt = self.verify(prior, successor[0])
        self.assertEqual((3, 4, 1), (receipt["old_quorum"], receipt["new_quorum"], receipt["selection_epoch"]))
        self.assertEqual(["entrant", "successor"], receipt["joined"])
        self.assertEqual(["validator-3"], receipt["departed_committee"])
        self.assertEqual([], receipt["retired"])
        self.assertFalse(receipt["voting_authorized"])

    def test_witnessed_committee_rotation_rejects_a_different_leaf_in_the_approved_topology(self):
        prior, successor = self.committee_cutover(wrong_leaf=True)
        with self.assertRaisesRegex(ValueError, "certified operator transport commitment"):
            self.verify(prior, successor[0])

    def test_an_exited_committee_leaf_cannot_return_as_an_observer(self):
        _, successor = self.committee_cutover()
        chain = self.case.chain
        topology = read_topology(*successor, chain.chain_id)
        exited = {"exited": True, "transport": codec.digest(
            "native-committee-transport-leaf-v1", topology.observer_pins[0])}
        state = {**chain.state, validator_registry_governance.FIELD: {"former-operator": exited}}
        with self.assertRaisesRegex(ValueError, "permanently exited transport credential"):
            dynamic_roster_handoff._check_committee_leaves(topology, state)
