from copy import deepcopy
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import history, ledger, wallet
from cryptogenesis.crypto import CryptoError
from qualification import device_hold
from qualification.device_broker import SignerJournal
from qualification.distributed_peer import signed_message
from qualification.live_admission import LiveRoutes
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from tests import test_sovereign_completion


class DeviceHoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = test_sovereign_completion.CompletionTests()
        cls.fixture.setUpClass()

    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        genesis = {**self.fixture.chain().genesis, "native_asset": {"symbol": "TEST", "decimals": 0}}
        self.chain = StandardNativeLedger(genesis, self.fixture.backend)
        self.validator = self.fixture.validators[0]
        self.key = self.fixture.keys[self.validator]["ml-dsa-65"]
        self.args = (self.root / "journal", self.chain.chain_id, self.validator, "ml-dsa-65", self.key.public_key)

    def phase(self, number, amount=11):
        fixture = self.fixture.seal(self.chain, self.fixture.transfer(self.chain, amount), number)
        body = fixture["native_block"]["body"]
        routes = LiveRoutes(self.chain, governed=True)
        value = routes.add(body)
        wire = signed_message(routes, {"kind": "precommit", "round": number, "validator": self.validator,
                                        "proposal": value})
        context = {"candidate": body, "announcement": {"body": body, "packet": fixture["proposal"]},
                   "prevotes": fixture["prevotes"], "timeout": fixture["timeouts"][0] if number else []}
        return wire, context, fixture

    def sign(self, wire):
        return self.fixture.backend.sign(self.key, wire)

    def test_committed_hold_blocks_existing_process_cached_vote_and_restart(self):
        wire, context, _ = self.phase(9)
        next_wire, next_context, _ = self.phase(10)
        with SignerJournal(*self.args, initialize=True) as running:
            original = running.sign(self.chain, wire, context, self.sign)
            self.assertEqual(running.sign(self.chain, wire, context, lambda _: self.fail("signed twice")), original)
            public = self.root / "public.json"
            wallet.write_json(public, self.key.public_key)
            hold = run([sys.executable, "-B", "-m", "qualification.device_hold", "--journal", str(self.args[0]),
                        "--chain-id", self.chain.chain_id, "--validator", self.validator, "--algorithm", "ml-dsa-65",
                        "--public-key", str(public), "hold", "--reason", "operator-hold"],
                       text=True, capture_output=True, check=True)
            retained = json.loads(hold.stdout)
            with SignerJournal(*self.args) as custodian:
                self.assertEqual(custodian.hold("operator-hold"), retained)
                with self.assertRaisesRegex(ValueError, "different incident hold"):
                    custodian.hold("device-unavailable")
            for statement, proof in ((wire, context), (next_wire, next_context)):
                with self.assertRaisesRegex(ValueError, "pending authorized recovery"):
                    running.sign(self.chain, statement, proof, lambda _: self.fail("held device signed"))
            self.assertEqual(running.db.execute("SELECT count(*) FROM votes").fetchone(), (1,))
        with SignerJournal(*self.args) as restarted:
            self.assertEqual(restarted.hold_record(), retained)
            self.assertEqual(retained["last_vote"], {"height": 1, "parent": self.chain.tip})
            with self.assertRaisesRegex(ValueError, "pending authorized recovery"):
                restarted.require_available()

    def test_device_provider_failure_denies_operation_without_forging_a_hold(self):
        wire, context, _ = self.phase(9)

        def temporarily_unavailable(_):
            raise CryptoError("disposable provider temporarily unavailable")

        with SignerJournal(*self.args, initialize=True) as guard:
            with self.assertRaisesRegex(CryptoError, "temporarily unavailable"):
                guard.sign(self.chain, wire, context, temporarily_unavailable)
            self.assertEqual(guard.db.execute("SELECT count(*) FROM votes").fetchone(), (0,))
            self.assertIsNone(guard.hold_record())
            guard.sign(self.chain, wire, context, self.sign)

    def test_report_uses_fresh_independent_quorum_and_exact_native_state(self):
        wire, context, fixture = self.phase(9)
        terminal = verify_certified(self.chain, fixture)
        seals = self.root / "seals"
        seals.mkdir()
        wallet.write_json(seals / "00000001.json", fixture)
        with SignerJournal(*self.args, initialize=True) as guard:
            guard.sign(self.chain, wire, context, self.sign)
            retained = guard.hold("device-unavailable")
        witness = {
            f"witness-{index}": wallet.new_keys(self.fixture.backend, ledger.PQ_ONLY_ALGORITHMS)
            for index in range(2)
        }
        policy = {"schema": history.POLICY, "chain_id": self.chain.chain_id, "version": 1,
                  "witnesses": {name: {"threshold": 2, "keys": {algorithm: key.public_key
                                                              for algorithm, key in keys.items()}}
                                for name, keys in witness.items()},
                  "witness_threshold": 2, "minimum_height": 1, "maximum_age_seconds": 30}
        pin = history.policy_digest(policy)
        statement = {"schema": history.STATEMENT, "chain_id": terminal.chain_id, "height": terminal.height,
                     "block_id": terminal.tip, "state_root": terminal.state_commitment(), "policy_digest": pin,
                     "policy_version": 1, "issued_at": 10, "valid_until": 40}

        def bundle(claim):
            return {"schema": history.BUNDLE, "statement": claim, "approvals": {
                name: wallet.sign_message(self.fixture.backend, keys, history.checkpoint_message(claim))
                for name, keys in witness.items()}}

        with SignerJournal(*self.args, read_only=True) as guard:
            arguments = (guard, self.chain.genesis, seals, policy, pin)
            result = device_hold.verify_context(*arguments, bundle(statement), minimum_height=1, at_unix=11)
            self.assertEqual(result["hold"], retained)
            self.assertTrue(result["local_signing_held"] and result["native_history_verified"])
            self.assertTrue(result["held_key_enrolled_at_checkpoint"])
            self.assertFalse(result["resumption_authorized"])
            with self.assertRaisesRegex(ValueError, "expired"):
                device_hold.verify_context(*arguments, bundle(statement), minimum_height=1, at_unix=40)
            false_root = {**statement, "state_root": "a" * 96 + ":" + "b" * 96}
            with self.assertRaisesRegex(ValueError, "witnessed root"):
                device_hold.verify_context(*arguments, bundle(false_root), minimum_height=1, at_unix=11)
            incomplete = deepcopy(bundle(statement))
            del incomplete["approvals"]["witness-0"]
            with self.assertRaisesRegex(ValueError, "witness quorum"):
                device_hold.verify_context(*arguments, incomplete, minimum_height=1, at_unix=11)
        with SignerJournal(*self.args) as guard:
            self.assertEqual(guard.hold_record(), retained)
