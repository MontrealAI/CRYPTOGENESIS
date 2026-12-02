from argparse import ArgumentTypeError
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha384, sha3_384
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import ledger, wallet, wallet_sdk
from cryptogenesis.codec import digest, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification.omega_commerce_gate import committee
from sovereign_compute import collection_cli, open_collections
from sovereign_compute.handoff import Inbox
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class CollectionCliTests(unittest.TestCase):
    def test_archived_head_to_wallet_and_named_balance(self):
        fixture = test_native_compute.NativeComputeTests
        fixture.setUpClass()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "seals").mkdir()
            catalogue = {"schema": open_collections.SCHEMA, "collection": "test", "items": {
                "1": {"rights": digest("rights", "test"), "metadata": digest("metadata", "test")}}}
            wallet.write_json(root / "genesis.json", fixture.genesis)
            wallet.write_json(root / "catalogue.json", catalogue)
            options = ["--history", str(root), "--pins", str(root / "pins.json"),
                       "--catalogue", str(root / "catalogue.json"), "--contract", "1"]

            def invoke(action, *extra):
                output = StringIO()
                with redirect_stdout(output):
                    collection_cli.main([action, *options, *extra])
                return loads(output.getvalue())

            with committee(fixture.crypto, fixture.validators, fixture.keys, fixture.genesis, False) as (current, include):
                def pin_head():
                    chain = current()
                    wallet.write_json(root / "pins.json", {"chain_id": chain.chain_id, "height": chain.height,
                        "tip": chain.tip, "root": chain.state_commitment()}, replace=True)

                def certify(proposal):
                    chain = current()
                    body = chain.transaction("compute", "member", proposal["payload"], valid_for=1)
                    signatures = wallet.sign_message(fixture.crypto, fixture.keys["member"], ledger.tx_message(body))
                    seal = include(ledger.envelope(body, signatures))
                    wallet.write_json(root / "seals" / f"{current().height:08d}.json", seal)
                    pin_head()

                pin_head()
                receipt = invoke("deploy", "--actor", "member", "--inbox", str(root / "inbox"))
                self.assertEqual(receipt["authority"], "unsigned-only")
                app = WalletApplication(SimpleNamespace(ledger=current), wallet_sdk.Vault(root / "vault"),
                                        proposal_inbox=root / "inbox")
                identity = receipt["inbox_receipt"]
                self.assertEqual(app.list_handoffs({"account": "member"})["proposals"], [{"id": identity, "action": "deploy"}])
                preview = app.review_handoff({"account": "member", "id": identity})
                self.assertIn("request", preview)
                with Inbox(root / "inbox") as inbox:
                    certify(inbox.proposal(current(), "member", identity))
                self.assertEqual(app.list_handoffs({"account": "member"})["proposals"], [])
                certify(invoke("define", "--actor", "member", "--asset", "1", "--kind", "lot", "--amount", "9")["proposal"])
                certify(invoke("mint", "--actor", "member", "--asset", "1", "--to", "worker", "--amount", "9")["proposal"])
                view = invoke("inspect", "--asset", "1", "--holder", "worker", "--delegate", "member")
                self.assertEqual((view["kind"], view["balance"], view["allowance"]), ("lot", "9", "0"))
                self.assertEqual(view["documents"], catalogue["items"]["1"])
                view["balance"] = "199"  # Imported display fields must be independently reconstructed.
                wallet.write_json(root / "position.json", view)
                verification = ["verify", "--proof", str(root / "position.json"), "--pins", str(root / "pins.json"),
                                "--catalogue", str(root / "catalogue.json"), "--contract", "1", "--asset", "1",
                                "--holder", "worker", "--delegate", "member"]
                result = StringIO()
                with redirect_stdout(result):
                    collection_cli.main(verification)
                self.assertEqual(loads(result.getvalue())["balance"], "9")
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    invoke("define", "--actor", "member", "--asset", "2", "--kind", "unique", "--amount", "1")
                catalogue["items"]["1"]["rights"] = digest("rights", "changed")
                wallet.write_json(root / "catalogue.json", catalogue, replace=True)
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    invoke("inspect", "--asset", "1", "--holder", "worker")

    def test_document_bytes_and_exact_cli_amount(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "licence.txt"
            content = "Droits certifiés.\n".encode()
            path.write_bytes(content)
            output = StringIO()
            with redirect_stdout(output):
                collection_cli.main(["pin-document", str(path)])
            self.assertEqual(output.getvalue().strip(), sha384(content).hexdigest() + ":" + sha3_384(content).hexdigest())
        self.assertEqual(collection_cli.base_units("9007199254740993"), 2**53 + 1)
        for value in ("1.5", "1e4", "01", str(2**63)):
            with self.subTest(value=value), self.assertRaises(ArgumentTypeError):
                collection_cli.base_units(value)
