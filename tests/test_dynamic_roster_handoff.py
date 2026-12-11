"""Exercise witnessed topology readback on a valueless, genuinely certified SOV history."""

from hashlib import sha256
from unittest import TestCase

from cryptogenesis import codec, history, history_renewal, ledger, wallet
from qualification import dynamic_roster_handoff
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
