"""Exercise nonce-bound independent pin acceptance and durable journal recovery."""

from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import archive, crypto, history, history_renewal as renewal, ledger, pin_floor, wallet


NOW = 130


class PinFloorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend = crypto.OpenSSLCrypto()
        algorithms = ledger.PQ_ONLY_ALGORITHMS
        validators = ("v1", "v2", "v3", "v4")
        keys = {name: wallet.new_keys(backend, algorithms) for name in ("alice", "bob", *validators)}
        genesis = ledger.make_genesis(
            {name: {"balance": 50, "policy": ledger.make_policy(keys[name].values())}
             for name in ("alice", "bob")},
            {name: ledger.make_policy(keys[name].values()) for name in validators},
            pq_only=True,
        )
        chain = ledger.Ledger(genesis, crypto=backend)
        root = TemporaryDirectory(prefix="crg-pin-floor-archives-")
        cls.addClassCleanup(root.cleanup)
        cls.paths, cls.tips, blocks = [], [], []
        for amount in (1, 2):
            tx = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
            body = chain.prepare_block([ledger.envelope(tx, wallet.sign_message(backend, keys["alice"],
                                                                               ledger.tx_message(tx)))])
            block = {"body": body, "certificate": {
                name: wallet.sign_message(backend, keys[name], ledger.block_message(body))
                for name in validators[:chain.quorum]
            }}
            chain.commit(block)
            blocks.append(block)
            path = Path(root.name) / f"height-{chain.height}.jsonl"
            archive.write_archive(path, genesis, blocks)
            cls.paths.append(path)
            cls.tips.append(chain.tip)

        cls.history_policy, cls.history_keys = renewal._fixture_policy(chain.chain_id, 1, algorithms, backend)
        cls.next_policy, next_keys = renewal._fixture_policy(chain.chain_id, 2, algorithms, backend)
        cls.history_pin = history.policy_digest(cls.history_policy)
        cls.bundles = [cls._bundle(path, tip, cls.history_policy, cls.history_keys, 100 + index * 20, backend)
                       for index, (path, tip) in enumerate(zip(cls.paths, cls.tips))]
        cls.next_bundle = cls._bundle(cls.paths[1], cls.tips[1], cls.next_policy, next_keys, 120, backend)
        previous = history.retained_anchor(cls.bundles[0]["statement"])
        transition = renewal.renewal_statement(previous, cls.next_bundle["statement"])
        cls.handover = renewal.assemble([
            renewal._make_approval(transition, side, name, keyset, policy, backend)
            for side, policy, keysets in (("outgoing", cls.history_policy, cls.history_keys),
                                          ("incoming", cls.next_policy, next_keys))
            for name, keyset in list(keysets.items())[:2]
        ])
        cls.floor_keys = {f"custodian-{i}": wallet.new_keys(backend, algorithms) for i in range(4)}
        cls.floor_policy = {
            "schema": history.POLICY, "chain_id": chain.chain_id, "version": 1, "witness_threshold": 3,
            "minimum_height": 1, "maximum_age_seconds": 120,
            "witnesses": {name: {"threshold": 2, "keys": {suite: key.public_key for suite, key in keyset.items()}}
                          for name, keyset in cls.floor_keys.items()},
        }
        cls.floor_pin = history.policy_digest(cls.floor_policy)

    @staticmethod
    def _bundle(path, tip, policy, keysets, issued, backend):
        statement = history.create_statement(path, policy, history.policy_digest(policy), expected_tip=tip,
                                             issued_at=issued, valid_until=issued + 100, backend=backend)
        return history.assemble([history._sign(name, keys, statement, policy, backend)
                                 for name, keys in list(keysets.items())[:policy["witness_threshold"]]])

    def setUp(self):
        root = TemporaryDirectory(prefix="crg-pin-floor-recovery-")
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.client = self._state("client")
        self.custodians = {name: self._state(name) for name in self.floor_keys}
        self.pins = (self.floor_policy, self.floor_pin, self.history_pin)

    def _state(self, name):
        state = self.root / name
        renewal.bootstrap(state, self.paths[0], self.history_policy, self.history_pin, self.bundles[0], at_unix=105)
        return state

    def _advance(self, state, *, rotate=False):
        if rotate:
            return renewal.advance(state, self.paths[1], self.next_bundle, at_unix=NOW,
                                   new_policy=self.next_policy, renewal=self.handover)
        return renewal.advance(state, self.paths[1], self.bundles[1], at_unix=NOW)

    def _response(self, request, index, height):
        name = list(self.custodians)[index]
        return pin_floor.respond(self.custodians[name], self.paths[height - 1], *self.pins, request,
                                 authority=name, keyset=self.floor_keys[name], at_unix=NOW)

    def _verify(self, state, height, request, responses):
        return pin_floor.verify(state, self.paths[height - 1], *self.pins, request, responses, at_unix=NOW)

    def test_whole_client_restore_requires_challenge_fresh_independent_quorum(self):
        previous = self.root / "client-backup"
        shutil.copytree(self.client, previous)
        self._advance(self.client)
        for state in list(self.custodians.values())[:3]:
            self._advance(state)

        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        responses = [self._response(request, index, height) for index, height in enumerate((2, 2, 2, 1))]
        result = self._verify(self.client, 2, request, responses)
        self.assertEqual(result["checkpoint"]["block_id"], self.tips[1])
        self.assertEqual(result["retained_by"], ["custodian-0", "custodian-1", "custodian-2"])
        # An internally consistent backup is valid to an incumbent client before expiry.
        self.assertEqual(renewal.retained_checkpoint(previous, at_unix=NOW)["height"], 1)
        self.assertTrue(renewal.audit(previous, self.paths[0], self.history_pin)["verified"])
        new_request = pin_floor.challenge(*self.pins, at_unix=NOW)
        with self.assertRaisesRegex(history.HistoryError, "current challenge"):
            self._verify(previous, 1, new_request, responses)
        shifted = [self._response(new_request, index, height) for index, height in ((1, 2), (2, 2), (3, 1))]
        with self.assertRaisesRegex(history.HistoryError, "rolls back"):
            self._verify(previous, 1, new_request, shifted)
        self._advance(previous)
        shifted.append(self._response(new_request, 0, 2))
        self.assertEqual(self._verify(previous, 2, new_request, shifted)["checkpoint"]["height"], 2)

    def test_requires_exact_head_custody_and_independent_identities(self):
        self._advance(self.client)
        for state in list(self.custodians.values())[:2]:
            self._advance(state)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        replies = [self._response(request, index, height) for index, height in enumerate((2, 2, 1))]
        with self.assertRaisesRegex(history.HistoryError, "exact proposed checkpoint"):
            self._verify(self.client, 2, request, replies)
        with self.assertRaisesRegex(history.HistoryError, "custodian quorum"):
            self._verify(self.client, 2, request, replies[:2])
        with self.assertRaisesRegex(history.HistoryError, "duplicate custodian"):
            self._verify(self.client, 2, request, [replies[0]] * 3)
        weak = deepcopy(replies)
        weak[0]["signatures"].pop("slh-dsa-sha2-128f")
        with self.assertRaisesRegex(history.HistoryError, "response signatures"):
            self._verify(self.client, 2, request, weak)
        with self.assertRaisesRegex(history.HistoryError, "expired"):
            pin_floor.verify(self.client, self.paths[1], *self.pins, request, replies, at_unix=request["valid_until"])

    def test_history_witness_rotation_and_key_separation(self):
        for state in (self.client, *self.custodians.values()):
            self._advance(state, rotate=True)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        result = self._verify(self.client, 2, request, [self._response(request, i, 2) for i in range(3)])
        self.assertEqual(result["checkpoint_anchor"]["policy_version"], 2)
        invalid = dict(self.history_policy, witness_threshold=3)
        invalid_pins = (invalid, history.policy_digest(invalid), self.history_pin)
        invalid_request = pin_floor.challenge(*invalid_pins, at_unix=NOW)
        name, keys = next(iter(self.history_keys.items()))
        with self.assertRaisesRegex(history.HistoryError, "reused by a checkpoint witness"):
            pin_floor.respond(self.client, self.paths[1], *invalid_pins, invalid_request,
                              authority=name, keyset=keys, at_unix=NOW)

    def _trusted_bytes(self):
        paths = [self.client / renewal.STATE_NAME, *sorted((self.client / "evidence").glob("*.json"))]
        return {path.relative_to(self.client): path.read_bytes() for path in paths}

    def test_recovery_never_publishes_a_successor_without_exact_quorum(self):
        for state in list(self.custodians.values())[:2]:
            self._advance(state)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        responses = [self._response(request, index, height) for index, height in enumerate((2, 2, 1))]
        before = self._trusted_bytes()
        with patch("cryptogenesis.pin_floor.time.time", return_value=NOW):
            with self.assertRaisesRegex(history.HistoryError, "exact proposed checkpoint"):
                pin_floor.recover(self.client, self.paths[1], *self.pins, request, responses, self.bundles[1])
            self.assertEqual(self._trusted_bytes(), before)
            self._advance(self.custodians["custodian-3"])
            responses.append(self._response(request, 3, 2))
            result = pin_floor.recover(self.client, self.paths[1], *self.pins, request, responses, self.bundles[1])
        self.assertEqual(result["previous_anchor"]["height"], 1)
        self.assertEqual(result["anchor"]["block_id"], self.tips[1])
        self.assertEqual(result["retained_by"], ["custodian-0", "custodian-1", "custodian-3"])
        self.assertEqual(result["audited_records"], 2)
        self.assertEqual(renewal.retained_checkpoint(self.client, at_unix=NOW)["block_id"], self.tips[1])
        self.assertTrue(renewal.audit(self.client, self.paths[1], self.history_pin)["verified"])

    def test_recovery_of_a_renewed_witness_policy_requires_joint_approval(self):
        for state in list(self.custodians.values())[:3]:
            self._advance(state, rotate=True)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        responses = [self._response(request, i, 2) for i in range(3)]
        before = self._trusted_bytes()
        with patch("cryptogenesis.pin_floor.time.time", return_value=NOW):
            with self.assertRaisesRegex(history.HistoryError, "both required"):
                pin_floor.recover(self.client, self.paths[1], *self.pins, request, responses, self.next_bundle,
                                  new_policy=self.next_policy)
            self.assertEqual(self._trusted_bytes(), before)
            result = pin_floor.recover(self.client, self.paths[1], *self.pins, request, responses, self.next_bundle,
                                       new_policy=self.next_policy, renewal=self.handover)
        self.assertEqual(result["mode"], "renewed-policy")
        self.assertEqual(result["anchor"]["policy_digest"], history.policy_digest(self.next_policy))
        self.assertTrue(renewal.audit(self.client, self.paths[1], self.history_pin)["verified"])

    def test_recovery_freshness_is_rechecked_before_state_publication(self):
        for state in list(self.custodians.values())[:3]:
            self._advance(state)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        responses = [self._response(request, i, 2) for i in range(3)]
        before = (self.client / renewal.STATE_NAME).read_bytes()
        with patch("cryptogenesis.pin_floor.time.time", side_effect=(NOW, NOW, request["valid_until"])):
            with self.assertRaisesRegex(history.HistoryError, "expired before publication"):
                pin_floor.recover(self.client, self.paths[1], *self.pins, request, responses, self.bundles[1])
        self.assertEqual((self.client / renewal.STATE_NAME).read_bytes(), before)
        self.assertEqual(len(list((self.client / "evidence").glob("*.json"))), 2)
        retry_at = request["valid_until"]
        fresh = pin_floor.challenge(*self.pins, at_unix=retry_at)
        responses = [pin_floor.respond(state, self.paths[1], *self.pins, fresh, authority=name,
                                       keyset=self.floor_keys[name], at_unix=retry_at)
                     for name, state in list(self.custodians.items())[:3]]
        with patch("cryptogenesis.pin_floor.time.time", return_value=retry_at):
            result = pin_floor.recover(self.client, self.paths[1], *self.pins, fresh, responses, self.bundles[1])
        self.assertEqual(result["audited_records"], 2)

    def test_recovery_cli_reopens_before_and_after_pointer_publication(self):
        for state in list(self.custodians.values())[:3]:
            self._advance(state)
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        policy, challenge, checkpoint = (self.root / name for name in ("policy.json", "challenge.json", "head.json"))
        wallet.write_json(policy, self.floor_policy)
        wallet.write_json(challenge, request)
        wallet.write_json(checkpoint, self.bundles[1])
        args = ["recover", str(self.paths[1]), "--state", str(self.client), "--checkpoint", str(checkpoint),
                "--challenge", str(challenge), "--pin-policy", str(policy), "--pin-policy-digest", self.floor_pin,
                "--initial-history-policy-digest", self.history_pin]
        for index in range(3):
            response = self.root / f"response-{index}.json"
            wallet.write_json(response, self._response(request, index, 2))
            args.extend(["--response", str(response)])
        command = """
import os
from pathlib import Path
import sys
from unittest.mock import patch

from cryptogenesis import history_renewal, pin_floor, wallet

boundary, now, *args = sys.argv[1:]
original = wallet.write_json

def interrupt(path, *args, **kwargs):
    if Path(path).name == history_renewal.STATE_NAME:
        if boundary == "before":
            os._exit(73)
        original(path, *args, **kwargs)
        os._exit(74)
    return original(path, *args, **kwargs)

with patch("cryptogenesis.pin_floor.time.time", return_value=int(now)), patch.object(wallet, "write_json", interrupt):
    pin_floor.main(args)
"""
        for boundary, code, height in (("before", 73, 1), ("after", 74, 2)):
            with self.subTest(boundary=boundary):
                child = subprocess.run([sys.executable, "-c", command, boundary, str(NOW), *args],
                                       capture_output=True, timeout=60)
                self.assertEqual(child.returncode, code, child.stderr.decode("utf-8", errors="replace"))
                verified = renewal.retained_checkpoint(self.client, at_unix=NOW)
                self.assertEqual(verified["block_id"], self.tips[height - 1])
                self.assertEqual(len(list((self.client / "evidence").glob("*.json"))), 2)
                self.assertTrue(renewal.audit(self.client, self.paths[height - 1], self.history_pin)["verified"])

    def test_custodian_reopen_before_and_after_the_durable_commit(self):
        checkpoint = self.root / "successor.json"
        wallet.write_json(checkpoint, self.bundles[1])
        command = """
import os
from pathlib import Path
import sys
from cryptogenesis import history_renewal, wallet

state, archive, checkpoint, boundary, now = sys.argv[1:]
original = wallet.write_json

def interrupt(path, *args, **kwargs):
    if Path(path).name == history_renewal.STATE_NAME:
        if boundary == "before":
            os._exit(73)
        original(path, *args, **kwargs)
        os._exit(74)
    return original(path, *args, **kwargs)

wallet.write_json = interrupt
history_renewal.advance(Path(state), Path(archive), wallet.read_json(Path(checkpoint)), at_unix=int(now))
"""
        request = pin_floor.challenge(*self.pins, at_unix=NOW)
        for boundary, code, height in (("before", 73, 1), ("after", 74, 2)):
            with self.subTest(boundary=boundary):
                child = subprocess.run([sys.executable, "-c", command, str(self.custodians["custodian-0"]),
                                        str(self.paths[1]), str(checkpoint), boundary, str(NOW)],
                                       capture_output=True, timeout=30)
                self.assertEqual(child.returncode, code, child.stderr.decode("utf-8", errors="replace"))
                proof = self._response(request, 0, height)
                self.assertEqual(proof["statement"]["anchor"]["height"], height)
                self.assertEqual(len(proof["signatures"]), 2)

    def test_operating_commands_enroll_issue_respond_and_verify(self):
        secret, public = self.root / "new-wallet.json", self.root / "new-public.json"
        self.assertEqual(pin_floor.main(["init", "--authority", "new-custodian", "--wallet", str(secret),
                                        "--public-output", str(public)]), 0)
        self.assertEqual(set(wallet.read_json(public)["keys"]), set(ledger.PQ_ONLY_ALGORITHMS))
        self.assertEqual(secret.stat().st_mode & 0o077, 0)
        policy_path, challenge_path = self.root / "policy.json", self.root / "challenge.json"
        wallet.write_json(policy_path, self.floor_policy)
        pins = ["--pin-policy", str(policy_path), "--pin-policy-digest", self.floor_pin,
                "--initial-history-policy-digest", self.history_pin]
        bundle = []
        with patch("cryptogenesis.pin_floor.time.time", return_value=NOW), redirect_stdout(StringIO()) as stdout:
            self.assertEqual(pin_floor.main(["challenge", *pins, "--output", str(challenge_path)]), 0)
            for name, state in list(self.custodians.items())[:3]:
                secret, response = self.root / f"{name}.wallet.json", self.root / f"{name}.response.json"
                wallet.save_wallet(secret, self.floor_keys[name])
                self.assertEqual(pin_floor.main([
                    "respond", str(self.paths[0]), *pins, "--state", str(state), "--challenge", str(challenge_path),
                    "--authority", name, "--wallet", str(secret), "--output", str(response),
                ]), 0)
                bundle.extend(["--response", str(response)])
            pin_receipt = self.root / "pin-receipt.json"
            self.assertEqual(pin_floor.main([
                "verify", str(self.paths[0]), *pins, "--state", str(self.client), "--challenge", str(challenge_path),
                *bundle, "--output", str(pin_receipt),
            ]), 0)
            self.assertEqual(json.loads(stdout.getvalue()), wallet.read_json(pin_receipt))
            self.assertEqual(wallet.read_json(pin_receipt)["checkpoint"]["block_id"], self.tips[0])


if __name__ == "__main__":
    unittest.main()
