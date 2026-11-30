"""Qualification of protected bootstrap history and a joint witness handover."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import archive, codec, crypto, history, history_renewal as renewal, ledger, wallet


class WitnessRenewalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = crypto.OpenSSLCrypto()
        validators = ("v1", "v2", "v3", "v4")
        keys = {name: wallet.new_keys(cls.crypto, crypto.DEFAULT_ALGORITHMS[:2])
                for name in ("alice", "bob", *validators)}
        genesis = ledger.make_genesis(
            {name: {"balance": 50, "policy": ledger.make_policy(keys[name].values())}
             for name in ("alice", "bob")},
            {name: ledger.make_policy(keys[name].values()) for name in validators},
        )
        chain = ledger.Ledger(genesis, crypto=cls.crypto)
        blocks = []
        cls.tips = []
        for amount in (1, 2):
            intent = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
            signature = wallet.sign_message(cls.crypto, keys["alice"], ledger.tx_message(intent))
            body = chain.prepare_block([ledger.envelope(intent, signature)])
            block = {"body": body, "certificate": {
                name: wallet.sign_message(cls.crypto, keys[name], ledger.block_message(body))
                for name in validators[:3]
            }}
            chain.commit(block)
            cls.tips.append(chain.tip)
            blocks.append(block)
        root = TemporaryDirectory(prefix="cryptogenesis-witness-renewal-archives-")
        cls.addClassCleanup(root.cleanup)
        cls.paths = [Path(root.name) / "checkpoint-1.jsonl", Path(root.name) / "checkpoint-2.jsonl"]
        for index, path in enumerate(cls.paths):
            archive.write_archive(path, genesis, blocks[:index + 1])
        cls.policies = [renewal._fixture_policy(chain.chain_id, index + 1, suite, cls.crypto)
                       for index, suite in enumerate((crypto.DEFAULT_ALGORITHMS[:2],
                                                      crypto.DEFAULT_ALGORITHMS[1:]))]
        cls.old_policy, cls.old_keys = cls.policies[0]
        cls.new_policy, cls.new_keys = cls.policies[1]
        cls.old_pin = history.policy_digest(cls.old_policy)
        cls.old_bundle = cls._bundle(0, 0, 100)
        cls.new_bundle = cls._bundle(1, 1, 120)

    @classmethod
    def _bundle(cls, profile, height, issued):
        policy, keysets = cls.policies[profile]
        statement = history.create_statement(
            cls.paths[height], policy, history.policy_digest(policy),
            expected_tip=cls.tips[height], issued_at=issued, valid_until=issued + 100, backend=cls.crypto,
        )
        return history.assemble([history._sign(name, keys, statement, policy, cls.crypto)
                                 for name, keys in tuple(keysets.items())[:2]])

    def setUp(self):
        temporary = TemporaryDirectory(prefix="cryptogenesis-witness-renewal-state-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = self.root / "protected"

    def _bootstrap(self):
        return renewal.bootstrap(self.state, self.paths[0], self.old_policy, self.old_pin,
                                 self.old_bundle, at_unix=105)

    def _joint(self, previous):
        notice = renewal.renewal_statement(previous, self.new_bundle["statement"])
        return renewal.assemble([
            renewal._make_approval(notice, side, name, keys, policy, self.crypto)
            for side, (policy, keysets) in zip(renewal.SIDES, self.policies)
            for name, keys in tuple(keysets.items())[:2]
        ])

    def test_bootstrap_advance_and_persistent_operator_floor(self):
        with self.assertRaisesRegex(history.HistoryError, "no protected history bootstrap"):
            renewal.retained_checkpoint(self.state, at_unix=105)
        initial = self._bootstrap()
        self.assertEqual(initial["anchor"]["height"], 1)
        with self.assertRaisesRegex(history.HistoryError, "already exists"):
            self._bootstrap()
        with self.assertRaisesRegex(history.HistoryError, "clock"):
            renewal.retained_checkpoint(self.state, at_unix=104)
        with self.assertRaisesRegex(history.HistoryError, "expired"):
            renewal.retained_checkpoint(self.state, at_unix=200)
        advanced = renewal.advance(self.state, self.paths[1], self._bundle(0, 1, 200),
                                   at_unix=201, minimum_height=2)
        self.assertEqual(advanced["mode"], "same-policy")
        self.assertEqual(renewal.retained_checkpoint(self.state, at_unix=202)["height"], 2)
        with self.assertRaisesRegex(history.HistoryError, "below retained floor"):
            renewal.advance(self.state, self.paths[1], self._bundle(0, 1, 200),
                            at_unix=203, minimum_height=1)
        with self.assertRaisesRegex(history.HistoryError, "checkpoint height"):
            renewal.advance(self.state, self.paths[0], self._bundle(0, 0, 202), at_unix=203)

    def test_actual_distinct_quorums_and_atomic_pin_rotation(self):
        previous = self._bootstrap()["anchor"]
        initial = (self.state / renewal.STATE_NAME).read_bytes()
        joint = self._joint(previous)
        with self.assertRaisesRegex(history.HistoryError, "both required"):
            renewal.advance(self.state, self.paths[1], self.new_bundle,
                            at_unix=130, new_policy=self.new_policy)
        missing = deepcopy(joint)
        missing["outgoing"].pop(next(iter(missing["outgoing"])))
        with self.assertRaisesRegex(history.HistoryError, "witness quorum"):
            renewal.advance(self.state, self.paths[1], self.new_bundle,
                            at_unix=130, new_policy=self.new_policy, renewal=missing)
        missing = deepcopy(joint)
        name = next(iter(missing["incoming"]))
        missing["incoming"][name].pop(next(iter(missing["incoming"][name])))
        with self.assertRaisesRegex(history.HistoryError, "family threshold"):
            renewal.advance(self.state, self.paths[1], self.new_bundle,
                            at_unix=130, new_policy=self.new_policy, renewal=missing)
        self.assertEqual((self.state / renewal.STATE_NAME).read_bytes(), initial)
        result = renewal.advance(self.state, self.paths[1], self.new_bundle,
                                 at_unix=130, new_policy=self.new_policy, renewal=joint)
        self.assertEqual(result["mode"], "renewed-policy")
        self.assertEqual(result["anchor"]["policy_digest"], history.policy_digest(self.new_policy))
        self.assertEqual(renewal.retained_checkpoint(self.state, at_unix=130)["block_id"], self.tips[1])
        audited = renewal.audit(self.state, self.paths[1], self.old_pin)
        self.assertEqual(audited["retained_records"], 2)
        self.assertEqual(audited["anchor"], result["anchor"])
        with self.assertRaisesRegex(history.HistoryError, "independently trusted digest"):
            renewal.audit(self.state, self.paths[1], history.policy_digest(self.new_policy))
        with self.assertRaisesRegex(history.HistoryError, "version or commitment"):
            renewal.advance(self.state, self.paths[1], self._bundle(0, 1, 131), at_unix=132)

    def test_consumer_checks_retained_evidence(self):
        record = self._bootstrap()
        name = record["evidence_digest"].replace(":", "-") + ".json"
        evidence = self.state / "evidence" / name
        evidence.unlink()
        with self.assertRaisesRegex(history.HistoryError, "evidence is missing"):
            renewal.retained_checkpoint(self.state, at_unix=106)

    def test_witness_retains_exact_successor_and_can_reissue_after_expiry(self):
        previous = self._bootstrap()["anchor"]
        notice = renewal.renewal_statement(previous, self.new_bundle["statement"])
        name, keys = next(iter(self.old_keys.items()))
        signing_state = self.root / "private-witness"

        def sign(candidate, now):
            return renewal.approve(signing_state, self.paths[1], candidate, self.old_policy,
                                   self.old_pin, self.new_policy, side="outgoing", witness=name,
                                   keyset=keys, at_unix=now, backend=self.crypto)

        first = sign(notice, 130)
        self.assertEqual(first, sign(notice, 130))
        changed = deepcopy(notice)
        changed["checkpoint"]["state_root"] = codec.digest("state", {"different": True})
        with self.assertRaisesRegex(history.HistoryError, "different policy successor"):
            sign(changed, 131)
        fresh = renewal.renewal_statement(previous, self._bundle(1, 1, 221)["statement"])
        result = sign(fresh, 222)
        self.assertEqual(result["transition"], fresh)
        self.assertEqual(result, sign(fresh, 223))
        self.assertNotEqual(first["signatures"], result["signatures"])

    def test_transition_requires_current_predecessor_ancestry_and_exact_latest_head(self):
        old = self._bootstrap()["anchor"]
        wrong = old | {"state_root": codec.digest("state", {"different": True})}
        forged_predecessor = self._joint(wrong)
        with self.assertRaisesRegex(history.HistoryError, "retained predecessor"):
            renewal.advance(self.state, self.paths[1], self.new_bundle, at_unix=130,
                            new_policy=self.new_policy, renewal=forged_predecessor)
        valid = self._joint(old)
        with self.assertRaisesRegex(ValueError, "trusted final checkpoint"):
            renewal.advance(self.state, self.paths[0], self.new_bundle, at_unix=130,
                            new_policy=self.new_policy, renewal=valid)


if __name__ == "__main__":
    unittest.main()
