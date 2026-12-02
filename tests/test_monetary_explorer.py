from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from time import time

from cryptogenesis import archive, history, history_renewal, ledger, public_explorer, sdk, wallet
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native_sdk, assets, open_collections
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "requires the qualified Compute runtime")
class WitnessedMonetaryExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = test_native_compute.NativeComputeTests()
        cls.fixture.setUpClass()

    def test_sealed_native_contract_holdings_and_escrow_reconcile_with_fees_and_token_supply(self):
        f = self.fixture
        f.setUp()
        base = f.chain.genesis
        base["accounts"]["member"]["balance"] = 2**53 + 10000
        f.chain = type(f.chain)(base, f.crypto)
        fixture = SealingFixture(f.chain, f.validators, f.keys)
        def commit(proposal):
            body = f.chain.transaction("compute", proposal["actor"], proposal["payload"])
            fixture.include(f.sign(body))
            f.chain = fixture.ledger
        commit(assets.prepare(f.chain, "member", "deploy", 1))
        commit(assets.prepare(f.chain, "member", "define", 1, asset=1, other=2, amount=1))
        commit(assets.prepare(f.chain, "member", "mint", 1, asset=1, other="worker", amount=1))
        commit(native_sdk.proposal(f.chain, "member", "job_commission", f.commission))
        # Attach native value to an ordinary, authorized collection transfer.
        transfer = assets.prepare(f.chain, "worker", "transfer", 1, asset=1, other="member", amount=1)
        transfer["payload"]["input"]["value"] = 9
        commit(transfer)
        catalogue = {"schema": open_collections.SCHEMA, "collection": "verified", "items": {
            "3": {"metadata": f.spec, "rights": f.spec}}}
        commit(open_collections.deploy(f.chain, "member", 2, catalogue))
        commit(open_collections.prepare(f.chain, "member", 2, 3, "define", 1, 100))
        commit(open_collections.prepare(f.chain, "member", 2, 3, "mint", "worker", 7))
        pin = {"schema": 1, "chain_id": f.chain.chain_id, "height": f.chain.height, "block_id": f.chain.tip}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            wallet.write_json(root / "genesis.json", base)
            for i, seal in enumerate(fixture.seals, 1):
                wallet.write_json(root / f"{i:08d}.json", seal)
            now = int(time())
            policy, keys = history_renewal._fixture_policy(pin["chain_id"], 1, ledger.PQ_ONLY_ALGORITHMS, f.crypto)
            anchor = history.policy_digest(policy)
            archive.write_archive(root / "archive.jsonl", base, [seal["native_block"] for seal in fixture.seals])
            statement = history.create_statement(root / "archive.jsonl", policy, anchor, expected_tip=pin["block_id"],
                                                 issued_at=now, valid_until=now + 900, backend=f.crypto)
            checkpoint = history.assemble([history._sign(name, secret, statement, policy, f.crypto)
                                           for name, secret in list(keys.items())[:policy["witness_threshold"]]])
            history_renewal.bootstrap(root / "trust", root / "archive.jsonl", policy, anchor, checkpoint, at_unix=now)
            result = public_explorer.publish(root / "genesis.json", root / "trust", root / "export", now=now, seals=root)
            total = sum(owner["balance"] for owner in base["accounts"].values())
            self.assertEqual(result["supply_buckets_base_units"],
                             {"accounts": str(total - 29), "contracts": "9", "job_escrow": "20", "total": str(total)})
            self.assertEqual(result["verification"], "witnessed-native-round-seals")
            self.assertEqual(result["application"]["contracts"][0]["items"], [
                {"id": "1", "kind": "unique", "cap": "1", "issued": "1", "outstanding": "1", "holders": {"member": "1"}}])
            second = result["application"]["contracts"][1]
            self.assertEqual(second["catalogue"], open_collections.catalogue_commitment(catalogue))
            self.assertEqual(second["items"][0]["holders"], {"worker": "7"})
            self.assertEqual(result["application"]["jobs"][0]["escrow"], "20")
            self.assertEqual(result["state_root"], f.chain.state_commitment())
            self.assertEqual(len(result["events"]), 8)
            self.assertEqual(int(result["fees_paid_base_units"]), sum(int(row["fee"]) for row in result["events"]))
            proof = sdk.balance_proof(f.chain, "member")
            trusted = {"account": "member", "chain_id": pin["chain_id"], "height": pin["height"],
                       "tip": pin["block_id"], "state_root": f.chain.state_commitment()}
            self.assertEqual(sdk.verify_balance_proof(proof, **trusted), str(f.chain.state["accounts"]["member"]["balance"]))
            altered = deepcopy(proof)
            next(entry for entry in altered["record"]["page"] if entry[0] == "member")[1]["balance"] += 1
            for invalid, expected in ((altered, trusted), (proof, {**trusted, "account": "worker"}),
                                      (proof, {**trusted, "height": 1}), (proof, {**trusted, "state_root": f.chain.chain_id})):
                with self.assertRaises(ValueError):
                    sdk.verify_balance_proof(invalid, **expected)
            for filename in ("index.html", "fr.html"):
                html = (root / "export" / filename).read_text()
                self.assertIn(str(total), html)
                self.assertIn("worker (7)", html)
            broken = deepcopy(fixture.seals[-1])
            broken["native_block"]["certificate"] = {}
            wallet.write_json(root / f'{pin["height"]:08d}.json', broken, replace=True)
            with self.assertRaises(ValueError):
                public_explorer.publish(root / "genesis.json", root / "trust", root / "wrong", now=now, seals=root)
            self.assertFalse((root / "wrong").exists())
