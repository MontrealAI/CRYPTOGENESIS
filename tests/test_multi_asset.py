from importlib.util import find_spec
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import ledger, wallet, wallet_sdk
from cryptogenesis.wallet_app import WalletApplication
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import assets
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class MultiAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_compute.NativeComputeTests.setUpClass()
        fixture = test_native_compute.NativeComputeTests
        cls.crypto, cls.keys, cls.validators, cls.genesis = fixture.crypto, fixture.keys, fixture.validators, fixture.genesis

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.commit(assets.prepare(self.chain, "member", "deploy", 1))

    def commit(self, proposal):
        body = self.chain.transaction("compute", proposal["actor"], proposal["payload"])
        signed = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[body["actor"]], ledger.tx_message(body)))
        block = self.chain.prepare_block([signed])
        votes = {actor: wallet.sign_message(self.crypto, self.keys[actor], ledger.block_message(block))
                 for actor in self.validators[:3]}
        self.chain.commit({"body": block, "certificate": votes})

    def act(self, actor, action, identity, other, amount):
        self.commit(assets.prepare(self.chain, actor, action, 1, asset=identity, other=other, amount=amount))

    def test_distinct_lots_and_unique_asset_conserve_supply(self):
        self.act("member", "define", 1, 1, 9)
        self.act("member", "define", 2, 1, 30)
        self.act("member", "define", 3, 2, 1)
        self.act("member", "mint", 1, "member", 9)
        self.act("member", "mint", 3, "member", 1)
        self.act("member", "transfer", 1, "worker", 4)
        self.act("member", "transfer", 3, "worker", 1)
        observed = assets.inspect(self.chain, 1, 1, "worker")
        self.assertEqual((observed["cap"], observed["live"], observed["balance"]), ("9", "9", "4"))
        self.assertEqual(assets.inspect(self.chain, 1, 2, "worker")["balance"], "0")
        self.assertEqual(assets.inspect(self.chain, 1, 3, "worker")["kind"], "unique")
        with self.assertRaisesRegex(ValueError, "declined"):
            self.act("member", "mint", 1, "worker", 1)
        self.assertEqual(sum(account["balance"] for account in self.chain.state["accounts"].values()), 50_000)

    def test_credential_refuses_transfer_and_reissuance_after_revocation(self):
        self.act("member", "define", 5, 3, 1)
        self.act("member", "mint", 5, "worker", 1)
        with self.assertRaises(ValueError):
            self.act("worker", "transfer", 5, "reviewer", 1)
        with self.assertRaises(ValueError):
            self.act("worker", "revoke", 5, "worker", 1)
        self.act("member", "revoke", 5, "worker", 1)
        observed = assets.inspect(self.chain, 1, 5, "worker")
        self.assertEqual((observed["issued"], observed["live"], observed["balance"]), ("1", "0", "0"))
        with self.assertRaises(ValueError):
            self.act("member", "mint", 5, "reviewer", 1)

    def test_wallet_review_binds_exact_asset_numbers_and_recipient(self):
        self.act("member", "define", 17, 1, 9_007_199_254_740_993)
        with TemporaryDirectory() as temp:
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain),
                                    wallet_sdk.Vault(Path(temp) / "vault"))
            destination = wallet_sdk.address(self.chain.chain_id, "worker")
            fields = {"account": "member", "action": "mint", "contract": "1", "asset": "17",
                      "other": destination, "amount": "9007199254740993"}
            result = app.prepare_asset(fields)
            self.assertEqual(result["review"]["asset_quantity"], fields["amount"])
            self.assertEqual(result["review"]["asset_recipient"], "worker")
            self.assertEqual(result["review"]["asset_identity"], "17")
            foreign_chain = ("0" if self.chain.chain_id[0] != "0" else "1") + self.chain.chain_id[1:]
            with self.assertRaisesRegex(ValueError, "different network"):
                app.prepare_asset({**fields, "other": wallet_sdk.address(foreign_chain, "worker")})
            observed = app.inspect_asset({"account": "member", "contract": "1", "asset": "17"})
            self.assertEqual((observed["balance"], observed["cap"]), ("0", "9007199254740993"))
