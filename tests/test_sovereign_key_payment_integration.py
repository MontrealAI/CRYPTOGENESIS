"""Combined native mnemonic and network-bound payment qualification.

Disposable credentials and valueless native certificates only.  This tests
the actual candidate APIs, not production custody or physical hardware.
"""
from base64 import b64encode
from importlib.util import find_spec
import json
import os
from pathlib import Path
from shutil import rmtree
import secrets
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import backup, ledger, wallet, wallet_sdk
from cryptogenesis import wallet_evm_address as addresses
from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.sdk import native_supply
from cryptogenesis.wallet_app import WalletApplication
from qualification.sovereign_key_recovery.__main__ import discover
from qualification.sovereign_key_recovery import reference
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native


@unittest.skipUnless(find_spec("wasmtime"), "native Compute runtime unavailable")
class CombinedWalletQualification(unittest.TestCase):
    def test_words_restore_registered_payment_identity_after_governed_recovery(self):
        library = os.environ.get("SOV_KEY_TEST_LIBCRYPTO")
        if not library:
            self.skipTest("dedicated qualification requires an explicit native memory library")
        from tests.test_sovereign_completion import CompletionTests

        CompletionTests.setUpClass()
        fixture = CompletionTests()
        backend = fixture.backend
        derivation = OpenSSLCrypto(memory_library=library)
        genesis = fixture.chain().genesis
        genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
        view = SimpleNamespace(chain=StandardNativeLedger(genesis, backend))
        view.ledger = lambda: view.chain
        supply = native_supply(view.chain)
        seals = []
        phrase = reference.generate_mnemonic()
        extra = secrets.token_urlsafe(24)
        recovery_phrase = reference.generate_mnemonic()
        replacement_phrase = reference.generate_mnemonic()
        initial = reference.recover_keys(derivation, phrase, extra, view.chain.chain_id)
        owner = reference.candidate_account_id(view.chain.chain_id, initial)

        def enroll(vault, name, keys, password):
            # Encrypt freshly derived keys locally. Never export/import a prior
            # wallet file; this is the same sealed-vault path as the terminal.
            ciphertext = backup._seal(canonical(wallet.wallet_document(keys)), password)
            vault.restore(name, ciphertext, password)

        def recover(vault, name, words, secret, index, password, role, version):
            keys = reference.recover_keys(derivation, words, secret, view.chain.chain_id, index)
            matches = discover(view.chain, {index: keys})
            self.assertEqual(len(matches), 1)
            self.assertEqual((matches[0]["account"], matches[0]["role"], matches[0]["policy_version"]),
                             (owner, role, version))
            enroll(vault, name, keys, password)
            return matches[0]

        def application(root):
            return WalletApplication(view, wallet_sdk.Vault(root, derivation))

        def execute(app, operation, actor, fields, credentials):
            prepared = app.prepare({"operation": operation, "actor": actor, "input": fields})
            review = prepared["review"]
            self.assertEqual((review["actor"], review["chain_id"]), (actor, view.chain.chain_id))
            request = {"request": prepared["request"], "approval": review["approval"]}
            fragments = app.sign({**request, "credentials": [
                {"vault": name, "password": b64encode(password.encode()).decode(), "purpose": role}
                for name, password, role in credentials]})
            parts = loads(fragments["fragments"])
            self.assertEqual({(p["purpose"], p["algorithm"]) for p in parts},
                             {(role, suite) for _, _, role in credentials for suite in ledger.PQ_ONLY_ALGORITHMS})
            assembled = app.assemble({**request, "fragments": [fragments["fragments"]]})
            signed = loads(assembled["envelope"])
            if operation == "transfer":
                self.assertEqual(set(signed["signatures"]), set(ledger.PQ_ONLY_ALGORITHMS))
                for removed in signed["signatures"]:
                    incomplete = ledger.envelope(signed["body"],
                        {k: v for k, v in signed["signatures"].items() if k != removed})
                    with self.assertRaises(ValueError):
                        view.chain.prepare_block([incomplete])
            seal = fixture.seal(view.chain, signed)
            view.chain = verify_certified(view.chain, seal)
            seals.append(seal)
            self.assertEqual(native_supply(view.chain), supply)
            return review

        with TemporaryDirectory(prefix="sovereign-combined-test-") as directory:
            root = Path(directory)
            old_dir, second_dir, third_dir = (root / name for name in ("original", "restored", "successor"))
            password1, password2, password3 = (secrets.token_urlsafe(24) for _ in range(3))
            old = application(old_dir)
            enroll(old.vault, "spending", initial, password1)
            enroll(old.vault, "sponsor", fixture.keys["alice"], password1)
            card = wallet_sdk.receive_card(view.chain.chain_id, owner, old.vault.policy("spending"))
            wallet_sdk.inspect_receive(card, view.chain, fresh=True)
            execute(old, "sponsor_account", "alice", {"card": canonical(card).decode("ascii"), "amount": "1000"},
                    (("sponsor", password1, "authorize"), ("spending", password1, "proof")))
            received = old.address({"account": owner})
            payment = received["payment_address"]
            identity = received["evm_address"]
            self.assertEqual(old.payment_recipient({"address": payment, "chain_id": view.chain.chain_id})["account"], owner)
            execute(old, "transfer", "alice", {"to": payment, "amount": "75"},
                    (("sponsor", password1, "authorize"),))
            recovery_keys = reference.recover_keys(derivation, recovery_phrase, "", view.chain.chain_id, 1)
            enroll(old.vault, "recovery", recovery_keys, password1)
            execute(old, "set_recovery", owner, {"vault": "recovery"},
                    (("spending", password1, "authorize"), ("recovery", password1, "proof")))
            self.assertEqual(view.chain.state["accounts"][owner]["balance"], 1075)
            # Drop all original local custody. The only retained private
            # recovery inputs are the disposable words and optional secret.
            del initial, recovery_keys, old, password1
            rmtree(old_dir)
            self.assertFalse(old_dir.exists())

            second = application(second_dir)
            self.assertEqual(second.vault.list(), [])
            wrong = reference.recover_keys(derivation, phrase, extra + "wrong", view.chain.chain_id)
            self.assertEqual(discover(view.chain, {0: wrong}), [])
            del wrong
            recover(second.vault, "spending", phrase, extra, 0, password2, "spending", 1)
            recover(second.vault, "recovery", recovery_phrase, "", 1, password2, "recovery", 1)
            self.assertEqual(second.address({"account": owner})["payment_address"], payment)
            recipient = addresses.payment_address(view.chain, "bob")
            intent = second.prepare({"operation": "transfer", "actor": owner,
                                     "input": {"to": recipient, "amount": "42"}})
            with self.assertRaises(ValueError):
                second.sign({"request": intent["request"], "approval": intent["review"]["approval"],
                    "credentials": [{"vault": "recovery", "password": b64encode(password2.encode()).decode(),
                                     "purpose": "authorize"}]})
            execute(second, "transfer", owner, {"to": recipient, "amount": "42"},
                    (("spending", password2, "authorize"),))
            replacement = reference.recover_keys(derivation, replacement_phrase, "", view.chain.chain_id, 2)
            enroll(second.vault, "replacement", replacement, password2)
            execute(second, "recover", owner, {"vault": "replacement"},
                    (("recovery", password2, "authorize"), ("replacement", password2, "proof")))
            self.assertEqual(view.chain.state["accounts"][owner]["policy"]["version"], 2)
            self.assertNotIn("recovery", view.chain.state["accounts"][owner])
            self.assertEqual(second.address({"account": owner})["payment_address"], payment)
            del second, replacement, password2
            rmtree(second_dir)
            self.assertFalse(second_dir.exists())

            third = application(third_dir)
            self.assertEqual(third.vault.list(), [])
            for words, secret, index in ((phrase, extra, 0), (recovery_phrase, "", 1)):
                obsolete = reference.recover_keys(derivation, words, secret, view.chain.chain_id, index)
                self.assertEqual(discover(view.chain, {index: obsolete}), [])
                del obsolete
            recover(third.vault, "current", replacement_phrase, "", 2, password3, "spending", 2)
            enroll(third.vault, "sponsor", fixture.keys["alice"], password3)
            current = third.address({"account": owner})
            self.assertEqual((current["payment_address"], current["evm_address"]), (payment, identity))
            for bad in (identity, payment.replace(view.chain.chain_id, "0" * 96 + ":" + "1" * 96),
                        payment + "?amount=33"):
                with self.assertRaises(ValueError):
                    third.payment_recipient({"address": bad, "chain_id": view.chain.chain_id})
            execute(third, "transfer", "alice", {"to": payment, "amount": "33"},
                    (("sponsor", password3, "authorize"),))
            execute(third, "transfer", owner, {"to": recipient, "amount": "41"},
                    (("current", password3, "authorize"),))
            self.assertEqual(view.chain.state["accounts"][owner]["balance"], 1007)
            self.assertEqual(view.chain.state["accounts"]["bob"]["balance"], 83)
            self.assertEqual(view.chain.state["accounts"]["treasury"]["balance"], 50)
            self.assertEqual(addresses.payment_address(view.chain, owner), payment)
            del third, password3
            rmtree(third_dir)

            # Keyless replay from genesis; no private vault or signer is used.
            replay = StandardNativeLedger(genesis, StandardCrypto())
            for seal in seals:
                replay = verify_certified(replay, seal)
            self.assertEqual(replay.tip, view.chain.tip)
            self.assertEqual(replay.state_commitment(), view.chain.state_commitment())
            self.assertEqual(native_supply(replay), supply)
            self.assertEqual(addresses.payment_address(replay, owner), payment)
            if path := os.environ.get("SOV_KEY_PAYMENT_RECEIPT"):
                Path(path).write_text(json.dumps({
                    "scope": "in-process native TEST certificate and wallet API qualification",
                    "chain_id": replay.chain_id, "account": owner, "evm_identifier": identity,
                    "payment_address": payment, "height": replay.height, "tip": replay.tip,
                    "certificates": len(seals), "supply": supply,
                    "original_and_restored_vaults_removed": True,
                    "prior_secret_backup_file_imports": 0, "wrong_secret_refused": True,
                    "obsolete_and_consumed_recovery_keys_refused": True,
                    "payment_identity_preserved_after_recovery": True,
                    "both_native_signatures_required": True, "keyless_replay": True,
                    "balances": {"owner": "1007", "recipient": "83", "treasury": "50"}
                }, sort_keys=True, indent=2) + "\n", encoding="utf-8")
