"""Prove the broker's retained key cutover and custody on a valueless TEST history."""

from contextlib import closing, redirect_stderr
from io import BytesIO, StringIO
import os
from pathlib import Path
import socket
import socketserver
from struct import pack, unpack
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from cryptogenesis import archive, codec, history, history_renewal, ledger, wallet
from qualification import device_broker
from qualification.distributed_peer import signed_message
from qualification.live_admission import LiveRoutes
from qualification.native_history import NativeHistory
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from tests import test_sovereign_completion


class DeviceSignerContinuityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_sovereign_completion.CompletionTests.setUpClass()

    def setUp(self):
        self.fixture = test_sovereign_completion.CompletionTests()
        self.fixture.keys = dict(self.fixture.keys)
        self.backend = self.fixture.backend
        self.genesis = {**self.fixture.chain().genesis, "native_asset": {"symbol": "TEST", "decimals": 0}}
        self.initial = StandardNativeLedger(self.genesis, self.backend)
        self.role = self.fixture.validators[0]
        self.algorithm = ledger.PQ_ONLY_ALGORITHMS[0]
        self.old = self.fixture.keys[self.role][self.algorithm]
        self.first_seal = self.fixture.seal(self.initial, self.fixture.transfer(self.initial))
        self.first = verify_certified(self.initial, self.first_seal)
        self.checkpoint = {"chain_id": self.first.chain_id, "height": self.first.height, "block_id": self.first.tip}
        workspace = TemporaryDirectory(prefix="sg-")
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)

    def arguments(self, key, name="journal"):
        return self.root / name, self.first.chain_id, self.role, self.algorithm, key.public_key

    def replay(self, *seals):
        return NativeHistory(self.genesis, self.initial.chain_id, lambda height: seals[height - 1],
                             retain_blocks=False, backend=self.backend)

    def rotation(self):
        keys = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        body = self.first.transaction("rotate_validator", "governance", {
            "validator": self.role, "policy": ledger.make_policy(keys.values(), version=2),
        })
        item = ledger.envelope(body, proof=wallet.sign_message(self.backend, keys, ledger.proof_message(body)),
                               approvals={name: wallet.sign_message(self.backend, self.fixture.keys[name],
                                                                   ledger.tx_message(body))
                                          for name in self.fixture.governors[:3]})
        seal = self.fixture.seal(self.first, item)
        return verify_certified(self.first, seal), seal, keys

    def next_vote(self, parent):
        seal = self.fixture.seal(parent, self.fixture.transfer(parent))
        candidate = seal["native_block"]["body"]
        rules = LiveRoutes(parent, governed=True)
        proposal = rules.add(candidate)
        message = signed_message(rules, {"kind": "precommit", "round": 0, "validator": self.role, "proposal": proposal})
        evidence = {"candidate": candidate, "announcement": {"body": candidate, "packet": seal["proposal"]},
                    "prevotes": seal["prevotes"], "timeout": []}
        return message, evidence

    def test_normal_broker_and_restart_keep_the_observed_rotation(self):
        rotated, rotation_seal, _ = self.rotation()
        command = ["--chain-id", self.first.chain_id, "--validator", self.role, "--algorithm", self.algorithm,
                   "--client-uid", str(os.geteuid()), "--key-uri", "pkcs11:object=test",
                   "--module-sha256", "a" * 64]
        for name in ("journal", "socket", "genesis", "trust-state", "seals", "head", "public-key", "module"):
            command += ["--" + name, str(self.root / name)]
        (self.root / "seals").mkdir()
        for index, seal in enumerate((self.first_seal, rotation_seal), 1):
            wallet.write_json(self.root / "seals" / f"{index:08d}.json", seal)
        wallet.write_json(self.root / "genesis", self.genesis)
        wallet.write_json(self.root / "public-key", self.old.public_key)
        archive_file = self.root / "signed.jsonl"
        archive.write_archive(archive_file, self.genesis, [self.first_seal["native_block"]], crypto=self.backend)
        witnesses, keys = self.fixture.witnesses(self.first)
        now = int(time())
        bundle = self.fixture.witness_bundle(self.first, witnesses, keys, now)
        history_renewal.bootstrap(self.root / "trust-state", archive_file, witnesses,
                                  history.policy_digest(witnesses), bundle, at_unix=now)
        wallet.write_json(self.root / "head", {"height": 1, "tip": self.first.tip})
        wire, evidence = self.next_vote(self.first)
        proof = codec.canonical(evidence)
        header = codec.canonical({"schema": device_broker.EVIDENCE_SCHEMA, "request": "b" * 64,
                                  "algorithm": self.algorithm, "public_key": self.old.public_key,
                                  "message_length": len(wire), "evidence_length": len(proof)})
        incoming = BytesIO(pack("!I", len(header)) + header + wire + proof)
        responses = []

        class LocalRequest:
            def getsockopt(self, level, option, length):
                if (level, option, length) != (socket.SOL_SOCKET, socket.SO_PEERCRED, 12):
                    raise ValueError("unexpected peer identity query")
                return pack("=iII", os.getpid(), os.geteuid(), os.getegid())

            def settimeout(self, timeout):
                pass

            def recv(self, count):
                return incoming.read(count)

            def sendall(self, payload):
                responses.append(payload)

        class OneRequestServer:
            # This test exercises the real broker entry point and message handler with an in-process transport.
            def __init__(self, path, handler):
                Path(path).touch(exist_ok=False)
                self.handler = handler

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def serve_forever(self):
                self.handler(LocalRequest(), None, self)

        def disposable_provider(crypto, *_):
            return lambda message: crypto.sign(self.old, message)

        with patch.object(device_broker, "ProviderDevice", side_effect=disposable_provider) as provider:
            with patch.object(socketserver, "UnixStreamServer", OneRequestServer):
                device_broker.main([*command, "--initialize-new-device"])
            response, = responses
            self.assertEqual(unpack("!I", response[:4])[0], len(response) - 4)
            verified = codec.loads(response[4:])
            self.assertEqual(verified["request"], "b" * 64)
            self.assertTrue(self.backend.verify(self.algorithm, self.old.public_key, verified["signature"], wire))

            for height, tip, reason in ((2, rotated.tip, "no active signing seat"),
                                        (1, self.first.tip, "below its durable certified head")):
                wallet.write_json(self.root / "head", {"height": height, "tip": tip}, replace=True)
                with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as stopped:
                    device_broker.main(command)
                self.assertEqual(stopped.exception.code, 2)
                self.assertIn(reason, error.getvalue())
            self.assertEqual(provider.call_count, 3)
        self.assertFalse((self.root / "socket").exists())
        with device_broker.SignerJournal(*self.arguments(self.old), read_only=True) as retained:
            self.assertEqual(retained._certified_head(), (2, rotated.tip))
            self.assertEqual(retained.db.execute("SELECT count(*) FROM votes").fetchone(), (1,))

    def test_replay_rejects_a_different_certified_history_and_allows_the_new_key(self):
        rotated, rotation_seal, keys = self.rotation()
        other_seal = self.fixture.seal(self.first, self.fixture.transfer(self.first, 23))
        other = verify_certified(self.first, other_seal)
        stale_wire, stale_evidence = self.next_vote(self.first)
        self.fixture.keys[self.role] = keys
        with device_broker.SignerJournal(*self.arguments(self.old), initialize=True) as old:
            with closing(self.replay(self.first_seal, rotation_seal)) as proven:
                old.observe_certified_head(proven, 2, rotated.tip, checkpoint=self.checkpoint)
        with device_broker.SignerJournal(*self.arguments(self.old)) as resumed:
            with closing(self.replay(self.first_seal, other_seal)) as fork:
                with self.assertRaisesRegex(ledger.LedgerError, "does not extend its durable certified head"):
                    resumed.observe_certified_head(fork, 2, other.tip, checkpoint=self.checkpoint)
                self.assertEqual(fork.ledger.height, 0)
            with self.assertRaisesRegex(ledger.LedgerError, "differs from its durable certified head"):
                resumed.sign(self.first, stale_wire, stale_evidence, lambda _: self.fail("old key reached the provider"))
        with device_broker.SignerJournal(*self.arguments(keys[self.algorithm], "rotation"), initialize=True) as new:
            with closing(self.replay(self.first_seal, rotation_seal)) as proven:
                new.observe_certified_head(proven, 2, rotated.tip, checkpoint=self.checkpoint)
            wire, evidence = self.next_vote(rotated)
            new_key = keys[self.algorithm]
            signature = new.sign(rotated, wire, evidence, lambda data: self.backend.sign(new_key, data))
            self.assertTrue(self.backend.verify(self.algorithm, new_key.public_key, signature, wire))

    def test_legacy_journal_preserves_its_last_voted_parent(self):
        alternate_seal = self.fixture.seal(self.initial, self.fixture.transfer(self.initial, 29))
        alternate = verify_certified(self.initial, alternate_seal)
        alternate_pin = {**self.checkpoint, "block_id": alternate.tip}
        with device_broker.SignerJournal(*self.arguments(self.old), initialize=True) as guard:
            wire, evidence = self.next_vote(self.first)
            guard.sign(self.first, wire, evidence, lambda data: self.backend.sign(self.old, data))
        with device_broker.SignerJournal(*self.arguments(self.old)) as restarted:
            with closing(self.replay(alternate_seal)) as fork:
                with self.assertRaisesRegex(ledger.LedgerError, "does not extend its durable certified head or vote parent"):
                    restarted.observe_certified_head(fork, 1, alternate.tip, checkpoint=alternate_pin)
                self.assertIsNone(restarted._certified_head())
            with closing(self.replay(self.first_seal)) as valid:
                restarted.observe_certified_head(valid, 1, self.first.tip, checkpoint=self.checkpoint)
            self.assertEqual(restarted._certified_head(), (1, self.first.tip))

    def test_serving_lock_is_exclusive_across_processes_and_does_not_block_a_hold(self):
        arguments = self.arguments(self.old)
        code = (
            "import sys\n"
            "from qualification.device_broker import SignerJournal\n"
            "with SignerJournal(*sys.argv[1:]) as guard, guard.exclusive_broker():\n"
            "    print('broker owns journal')\n"
        )
        command = [sys.executable, "-B", "-c", code, *map(str, arguments)]
        with device_broker.SignerJournal(*arguments, initialize=True) as guard, guard.exclusive_broker():
            contender = run(command, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(contender.returncode, 0)
            self.assertIn("a device broker already owns this signer journal", contender.stderr)
            with device_broker.SignerJournal(*arguments) as operator:
                operator.hold("operator-hold")
            with self.assertRaisesRegex(ledger.LedgerError, "pending authorized recovery"):
                guard.require_available()
        restarted = run(command, capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(restarted.stdout.strip(), "broker owns journal")
