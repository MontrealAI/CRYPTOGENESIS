"""Returning-wallet checks on a public native TEST archive with disposable local witnesses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import archive, codec, crypto, history, ledger, wallet_sdk
from cryptogenesis.submission import transaction_id
from tests import test_chartered_test as charter, test_sovereign_completion as completion


class ReturningWallet:
    """Pin an early authenticated checkpoint before the wallet goes offline."""

    def __init__(self, chain, now):
        self.witness = completion.CompletionTests()
        self.witness.backend = chain.crypto
        self.policy, self.keys = self.witness.witnesses(chain)
        self.pin = history.policy_digest(self.policy)
        early = self.witness.witness_bundle(chain, self.policy, self.keys, now)
        self.anchor, _ = history.authenticate(self.policy, self.pin, early, at_unix=now)

    def verify(self, test, f, now):
        test.assertLess(self.anchor["height"], f.chain.height)
        terminal = self.witness.witness_bundle(f.chain, self.policy, self.keys, now)
        with TemporaryDirectory() as folder, patch.object(
                crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("signing during wallet return")):
            path = Path(folder) / "history.jsonl"
            archive.write_archive(path, f.genesis, f.blocks)
            wrong = dict(self.anchor, state_root=codec.digest("wrong-old-root", self.anchor))
            with test.assertRaisesRegex(history.HistoryError, "independently witnessed commitment"):
                history.verify_history(path, self.policy, self.pin, terminal, at_unix=now, previous=wrong)
            returned, head = history.verify_history(path, self.policy, self.pin, terminal,
                                                    at_unix=now, previous=self.anchor)
            test.assertEqual((head["height"], head["block_id"], head["state_root"]),
                             (f.chain.height, f.chain.tip, f.chain.state_commitment()))
            test.assertEqual(returned.state, f.chain.state)
            state = returned.state
            total = sum(a["balance"] for a in state["accounts"].values())
            if "compute" in state:
                from sovereign_compute import native
                total += native.locked_supply(state)
            test.assertEqual(total, 10**18)
            blocks = [codec.loads(line) for line in path.read_bytes().splitlines()[1:-1]]
            expected = {}
            for block in f.blocks:
                body = block["body"]
                for item in body["transactions"]:
                    txid = transaction_id(item)
                    test.assertNotIn(txid, expected)
                    expected[txid] = dict(id=txid, height=body["height"], block_id=ledger.block_id(body),
                                          chain_id=self.anchor["chain_id"], state="verified")
            test.assertCountEqual(expected, [transaction_id(item) for block in blocks
                                             for item in block["body"]["transactions"]])
            for txid, receipt in expected.items():
                test.assertEqual(wallet_sdk.certify(blocks, txid), receipt)
            return blocks


class CharterWalletReturn(TestCase):
    def test_early_checkpoint_survives_both_procedures_and_third_proposal(self):
        class Trial(charter.CharterTrial):
            def seal(self, intent, *, commit=True):
                block = super().seal(intent, commit=commit)
                if commit and self.f.chain.height == 2:
                    self.returning = ReturningWallet(self.f.chain, self.now)
                return block

        Trial.setUpClass()
        trial = Trial()
        trial.setUp()
        trial.test_two_rules_then_discriminating_third_and_cold_replay()
        self.assertEqual(trial.returning.anchor["height"], 2)
        blocks = trial.returning.verify(self, trial.f, trial.now)
        entries = wallet_sdk.activity(reversed(blocks), "founder")["entries"]
        self.assertEqual([(e["height"], e["amount"], e["fee"]) for e in entries],
                         [(10, "1", "9"), (6, "1", "9"), (2, "1", "9")])
