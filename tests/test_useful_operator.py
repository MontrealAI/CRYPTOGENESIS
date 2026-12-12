"""Local signed TEST lifecycle with a fresh registration and two fixture witnesses."""

from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import governance, guardian_test, history, ledger, useful_operator as operator, wallet
from cryptogenesis import validator_registry_governance as registry
from cryptogenesis.peer_tls import Endpoint
from qualification import committee_rotation_campaign as campaign, proof_components
from qualification.guardian_genesis import witnessed_targets
from qualification.wallet_journey import SealingFixture


class OperatorTests(TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.public = cls.root / "public"
        cls.storage = cls.root / "local"
        cls.storage.mkdir(mode=0o700)
        roles = ("member-0", "member-1", "member-2", "member-3", "entrant")
        endpoints = {name: Endpoint("127.0.0.1", 10000 + i, name + ".test",
                                    sha256(name.encode()).hexdigest()) for i, name in enumerate(roles)}
        transport = campaign.CommitteeTestTransport(endpoints, {peer.pin for peer in endpoints.values()})
        founders = roles[:4]
        provider = ledger.OpenSSLCrypto()
        genesis, keys, _, evidence, records, tree = campaign.fixture(provider, transport, founders)
        wallet.write_json(cls.public / "genesis.json", genesis)
        chain = campaign.StandardNativeLedger(genesis, provider)
        cls.base = campaign.checkpoint(chain)
        role = roles[-1]
        public = guardian_test.create_verified_identity(chain, role, cls.storage)
        registration = wallet.read_json(public)
        guardian_test.verify_identity(chain, registration)
        keys[role] = wallet.load_wallet(cls.storage / role / "wallet-1.json", provider)
        policy = registration["policy"]
        principal = records[role]["operator"]
        record = registry.member_record(role, policy, principal, evidence[role], campaign.payee(role))

        def sign(parent, kind, **extra):
            change = dict(kind=kind, role=role, prior_registry=tree.summary,
                          proof=tree.prove_role(role), signing_policy=policy, **extra)
            item = campaign.envelope(parent, change, founders, evidence, keys, transport)
            request = governance.prepare_request(parent, ledger.SOV_DYNAMIC_ROSTER_OPERATION,
                                                 item["body"]["payload"], valid_for=1)
            action = "join" if kind == registry.REGISTER else "retire"
            preview = operator.review(parent, role, action, request)
            out = cls.root / f"{action}.json"
            operator.review(parent, role, action, request, approved=preview["request_id"],
                            storage=cls.storage, output=out)
            item["proof"]["possession"] = wallet.read_json(out)["possession"]
            return item, request

        def advance(parent, item):
            fixture = SealingFixture(parent, founders, keys)
            fixture.include(item)
            packet = proof_components.prepare(dict(source="peer-sync", seal=fixture.seals[0]),
                                              "seal", proof_components.anchor(parent))
            proof_components.publish(cls.public / "seals" / f"{fixture.ledger.height:08}", packet)
            return fixture.ledger

        entry, cls.registration = sign(chain, registry.REGISTER, operator=principal,
                                       operator_evidence=evidence[role], payee=campaign.payee(role))
        chain = advance(chain, entry)
        tree = tree.add(record)
        cls.joined = campaign.checkpoint(chain)
        chain = advance(chain, campaign.payment(chain, keys, 17))
        exit_item, cls.exit_request = sign(chain, registry.EXIT)
        cls.standby = campaign.checkpoint(chain)
        chain = advance(chain, exit_item)
        cls.terminal = campaign.checkpoint(chain)
        cls.excluded = endpoints[role].pin not in transport.allowed_at(chain)
        policy_file, pin, previous, current, wrong = witnessed_targets(
            cls.public, cls.storage, provider, cls.joined, cls.terminal)
        cls.witness = dict(witness_policy=wallet.read_json(policy_file), witness_pin=pin,
                           previous=wallet.read_json(previous))
        cls.current = wallet.read_json(current)
        cls.wrong = wallet.read_json(wrong)
        wallet.write_json(cls.root / "terminal.json", cls.terminal)

    def test_exit_and_enrollment_proofs_are_accepted_on_the_same_history(self):
        _, joined = operator.replay(self.public, "entrant", self.joined)
        self.assertEqual(joined["roster_status"], "standby")
        _, final = operator.replay(self.public, "entrant", self.terminal, previous=self.joined)
        self.assertEqual((final["joins"], final["exits"], final["roster_status"]), (1, 1, "retired"))
        self.assertEqual(final["certified_exit"]["before_test"], final["certified_exit"]["after_test"])
        self.assertTrue(self.excluded)
        self.assertFalse(final["eligible"] or final["live_credit"] or final["service_started"])

    def test_signed_keyless_restore_and_no_replacement(self):
        target = self.root / "recovery"
        _, result = operator.replay(self.public, "member-0", self.current, destination=target, **self.witness)
        self.assertEqual(result["checkpoint"], self.terminal)
        self.assertTrue(result["keyless_restore"] and result["previous_checked"] and result["reopened_without_source"])
        self.assertEqual(operator.check_restore(target, self.terminal), 0)
        self.assertEqual(result["cosigned"], 3)
        self.assertEqual(wallet.read_json(target / "checkpoint.json"), self.terminal)
        self.assertFalse(list(target.rglob("wallet*")) or list(target.rglob("round-*")))
        with self.assertRaises(ValueError):
            operator.replay(self.public, "member-0", self.current, destination=target, **self.witness)

    def test_conflicting_signed_state_is_not_published(self):
        target = self.root / "failed"
        with self.assertRaisesRegex(ValueError, "retained checkpoint"):
            operator.replay(self.public, "entrant", self.wrong, destination=target, **self.witness)
        self.assertFalse(target.exists())

    def test_rejects_rollback_signed_downgrade_and_witness_mismatch(self):
        with self.assertRaises(ValueError):
            operator.replay(self.public, "entrant", self.joined, previous=self.terminal)
        with self.assertRaises((ValueError, KeyError)):
            operator.replay(self.public, "entrant", self.current)
        with self.assertRaises(history.HistoryError):
            operator.replay(self.public, "entrant", self.current,
                            **{**self.witness, "witness_pin": self.terminal["tip"]})
        with self.assertRaises(ValueError):
            operator.replay(self.public, "entrant", self.terminal,
                            previous=dict(self.joined, state_root=self.terminal["state_root"]))

    def test_request_scope_cannot_change_and_standby_cannot_reenroll(self):
        chain, _ = operator.replay(self.public, "entrant", self.standby)
        with self.assertRaises(ValueError):
            operator.review(chain, "other", "retire", self.exit_request)
        with self.assertRaises(ValueError):
            operator.review(chain, "entrant", "join", self.exit_request)
        with self.assertRaises(ValueError):
            operator.review(chain, "entrant", "retire", self.exit_request, approved="unapproved",
                            storage=self.storage, output=self.root / "unexpected-proof.json")
        self.assertFalse((self.root / "unexpected-proof.json").exists())
        with self.assertRaises(ValueError):
            operator.review(chain, "entrant", "join", self.registration)
        with self.assertRaisesRegex(ValueError, "already present"):
            guardian_test.create_verified_identity(chain, "entrant", self.storage)

    def test_guide_preflight_and_checkpoint_requirements(self):
        with redirect_stdout(StringIO()) as guide:
            self.assertEqual(operator.main(["--lang", "fr"]), 0)
        self.assertIn("approbation", guide.getvalue())
        with redirect_stderr(StringIO()) as failure:
            self.assertEqual(operator.main(["verify", "--human", "--lang", "fr"]), 2)
        self.assertIn("--no-compile", failure.getvalue())
        with self.assertRaises(ValueError):
            operator.replay(self.public, "entrant", self.terminal, previous=self.witness["previous"])
        with self.assertRaises(ValueError):
            operator.replay(self.public, "entrant", self.terminal, destination=self.public / "outside")

    def test_french_cli_distinguishes_retired_from_active(self):
        args = ["--evidence", str(self.public), "--checkpoint", str(self.root / "terminal.json"),
                "--role", "entrant", "--lang", "fr"]
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(operator.main(["retire", *args]), 0)
        self.assertIn("Retrait définitif", json.loads(stdout.getvalue())["next_action"])
        with redirect_stdout(StringIO()) as human:
            self.assertEqual(operator.main(["--human", "retire", *args]), 0)
        self.assertIn("Certificats signés", human.getvalue())
        with redirect_stderr(StringIO()) as stderr:
            self.assertEqual(operator.main(["validate", *args]), 2)
        self.assertEqual(json.loads(stderr.getvalue())["result"], "HOLD")
