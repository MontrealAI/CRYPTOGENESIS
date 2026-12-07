"""Network-bound EVM presentation: no alias-only native authorization."""
from copy import deepcopy
from importlib.util import find_spec
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import ledger, wallet, wallet_evm_address as compat, wallet_sdk
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.wallet_app import WalletApplication
from sovereign_compute import evm, native

VECTORS = (
    "0x52908400098527886E0F7030069857D2E4169EE7",
    "0x8617E340B3D01FA5F11F306F4090FD50E238070D",
    "0xde709f2102306220921060314715629080e2fb77",
    "0x27b1fdb04752bbc536007a920d24acb045561c26",
    "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed",
    "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359",
    "0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB",
    "0xD1220A0cf47c7B9Be7A2E6BA89F429762e7b9aDb",
)


class ChecksumTests(unittest.TestCase):
    def test_published_erc55_vectors(self):
        backends = [OpenSSLCrypto()]
        if library := os.environ.get("SOV_ADDRESS_LIBCRYPTO"):
            backends.append(OpenSSLCrypto(memory_library=library))
        for backend in backends:
            for expected in VECTORS:
                self.assertEqual(compat.checksum_address(expected[2:].lower(), backend), expected)
            for bad in (None, "a" * 39, "A" * 40, "z" * 40, "0x" + "a" * 40):
                with self.assertRaises(ValueError):
                    compat.checksum_address(bad, backend)

    def test_bare_hex_refusal_preserves_legacy_full_address(self):
        chain = "0" * 96 + ":" + "1" * 96
        for address in VECTORS + (VECTORS[0].upper(),):
            with self.assertRaises(ValueError):
                wallet_sdk.recipient(address, chain)
        # A pre-existing account whose native name happens to look like hex
        # remains reachable using the unambiguous legacy chain-bound address.
        self.assertEqual(wallet_sdk.recipient(wallet_sdk.address(chain, VECTORS[0]), chain), VECTORS[0])
        self.assertEqual(wallet_sdk.recipient("alice", chain), "alice")


@unittest.skipUnless(find_spec("wasmtime"), "native Compute runtime unavailable")
class CertifiedReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.test_sovereign_completion import CompletionTests
        CompletionTests.setUpClass()
        cls.fixture = CompletionTests()
        cls.crypto = cls.fixture.backend

    def chain(self, *, other=False):
        from qualification.unified_rules import StandardNativeLedger
        genesis = self.fixture.chain().genesis
        genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
        if other:
            genesis["accounts"]["alice"]["balance"] += 1
        return StandardNativeLedger(genesis, self.crypto)

    def test_existing_namespace_and_network_binding(self):
        chain = self.chain()
        foreign = self.chain(other=True)
        ref = compat.describe(chain, "bob")
        self.assertNotEqual(chain.chain_id, foreign.chain_id)
        self.assertEqual(ref["evm_address"].lower(), "0x" + evm.native_address(chain.state["accounts"]["bob"]["compute_id"]))
        self.assertEqual(ref["evm_address"], compat.describe(foreign, "bob")["evm_address"])
        self.assertEqual(compat.resolve(chain, ref), wallet_sdk.address(chain.chain_id, "bob"))
        with self.assertRaises(ValueError):
            compat.resolve(foreign, ref)
        for substitution in ({"account": "alice"}, {"evm_address": ref["evm_address"].lower() + "0"},
                             {"native_address": wallet_sdk.address(chain.chain_id, "alice")},
                             {"chain_id": foreign.chain_id}, {"schema": "other"}, {"extra": True}):
            with self.assertRaises(ValueError):
                compat.resolve(chain, {**ref, **substitution})
        with self.assertRaises(ValueError):
            compat.resolve(chain, ref["evm_address"])
        # Even a correctly formatted checksum is not an authority.
        with self.assertRaises(ValueError):
            compat.resolve(chain, {**ref, "evm_address": compat.describe(chain, "alice")["evm_address"]})

    def test_no_new_identity_or_contract_collision(self):
        chain = self.chain()
        with self.assertRaises(ValueError):
            compat.describe(self.fixture.chain(), "bob")
        with self.assertRaises(ValueError):
            compat.describe(chain, "absent")
        state = deepcopy(chain.state)
        state["accounts"]["alice"]["compute_id"] = state["accounts"]["bob"]["compute_id"]
        fake = SimpleNamespace(_state=state, chain_id=chain.chain_id, crypto=self.crypto)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            compat.describe(fake, "bob")
        state = deepcopy(chain.state)
        raw = evm.native_address(state["accounts"]["bob"]["compute_id"])
        state["compute"]["evm"] = {raw: {"code": "00"}}
        fake._state = state
        with self.assertRaisesRegex(ValueError, "overlaps"):
            compat.describe(fake, "bob")

    def test_native_wallet_and_signed_transfer_remain_identical(self):
        from qualification.unified_network import verify_certified
        chain = self.chain()
        ref = compat.describe(chain, "bob")
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: chain),
                                    wallet_sdk.Vault(Path(directory) / "vault", self.crypto))
            result = app.address({"account": "bob"})
            self.assertEqual(result["address"], ref["native_address"])
            self.assertEqual(result["evm_address"], ref["evm_address"])
            with self.assertRaises(ValueError):
                app.prepare({"operation": "transfer", "actor": "alice",
                             "input": {"to": ref["evm_address"], "amount": "42"}})

        proposed = compat.prepare_transfer(chain, "alice", ref, "42", "9")
        incumbent = wallet_sdk.prepare_transfer_handoff(chain, {
            "schema": wallet_sdk.TRANSFER_HANDOFF, "chain_id": chain.chain_id,
            "actor": "alice", "recipient": ref["native_address"], "amount": "42", "fee": "9",
        }, "alice")
        self.assertEqual(proposed, incumbent)
        body = proposed["review"]["transaction"]
        self.assertEqual(body["payload"]["to"], "bob")
        signatures = wallet.sign_message(self.crypto, self.fixture.keys["alice"], ledger.tx_message(body))
        self.assertEqual(set(signatures), set(ledger.PQ_ONLY_ALGORITHMS))
        for omitted in signatures:
            with self.assertRaises(ValueError):
                chain.prepare_block([ledger.envelope(body, {k: v for k, v in signatures.items() if k != omitted})])
        settled = verify_certified(chain, self.fixture.seal(chain, ledger.envelope(body, signatures)))
        self.assertEqual(settled.state["accounts"]["bob"]["balance"], 42)
        self.assertEqual(settled.state["accounts"]["alice"]["balance"], chain.state["accounts"]["alice"]["balance"] - 51)
        self.assertEqual(compat.describe(settled, "bob"), ref)

    def test_certified_rotation_preserves_alias_and_native_id(self):
        from qualification.unified_network import verify_certified
        chain = self.chain()
        ref = compat.describe(chain, "bob")
        replacement = wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS)
        body = chain.transaction("rotate", "bob", {"policy": ledger.make_policy(replacement.values(), version=2)})
        signed = ledger.envelope(body,
            wallet.sign_message(self.crypto, self.fixture.keys["bob"], ledger.tx_message(body)),
            proof=wallet.sign_message(self.crypto, replacement, ledger.proof_message(body)))
        successor = verify_certified(chain, self.fixture.seal(chain, signed))
        self.assertEqual(successor.state["accounts"]["bob"]["policy"]["version"], 2)
        self.assertEqual(compat.describe(successor, "bob"), ref)
        self.assertEqual(compat.resolve(successor, ref), ref["native_address"])


    def test_canonical_native_payment_addresses(self):
        chain, other = self.chain(), self.chain(other=True)
        p = compat.payment_address(chain, "bob")
        a = compat.describe(chain, "bob")["evm_address"]
        self.assertEqual(wallet_sdk.recipient(p, chain.chain_id, verified_ledger=chain), "bob")
        self.assertLessEqual(len(p), compat.MAX_PAYMENT_ADDRESS)
        for bad in (p + "?amount=1", p + "\n", " " + p, p.replace(":bob", ":alice"),
                    p.replace(a, compat.describe(chain, "alice")["evm_address"]),
                    p.replace("pay-native", "pay-token"), p.replace("sovereign:", "ethereum:"),
                    p.replace(a, a.lower()) if a.lower() != a else p.replace(a, a.upper()),
                    p.replace(chain.chain_id, other.chain_id), a, "x" * 385):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    compat.resolve_payment(chain, bad)
        with self.assertRaises(ValueError):
            wallet_sdk.recipient(p, chain.chain_id)
        with self.assertRaises(ValueError):
            wallet_sdk.recipient(p, other.chain_id, verified_ledger=other)
        with TemporaryDirectory() as directory:
            app = WalletApplication(SimpleNamespace(ledger=lambda: chain),
                                    wallet_sdk.Vault(Path(directory) / "vault", self.crypto))
            result = app.address({"account": "bob"})
            self.assertEqual(result["payment_address"], p)
            self.assertTrue(result["payment_qr"])
            self.assertEqual(app.payment_recipient({"address": p, "chain_id": chain.chain_id})["account"], "bob")
            for bad in ({"address": p, "chain_id": other.chain_id},
                        {"address": compat.payment_address(other, "bob"), "chain_id": chain.chain_id},
                        {"address": a, "chain_id": chain.chain_id}):
                with self.assertRaises(ValueError):
                    app.payment_recipient(bad)
            prepared = app.prepare({"operation": "transfer", "actor": "alice", "input": {"to": p, "amount": "42"}})
            old = app.prepare({"operation": "transfer", "actor": "alice",
                               "input": {"to": wallet_sdk.address(chain.chain_id, "bob"), "amount": "42"}})
            self.assertEqual(prepared, old)
        proposal = {"schema": wallet_sdk.TRANSFER_HANDOFF, "chain_id": chain.chain_id,
                    "actor": "alice", "recipient": p, "amount": "42", "fee": "9"}
        self.assertEqual(wallet_sdk.prepare_transfer_handoff(chain, proposal, "alice")["review"]["transaction"]["payload"]["to"], "bob")


    def test_payment_reference_survives_certified_rotation(self):
        from qualification.unified_network import verify_certified
        chain = self.chain()
        payment = compat.payment_address(chain, "bob")
        replacement = wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS)
        body = chain.transaction("rotate", "bob", {"policy": ledger.make_policy(replacement.values(), version=2)})
        signed = ledger.envelope(body,
            wallet.sign_message(self.crypto, self.fixture.keys["bob"], ledger.tx_message(body)),
            proof=wallet.sign_message(self.crypto, replacement, ledger.proof_message(body)))
        successor = verify_certified(chain, self.fixture.seal(chain, signed))
        self.assertEqual(compat.payment_address(successor, "bob"), payment)
        self.assertEqual(wallet_sdk.recipient(payment, successor.chain_id, verified_ledger=successor), "bob")
        proposal = {"schema": wallet_sdk.TRANSFER_HANDOFF, "chain_id": successor.chain_id,
                    "actor": "alice", "recipient": payment, "amount": "42", "fee": "9"}
        prepared = wallet_sdk.prepare_transfer_handoff(successor, proposal, "alice")
        body = prepared["review"]["transaction"]
        signatures = wallet.sign_message(self.crypto, self.fixture.keys["alice"], ledger.tx_message(body))
        self.assertEqual(set(signatures), set(ledger.PQ_ONLY_ALGORITHMS))
        for omitted in signatures:
            with self.assertRaises(ValueError):
                successor.prepare_block([ledger.envelope(body, {k: v for k, v in signatures.items() if k != omitted})])
        settled = verify_certified(successor, self.fixture.seal(successor, ledger.envelope(body, signatures)))
        self.assertEqual(settled.state["accounts"]["bob"]["balance"], 42)
        self.assertEqual(compat.payment_address(settled, "bob"), payment)

    @unittest.skipUnless(os.environ.get("SOV_ADDRESS_BROWSER") == "1", "dedicated browser campaign")
    def test_real_browser_payment_journey(self):
        from threading import Thread
        from playwright.sync_api import sync_playwright, expect
        from cryptogenesis.wallet_app import WalletServer
        from qualification.wallet_journey import click_request, go, save_download, select_account

        chain = self.chain()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = WalletApplication(SimpleNamespace(ledger=lambda: chain),
                                    wallet_sdk.Vault(root / "vault", self.crypto))
            with WalletServer(app) as server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    with sync_playwright() as browser_api:
                        browser = browser_api.chromium.launch(headless=True)
                        context = browser.new_context(permissions=["clipboard-read", "clipboard-write"],
                                                      accept_downloads=True)
                        page = context.new_page()
                        page.goto(server.origin + "/#" + server.token)
                        select_account(page, "alice")
                        go(page, "receive")
                        page.locator("#address-account").fill("bob")
                        result = click_request(page, "address", '#address-form button[type="submit"]')
                        payment = result["payment_address"]
                        expect(page.locator("#evm-address-text")).to_have_text(result["evm_address"])
                        expect(page.locator("#evm-address-details")).to_be_visible()
                        page.locator("#copy-address").click()
                        page.wait_for_function("async expected => (await navigator.clipboard.readText()) === expected",
                                               arg=payment)
                        image = root / "native-payment.png"
                        save_download(page, "#save-qr", image)
                        page.locator("#copy-legacy-address").click()
                        page.wait_for_function("async expected => (await navigator.clipboard.readText()) === expected",
                                               arg=result["address"])
                        page.locator("#address-account").fill("alice")
                        expect(page.locator("#address-result")).to_be_hidden()
                        go(page, "send")
                        page.locator("#qr-file").set_input_files(image)
                        expect(page.locator("#recipient")).to_have_value(payment, timeout=30_000)
                        page.locator("#amount").fill("42")
                        prepared = click_request(page, "prepare", '#send-form button[type="submit"]')
                        self.assertEqual(prepared["review"]["recipient"], "bob")
                        self.assertEqual(prepared["review"]["chain_id"], chain.chain_id)
                        self.assertEqual(chain.height, 0)
                        browser.close()
                finally:
                    server.shutdown()
                    worker.join(timeout=10)
