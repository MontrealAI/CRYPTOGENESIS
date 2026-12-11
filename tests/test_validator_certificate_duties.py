"""Exercise certificate duty attribution on genuine dual-family valueless seals."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import codec, dynamic_sov_roster, history, ledger, wallet
from cryptogenesis import native_committee_handoff as committee
from qualification import validator_certificate_duties as native
from qualification import validator_population_evidence as population
from tests import test_native_committee_handoff


class NativeDutyEvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fixture_type = test_native_committee_handoff.NativeCommitteeHandoffTests
        fixture_type.setUpClass()
        fixture = fixture_type()
        cls.addClassCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.enroll(bounded=True)
        cls.fixture = fixture
        cls.roster = fixture.roster
        cls.chain = fixture.chain
        cls.seals = cls.roster.seals
        cls.handoff_heads = []
        cls.handoff_committees = []
        cls.epoch_roles = {}
        # The second reviewed draw repeats the complete five-member roster.
        # It is real certified finality, but must not count as a membership change.
        for epoch, size in enumerate((5, 5, 4), start=1):
            cls.rotate(epoch, size)
            cls.handoff_heads.append(native._head(cls.chain))
            cls.handoff_committees.append(deepcopy(native._committee(cls.chain)))
            body = cls.chain.transaction("transfer", "founder", {"to": "payee-0", "amount": 23})
            block = cls.roster.certify(ledger.envelope(body, signatures=cls.roster.sign("founder", ledger.tx_message(body))))
            cls.epoch_roles[epoch] = cls.chain.height, sorted(block["certificate"])[0]
        cls.current = native._head(cls.chain)

    @classmethod
    def rotate(cls, epoch, size):
        roster, fixture = cls.roster, cls.fixture
        prior = cls.chain.state["validators"]
        body = roster.approved_request(fixture.seed_scope(epoch, f"{epoch:02x}" * 32, size=size))["transaction"]
        roster.certify(roster.envelope(body, fixture.seed_proof(body)))
        scope = fixture.rotate_scope()
        body = roster.approved_request(scope)["transaction"]
        proof = roster.proofs(body)
        entrants = scope["change"]["members"].keys() - prior.keys()
        proof["possession"] = {
            role: roster.sign(role, dynamic_sov_roster.message(cls.chain, body, "possession"))
            for role in entrants - proof["handoff"].keys()
        }
        proof["payee"] = {
            role: roster.sign(fixture.payees[role], dynamic_sov_roster.message(cls.chain, body, "payee"))
            for role in entrants
        }
        roster.certify(roster.envelope(body, proof))

    def replay(self, terminal=None, read_seal=None, **options):
        fetch = read_seal if read_seal is not None else lambda _, height: codec.loads(self.seals[height - 1])
        return native.replay(self.roster.genesis, fetch, terminal or self.current,
                             backend=self.roster.fixture.crypto, **options)

    def test_certified_changes_require_successor_duties_and_actual_membership(self):
        self.receipt, _ = self.replay(first=self.handoff_heads[0])
        self.assertEqual([1, 3], self.receipt["changed_selection_epochs_with_certified_duty"])
        self.assertEqual([True, False, True],
                         [row["changed_membership"] for row in self.receipt["certified_committee_handoffs"]])
        row = self.receipt["certified_committee_handoffs"][0]
        self.assertTrue(row["incoming_handoff_approvers"])
        self.assertEqual(row["block_id"], self.handoff_heads[0]["block_id"])
        self.assertFalse(self.receipt["live_instances_verified"])
        roster = self.handoff_committees[0]
        verified, _ = self.replay(first=self.handoff_heads[0], active_roster={
            "height": self.handoff_heads[0]["height"], "epoch": roster["selection_epoch"],
            "registry_root": roster["registry"]["root"],
        }, minimum_eligible=roster["registry"]["count"])
        self.assertEqual(self.receipt, verified)
        ended_on_handoff, _ = self.replay(terminal=self.handoff_heads[-1])
        self.assertEqual([1], ended_on_handoff["changed_selection_epochs_with_certified_duty"])

    def test_certificate_duty_checks_reject_swapped_or_unproved_role_claims(self):
        first, third = self.epoch_roles[1], self.epoch_roles[3]
        receipt, duties = self.replay(requested=(first, third))
        targets = {}
        for key, duty in duties.items():
            targets[key] = {name: duty[name] for name in ("credentials", "committee", "committee_epoch")}
            targets[key]["participation_sha256"] = sha256(codec.canonical(duty)).hexdigest()
        report = {"evidence": {"certificate_participation": receipt["certificate_duties_sha256"]}}
        self.assertEqual([1, 3], population._bind_certificate_duties(receipt, duties, targets, report, 2))
        for field in ("committee", "committee_epoch", "participation_sha256", "credentials"):
            with self.subTest(field=field):
                wrong = deepcopy(targets)
                wrong[first][field] = "a" * 64 if field != "committee_epoch" else 2
                with self.assertRaisesRegex(ValueError, "authenticated parent assignment|exact native certificate duty"):
                    population._bind_certificate_duties(receipt, duties, wrong, report, 2)
        with self.assertRaisesRegex(ValueError, "missing its authenticated certificate duty"):
            population._bind_certificate_duties(receipt, duties, {(first[0], "arbitrary-role"): targets[first]}, report, 2)
        with self.assertRaisesRegex(ValueError, "planned genuine committee changes"):
            population._bind_certificate_duties(receipt, duties, targets, report, 3)
        with self.assertRaisesRegex(ValueError, "does not have a duty"):
            self.replay(requested=((first[0], "fabricated-role"),))

    def test_corrupt_or_wrongly_anchored_history_is_refused(self):
        with self.assertRaisesRegex(ValueError, "retained terminal checkpoint"):
            self.replay(terminal={**self.current, "state_root": self.handoff_heads[0]["state_root"]})
        with self.assertRaisesRegex(ValueError, "retained first checkpoint"):
            self.replay(first={**self.handoff_heads[0], "block_id": self.current["block_id"]})

        def misordered(_, height):
            index = 0 if height == 2 else height - 1
            return codec.loads(self.seals[index])

        with self.assertRaises(ValueError):
            self.replay(read_seal=misordered)

    def test_transcript_exports_exact_rows_only_after_the_terminal_checkpoint_verifies(self):
        def read_seal(_, height):
            return codec.loads(self.seals[height - 1])

        def export(output, checkpoint):
            return native.replay_to_transcript(output, self.roster.genesis, read_seal, checkpoint,
                                               backend=self.roster.fixture.crypto)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "duties.jsonl"
            receipt, _ = export(output, self.current)
            transcript = output.read_bytes()
            self.assertEqual(receipt["certificate_duties_sha256"],
                             sha256(b"SOVEREIGN/validator-certificate-duties/v1\x00" + transcript).hexdigest())
            rows = [codec.loads(line) for line in transcript.splitlines()]
            self.assertEqual(receipt["authenticated_role_block_duties"], sum("validator" in row for row in rows))
            self.assertEqual(receipt["certified_committee_handoffs"], [row for row in rows if "to_epoch" in row])

            with self.assertRaises(FileExistsError):
                export(output, self.current)
            self.assertEqual(transcript, output.read_bytes())

            wrong = {**self.current, "state_root": self.handoff_heads[0]["state_root"]}
            with self.assertRaisesRegex(ValueError, "retained terminal checkpoint"):
                export(root / "unverified.jsonl", wrong)
            self.assertEqual([output], list(root.iterdir()))

    def test_pinned_policy_requires_a_separately_signed_matching_checkpoint(self):
        backend = self.roster.fixture.crypto
        keysets = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in ("witness-a", "witness-b")}
        policy = {"schema": history.POLICY, "version": 1, "chain_id": self.chain.chain_id,
                  "witness_threshold": 2, "minimum_height": 1, "maximum_age_seconds": 20,
                  "witnesses": {name: ledger.make_policy(keys.values(), threshold=2)
                                for name, keys in keysets.items()}}
        for credentials in policy["witnesses"].values():
            del credentials["version"]
        statement = {**self.current, "schema": history.STATEMENT, "policy_digest": history.policy_digest(policy),
                     "policy_version": 1, "issued_at": 10, "valid_until": 29}
        bundle = history.assemble([history._sign(name, keys, statement, policy, backend)
                                   for name, keys in keysets.items()])
        root = self.roster.fixture.root
        policy_path, bundle_path = root / "duty-witness-policy.json", root / "duty-witness-bundle.json"
        wallet.write_json(policy_path, policy)
        wallet.write_json(bundle_path, bundle)
        pin = sha256(policy_path.read_bytes()).hexdigest()
        verified, _ = self.replay(witness=native.WitnessFiles(policy_path, bundle_path, pin, 11))
        self.assertTrue(verified["checkpoint_witness_signatures_verified"])
        self.assertFalse(verified["physical_independence_verified"])
        with self.assertRaisesRegex(ValueError, "independently retained file digest"):
            self.replay(witness=native.WitnessFiles(policy_path, bundle_path, "0" * 64, 11))
        with self.assertRaisesRegex(ValueError, "expired"):
            self.replay(witness=native.WitnessFiles(policy_path, bundle_path, pin, 29))
