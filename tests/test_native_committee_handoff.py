"""Exercise the held committee profile on disposable certified SOV-shaped history."""

from copy import deepcopy
import unittest

from cryptogenesis import codec, dynamic_roster_policy, dynamic_sov_roster, financial_gate, governance, ledger, wallet
from cryptogenesis import native_committee_handoff as committee
from cryptogenesis.sov_constitution import OPENING_ATOMS
from cryptogenesis.validator_registry import ValidatorRegistry, committee_ordinals
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger, live_intents
from tests import test_dynamic_sov_roster


class NativeCommitteeHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_dynamic_sov_roster.DynamicSovRosterTests.setUpClass()

    def setUp(self):
        self.roster = roster = test_dynamic_sov_roster.DynamicSovRosterTests()
        self.addCleanup(roster.doCleanups)
        roster.setUp()
        roster.governed_profile(maximum=7)
        self.reviewers = tuple(f"entropy-reviewer-{index}" for index in range(4))
        for name in self.reviewers:
            roster.keys[name] = wallet.new_keys(roster.fixture.crypto, ledger.PQ_ONLY_ALGORITHMS)
        self.payees = {"validator-0": "payee-0", "validator-1": "payee-1",
                       "entrant": "new-payee", "successor": "alternate-payee", "new-validator-0": "payee-2"}
        self.enroll()

    def enroll(self, *, shared_operator=(), bounded=False):
        roster = self.roster
        self.registry = ValidatorRegistry()
        operators = roster.operator_evidence(self.payees)
        for name, payee in self.payees.items():
            record = operators[name]
            self.registry = self.registry.add({
                "role": name,
                "signing_policy": committee.signing_policy_commitment(name, roster.policy(name)),
                "operator": codec.digest("test-stable-operator", "shared" if name in shared_operator else name),
                "fault_domain": record["fault_domain"],
                "transport": record["transport"],
                "enrollment": committee.operator_commitment(record, payee),
            })
        size_field = "maximum_committee_size" if bounded else "committee_size"
        roster.genesis[committee.FIELD] = {
            "schema": committee.BOUNDED_SCHEMA if bounded else committee.SCHEMA,
            "registry": self.registry.summary,
            size_field: len(self.payees),
            "minimum_domains": 4 if bounded else 5,
            committee.REVIEWERS: {name: roster.policy(name) for name in self.reviewers},
        }
        roster.chain = StandardNativeLedger(roster.genesis, roster.fixture.crypto)
        self.chain = roster.chain

    def seed_scope(self, epoch, seed, *, size=None):
        change = {"kind": committee.COMMIT, "selection_epoch": epoch, "seed": seed}
        if size is not None:
            change.update(committee_size=size, sizing_evidence=codec.digest("test-reviewed-sizing", [epoch, size]))
        return self.roster.scope(change, self.chain.state["validators"])

    def seed_proof(self, body):
        proof = self.roster.proofs(body)
        proof[committee.ENTROPY] = {
            name: self.roster.sign(name, committee.entropy_message(self.chain, body)) for name in self.reviewers[:3]
        }
        return proof

    def rotate_scope(self):
        enrollment = self.chain.state[committee.FIELD]
        pending = enrollment["pending_entropy"]
        ordinals = committee_ordinals(
            enrollment["registry"], pending.get("committee_size", enrollment.get("committee_size")),
            chain_id=self.chain.chain_id,
            parent=pending["parent"], policy=pending["policy"], epoch=pending["selection_epoch"], seed=pending["seed"],
        )
        proofs = [self.registry.prove(ordinal) for ordinal in ordinals]
        members = {proof["member"]["role"]: {"policy": self.roster.policy(proof["member"]["role"]),
                                             "payee": self.payees[proof["member"]["role"]]} for proof in proofs}
        return self.roster.scope({"kind": committee.ROTATE, "selection_epoch": pending["selection_epoch"],
                                  "proofs": proofs, "members": members}, members)

    def test_certified_draw_and_handoff_keep_old_finality_and_replay_new_roster(self):
        chain, roster = self.chain, self.roster
        original_accounts = chain.state["accounts"]
        initial_roster = set(chain.state["validators"])
        request = roster.approved_request(self.seed_scope(1, "17" * 32))
        reviewed = governance.inspect_request(chain, request)
        body = reviewed["transaction"]
        self.assertEqual(set(self.reviewers), reviewed["entropy_reviewers"].keys())
        proof = self.seed_proof(body)
        observed_parent = chain.tip
        fragments = []
        for name in list(chain.state["governors"])[:3]:
            path = roster.fixture.root / f"{name}.json"
            wallet.save_wallet(path, roster.keys[name])
            for algorithm in ledger.PQ_ONLY_ALGORITHMS:
                fragments.append(governance.sign_request(chain, request, reviewed["request_id"], path, name, algorithm))
        entropy = governance.combine_fragments(chain, request, reviewed["request_id"], fragments, roster_proof=proof)
        staged = roster.certify(entropy)
        self.assertEqual(initial_roster, chain.state["validators"].keys())
        self.assertEqual(original_accounts, chain.state["accounts"])
        self.assertNotIn("validator_roster_scope", chain.state)
        self.assertEqual(observed_parent, chain.state[committee.FIELD]["pending_entropy"]["parent"])
        with self.assertRaisesRegex(ledger.LedgerError, "cannot be redrawn"):
            roster.request(self.seed_scope(1, "db" * 32))

        next_scope = self.rotate_scope()
        malformed = deepcopy(next_scope)
        malformed["change"]["proofs"].reverse()
        with self.assertRaisesRegex(ledger.LedgerError, "rank proof"):
            roster.request(malformed)
        malformed = deepcopy(next_scope)
        malformed["change"]["members"]["entrant"]["payee"] = "payee-3"
        with self.assertRaisesRegex(ledger.LedgerError, "authenticated registry entry"):
            roster.request(malformed)

        body = roster.approved_request(next_scope)["transaction"]
        proof = roster.proofs(body)
        omitted = "entrant"
        proof["handoff"] = {name: roster.sign(name, dynamic_sov_roster.message(chain, body, "handoff"))
                            for name in self.payees if name != omitted}
        with self.assertRaisesRegex(ledger.LedgerError, "remaining incoming committee key proofs"):
            chain.prepare_block([roster.envelope(body, proof)])
        proof["possession"] = {omitted: roster.sign(omitted, dynamic_sov_roster.message(chain, body, "possession"))}
        with self.assertRaisesRegex(ledger.LedgerError, "incoming committee payee consents"):
            chain.prepare_block([roster.envelope(body, proof)])
        proof["payee"] = {name: roster.sign(self.payees[name], dynamic_sov_roster.message(chain, body, "payee"))
                          for name in self.payees.keys() - initial_roster}
        rotation = roster.envelope(body, proof)
        proposal = chain.prepare_block([rotation])
        with self.assertRaisesRegex(ledger.LedgerError, "outside governed live admission"):
            live_intents(chain, proposal, standard=True, governed=True)
        certified = roster.certify(rotation)
        self.assertEqual(initial_roster - {"validator-3"}, certified["certificate"].keys())
        self.assertEqual(self.payees, chain.state["validator_payees"])
        self.assertEqual([], chain.state["retired_validators"])
        self.assertEqual([], chain.state["revoked_validator_keys"])
        self.assertEqual(original_accounts, chain.state["accounts"])
        self.assertEqual(1, chain.state[committee.FIELD]["selection_epoch"])
        self.assertIsNone(chain.state[committee.FIELD]["pending_entropy"])
        self.assertEqual(observed_parent, chain.state[committee.FIELD]["latest_election"]["parent"])
        self.assertEqual((5, 4), (chain.validator_count, chain.quorum))
        self.assertEqual(self.registry.summary, chain.state[committee.FIELD]["registry"])

        body = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 23})
        payment = ledger.envelope(body, signatures=roster.sign("founder", ledger.tx_message(body)))
        proposal = chain.prepare_block([payment])
        with self.assertRaises(ledger.LedgerError):
            chain.validate_vote(proposal, {"validator": "validator-3", "block_id": ledger.block_id(proposal),
                                          "signatures": roster.sign("validator-3", chain.finality_message(proposal))})
        roster.certify(payment)
        self.assertEqual(original_accounts["founder"]["nonce"] + 1, chain.state["accounts"]["founder"]["nonce"])
        history = NativeHistory(roster.genesis, chain.chain_id, lambda height: codec.loads(roster.seals[height - 1]),
                                retain_blocks=False, backend=roster.fixture.crypto)
        self.addCleanup(history.close)
        checkpoint = {"height": staged["body"]["height"], "block_id": ledger.block_id(staged["body"]),
                      "chain_id": chain.chain_id}
        observer, _ = history.advance(chain.height, chain.tip, checkpoint=checkpoint)
        self.assertEqual((chain.tip, chain.state_commitment()), (observer.tip, observer.state_commitment()))
        self.assertEqual(OPENING_ATOMS, sum(row["balance"] for row in observer.state["accounts"].values()))

    def test_entropy_and_roster_policy_refuse_unenrolled_authority(self):
        chain, roster = self.chain, self.roster
        duplicate_role = deepcopy(roster.genesis)
        reviewers = duplicate_role[committee.FIELD][committee.REVIEWERS]
        reviewers["payee-0"] = reviewers.pop(self.reviewers[0])
        with self.assertRaisesRegex(ledger.LedgerError, "identities independent"):
            StandardNativeLedger(duplicate_role, roster.fixture.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "certified registry selection"):
            roster.request(roster.add_scope())
        gate = {"release_sha": roster.fixture.release, "topology_sha256": roster.fixture.topology, "at_unix": 100}
        with self.assertRaisesRegex(ledger.LedgerError, "separate qualified enrollment"):
            financial_gate.verify(chain, roster.fixture.policy, {}, **gate)

        request = roster.approved_request(self.seed_scope(1, "2f" * 32))
        body = request["transaction"]
        proof = self.seed_proof(body)
        incomplete = deepcopy(proof)
        incomplete[committee.ENTROPY][self.reviewers[0]].pop(ledger.PQ_ONLY_ALGORITHMS[0])
        anchor = chain.tip, chain.state_commitment()
        with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct active signature families"):
            chain.prepare_block([roster.envelope(body, incomplete)])
        self.assertEqual(anchor, (chain.tip, chain.state_commitment()))
        roster.certify(roster.envelope(body, proof))
        governed = chain.state[dynamic_roster_policy.FIELD]["active"]
        with self.assertRaisesRegex(ledger.LedgerError, "during a certified committee draw"):
            roster.request(roster.scheduled_policy({**governed, "version": 2}, height=chain.height + 4))

    def test_concentrated_draw_leaves_its_predecessor_able_to_settle(self):
        self.enroll(shared_operator=("entrant", "successor"))
        chain, roster = self.chain, self.roster
        original_roster = chain.state["validators"]
        body = roster.approved_request(self.seed_scope(1, "31" * 32))["transaction"]
        roster.certify(roster.envelope(body, self.seed_proof(body)))
        pending = chain.state[committee.FIELD]["pending_entropy"]
        with self.assertRaisesRegex(ledger.LedgerError, "fault concentration bound"):
            roster.request(self.rotate_scope())
        with self.assertRaisesRegex(ledger.LedgerError, "cannot be redrawn"):
            roster.request(self.seed_scope(1, "6a" * 32))
        body = chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 1})
        roster.certify(ledger.envelope(body, signatures=roster.sign("founder", ledger.tx_message(body))))
        self.assertEqual(original_roster, chain.state["validators"])
        self.assertEqual(pending, chain.state[committee.FIELD]["pending_entropy"])
        self.assertEqual(1, chain.state["accounts"]["founder"]["nonce"])

    def test_governed_committee_contracts_and_returns_a_parked_role_without_reset(self):
        self.enroll(bounded=True)
        chain, roster = self.chain, self.roster
        accounts = chain.state["accounts"]
        chain_id = chain.chain_id
        for out_of_range in (3, 6):
            with self.assertRaisesRegex(ledger.LedgerError, "approved next committee size"):
                roster.request(self.seed_scope(1, "4d" * 32, size=out_of_range))
        for epoch, size in enumerate((5, 4, 5), start=1):
            prior = chain.state["validators"]
            seed = f"{epoch:02x}" * 32
            body = roster.approved_request(self.seed_scope(epoch, seed, size=size))["transaction"]
            roster.certify(roster.envelope(body, self.seed_proof(body)))
            self.assertEqual(prior, chain.state["validators"])
            self.assertEqual(size, chain.state[committee.FIELD]["pending_entropy"]["committee_size"])
            scope = self.rotate_scope()
            unselected = deepcopy(scope)
            unselected["change"]["proofs"].pop()
            with self.assertRaisesRegex(ledger.LedgerError, "exact proofs"):
                roster.request(unselected)
            body = roster.approved_request(scope)["transaction"]
            proof = roster.proofs(body)
            entrants = scope["change"]["members"].keys() - prior.keys()
            proof["possession"] = {
                name: roster.sign(name, dynamic_sov_roster.message(chain, body, "possession"))
                for name in entrants - proof["handoff"].keys()
            }
            proof["payee"] = {
                name: roster.sign(self.payees[name], dynamic_sov_roster.message(chain, body, "payee"))
                for name in entrants
            }
            roster.certify(roster.envelope(body, proof))
            current = chain.state["validators"]
            self.assertEqual(size, len(current))
            self.assertEqual((chain_id, accounts), (chain.chain_id, chain.state["accounts"]))
            self.assertEqual(epoch, chain.state[committee.FIELD]["selection_epoch"])
            self.assertEqual(size, chain.state[committee.FIELD]["latest_election"]["committee_size"])
            if epoch == 1:
                grown = current
            elif epoch == 2:
                parked, = prior.keys() - current.keys()
                self.assertNotIn(parked, chain.state["retired_validators"])
            else:
                self.assertEqual({parked}, entrants)
                self.assertEqual(grown, current)
        history = NativeHistory(roster.genesis, chain_id, lambda height: codec.loads(roster.seals[height - 1]),
                                retain_blocks=False, backend=roster.fixture.crypto)
        self.addCleanup(history.close)
        observer, _ = history.advance(chain.height, chain.tip)
        self.assertEqual(chain.state_commitment(), observer.state_commitment())
