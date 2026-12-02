"""Defensive qualification of independently witnessed checkpoints."""

from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from cryptogenesis import archive, codec, crypto, history, ledger, wallet


class HistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = crypto.OpenSSLCrypto()
        cls.algorithms = crypto.DEFAULT_ALGORITHMS[:2]
        cls.validators = ("v1", "v2", "v3", "v4")
        cls.chain_keys = {name: wallet.new_keys(cls.backend, cls.algorithms)
                          for name in ("alice", "bob", *cls.validators)}
        cls.witnesses = {name: wallet.new_keys(cls.backend, cls.algorithms)
                         for name in ("independent-1", "independent-2", "independent-3")}
        cls.genesis = ledger.make_genesis(
            {name: {"balance": 10, "policy": ledger.make_policy(cls.chain_keys[name].values())}
             for name in ("alice", "bob")},
            {name: ledger.make_policy(cls.chain_keys[name].values()) for name in cls.validators},
        )
        chain = ledger.Ledger(cls.genesis, crypto=cls.backend)
        cls.blocks = []
        for amount in (1, 2):
            transaction = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
            tx = ledger.envelope(transaction, wallet.sign_message(
                cls.backend, cls.chain_keys["alice"], ledger.tx_message(transaction)
            ))
            body = chain.prepare_block([tx])
            block = {"body": body, "certificate": {
                name: wallet.sign_message(cls.backend, cls.chain_keys[name], ledger.block_message(body))
                for name in cls.validators[:3]
            }}
            chain.commit(block)
            cls.blocks.append(block)
        cls.chain = chain
        cls.policy = {"schema": history.POLICY, "chain_id": chain.chain_id, "version": 1,
                      "witness_threshold": 2, "minimum_height": 1, "maximum_age_seconds": 100,
                      "witnesses": {
                          name: {"threshold": 2, "keys": {
                              algorithm: key.public_key for algorithm, key in keys.items()
                          }} for name, keys in cls.witnesses.items()
                      }}
        cls.pin = history.policy_digest(cls.policy)
        cls.temp = TemporaryDirectory(prefix="cryptogenesis-test-history-")
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        cls.short_archive = directory / "short.jsonl"
        cls.full_archive = directory / "full.jsonl"
        archive.write_archive(cls.short_archive, cls.genesis, cls.blocks[:1])
        archive.write_archive(cls.full_archive, cls.genesis, cls.blocks)
        cls.short_tip = ledger.block_id(cls.blocks[0]["body"])
        cls.short_statement = history.create_statement(
            cls.short_archive, cls.policy, cls.pin, expected_tip=cls.short_tip,
            issued_at=100, valid_until=180, backend=cls.backend
        )
        cls.full_statement = history.create_statement(
            cls.full_archive, cls.policy, cls.pin, expected_tip=chain.tip,
            issued_at=110, valid_until=180, backend=cls.backend
        )

    def _bundle(self, statement, policy=None, witness_count=2):
        active_policy = self.policy if policy is None else policy
        return history.assemble([
            history._sign(name, keys, statement, active_policy, self.backend)
            for name, keys in list(self.witnesses.items())[:witness_count]
        ])

    def test_full_replay_and_external_snapshot(self):
        earlier = history.retained_anchor(self.short_statement)
        signed = self._bundle(self.full_statement)
        chain, anchor = history.verify_history(
            self.full_archive, self.policy, self.pin, signed, at_unix=115, previous=earlier,
            minimum_height=2, backend=self.backend
        )
        self.assertEqual(chain.state["accounts"]["alice"]["balance"], 7)
        self.assertEqual(chain.state["accounts"]["bob"]["balance"], 13)
        self.assertEqual(chain.tip, anchor["block_id"])
        snapshot = history.custody_snapshot(chain, anchor)
        self.assertTrue(history.verify_snapshot(snapshot, self.policy, self.pin, signed,
                                                at_unix=115, backend=self.backend)["verified"])
        with self.assertRaisesRegex(history.HistoryError, "replay the archive"):
            history.verify_snapshot(snapshot, self.policy, self.pin, signed,
                                    at_unix=115, previous=earlier, backend=self.backend)
        snapshot["state"]["accounts"]["alice"]["balance"] += 1
        with self.assertRaisesRegex(history.HistoryError, "does not match"):
            history.verify_snapshot(snapshot, self.policy, self.pin, signed,
                                    at_unix=115, backend=self.backend)

    def test_rejects_unpinned_policy_and_both_threshold_failures(self):
        signed = self._bundle(self.full_statement)
        with self.assertRaisesRegex(history.HistoryError, "independently trusted digest"):
            history.authenticate(self.policy, codec.digest("wrong-policy", self.policy), signed,
                                 at_unix=115, backend=self.backend)
        with self.assertRaisesRegex(history.HistoryError, "witness quorum"):
            history.authenticate(self.policy, self.pin, self._bundle(self.full_statement, witness_count=1),
                                 at_unix=115, backend=self.backend)
        del signed["approvals"]["independent-1"][self.algorithms[0]]
        with self.assertRaisesRegex(history.HistoryError, "family threshold"):
            history.authenticate(self.policy, self.pin, signed, at_unix=115, backend=self.backend)

    def test_rejects_stale_future_and_rollback(self):
        signed = self._bundle(self.full_statement)
        for at in (109, 180):
            with self.subTest(at=at), self.assertRaisesRegex(history.HistoryError, "expired or issued"):
                history.authenticate(self.policy, self.pin, signed, at_unix=at, backend=self.backend)
        with self.assertRaisesRegex(history.HistoryError, "invalid checkpoint height"):
            history.authenticate(self.policy, self.pin, signed, at_unix=115,
                                 minimum_height=3, backend=self.backend)
        earlier = self._bundle(self.short_statement)
        with self.assertRaisesRegex(history.HistoryError, "rolls back"):
            history.authenticate(self.policy, self.pin, earlier, at_unix=115,
                                 previous=history.retained_anchor(self.full_statement), backend=self.backend)

    def test_requires_exact_terminal_and_retained_ancestry(self):
        signed = self._bundle(self.full_statement)
        with self.assertRaisesRegex(ValueError, "trusted final checkpoint"):
            history.verify_history(self.short_archive, self.policy, self.pin, signed,
                                   at_unix=115, backend=self.backend)
        previous = history.retained_anchor(self.short_statement)
        previous["state_root"] = codec.digest("state", {"invalid": True})
        with self.assertRaisesRegex(history.HistoryError, "does not match"):
            history.verify_history(self.full_archive, self.policy, self.pin, signed,
                                   at_unix=115, previous=previous, backend=self.backend)
        pending = self._bundle(self.short_statement)
        with self.assertRaisesRegex(ValueError, "trusted final checkpoint"):
            history.verify_history(self.full_archive, self.policy, self.pin, pending,
                                   at_unix=115, backend=self.backend)

    def test_rejects_reused_witness_key_and_same_version_substitution(self):
        overlapping = deepcopy(self.policy)
        overlapping["witnesses"]["independent-3"]["keys"][self.algorithms[0]] = (
            self.chain_keys["alice"][self.algorithms[0]].public_key
        )
        pin = history.policy_digest(overlapping)
        compromised_separation = self.full_statement | {"policy_digest": pin}
        with self.assertRaisesRegex(history.HistoryError, "reused by a ledger role"):
            history.verify_history(self.full_archive, overlapping, pin,
                                   self._bundle(compromised_separation, overlapping),
                                   at_unix=115, backend=self.backend)
        previous = history.retained_anchor(self.short_statement)
        changed = deepcopy(self.policy)
        changed["maximum_age_seconds"] = 110
        changed_pin = history.policy_digest(changed)
        next_statement = self.full_statement | {"policy_digest": changed_pin}
        with self.assertRaisesRegex(history.HistoryError, "same-version substitution"):
            history.authenticate(changed, changed_pin, self._bundle(next_statement, changed),
                                 at_unix=115, previous=previous, backend=self.backend)
        changed["version"] = 2
        changed["witnesses"].pop("independent-1")
        reserve_witness = wallet.new_keys(self.backend, crypto.DEFAULT_ALGORITHMS[1:])
        changed["witnesses"]["independent-4"] = {"threshold": 2, "keys": {
            algorithm: key.public_key for algorithm, key in reserve_witness.items()
        }}
        changed_pin = history.policy_digest(changed)
        next_statement |= {"policy_digest": changed_pin, "policy_version": 2}
        rotated = history.assemble([
            history._sign("independent-2", self.witnesses["independent-2"], next_statement, changed, self.backend),
            history._sign("independent-4", reserve_witness, next_statement, changed, self.backend),
        ])
        _, anchor = history.verify_history(
            self.full_archive, changed, changed_pin, rotated,
            at_unix=115, previous=previous, backend=self.backend
        )
        self.assertEqual(anchor["policy_version"], 2)

    def test_offline_witness_ceremony_and_verification_cli(self):
        with TemporaryDirectory(prefix="cryptogenesis-witness-ceremony-") as directory, redirect_stdout(StringIO()):
            root = Path(directory)
            witnesses = ("host-a", "host-b")
            for name in witnesses:
                self.assertEqual(history.main([
                    "witness-init", "--witness", name, "--wallet", str(root / f"{name}.wallet.json"),
                    "--public-output", str(root / f"{name}.public.json"),
                ]), 0)
            policy_path = root / "policy.json"
            self.assertEqual(history.main([
                "policy-create", "--chain-id", self.chain.chain_id, "--version", "1", "--quorum", "2",
                "--minimum-height", "2", "--maximum-age-seconds", "300", "--output", str(policy_path),
                "--public-witness", str(root / "host-a.public.json"),
                "--public-witness", str(root / "host-b.public.json"),
            ]), 0)
            policy = wallet.read_json(policy_path)
            pin = history.policy_digest(policy)
            now = int(time.time())
            for name in witnesses:
                self.assertEqual(history.main([
                    "sign", str(self.full_archive), "--expected-tip", self.chain.tip,
                    "--policy", str(policy_path), "--policy-digest", pin, "--witness", name,
                    "--wallet", str(root / f"{name}.wallet.json"), "--issued-at", str(now),
                    "--valid-until", str(now + 300), "--output", str(root / f"{name}.approval.json"),
                ]), 0)
            bundle = root / "checkpoint.json"
            self.assertEqual(history.main([
                "assemble", *(str(root / f"{name}.approval.json") for name in witnesses),
                "--output", str(bundle),
            ]), 0)
            snapshot = root / "snapshot.json"
            trust = ["--policy", str(policy_path), "--policy-digest", pin, "--checkpoint", str(bundle)]
            self.assertEqual(history.main(["verify", str(self.full_archive), *trust,
                                           "--snapshot-out", str(snapshot)]), 0)
            self.assertEqual(history.main(["verify-snapshot", str(snapshot), *trust]), 0)


if __name__ == "__main__":
    unittest.main()
