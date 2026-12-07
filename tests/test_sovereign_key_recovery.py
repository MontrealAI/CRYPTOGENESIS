"""Public disposable vectors only: qualification, not wallet admission."""
import base64
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from qualification.sovereign_key_recovery import reference as r

CHAIN = "0" * 96 + ":" + "1" * 96
PHRASE = "abandon " * 23 + "art"
SECRET = "TREZOR"  # Published upstream vector; never a real recovery phrase.
INPUTS = {
    "ml-dsa-65": "78aaad69929d6b6e75b8c8c132691dfed2d4f1556682541279e54bf07b4b32b7",
    "slh-dsa-sha2-128f": "e60833d789d1c1460342cf5ef87303b434b2008e67b89829337b5823695fac2eaf67bd5be9889ba671af98ec617b638c",
}
PUBLIC_DIGESTS = {
    "ml-dsa-65": "63dc32c84a8a748e47a7990852871b7d6a347bc3b8496b407636c62077aa27f4",
    "slh-dsa-sha2-128f": "7e281556058c18222873b220016a3192975b61cdabce0d3334f65d7fc70c1bdd",
}


class MnemonicVectors(unittest.TestCase):
    def test_all_pinned_24_word_vectors(self):
        rows = json.loads(Path(r.__file__).with_name("bip39-vectors.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 4)
        for row in rows:
            entropy = bytes.fromhex(row["entropy"])
            self.assertEqual(r.encode_entropy(entropy), row["mnemonic"])
            self.assertEqual(r.decode_mnemonic(row["mnemonic"]), entropy)
            self.assertEqual(r.bip39_seed(row["mnemonic"], SECRET).hex(), row["seed"])

    def test_generation_and_checksum(self):
        with patch.object(r.secrets, "token_bytes", return_value=bytes(32)) as entropy:
            self.assertEqual(r.generate_mnemonic(), PHRASE)
            entropy.assert_called_once_with(32)
        for bad in ("", "abandon " * 23 + "abandon", PHRASE.replace("art", "notaword"), "abandon " * 12):
            with self.assertRaises(ValueError):
                r.decode_mnemonic(bad)
        self.assertEqual(r.decode_mnemonic(r.generate_mnemonic()).__len__(), 32)

    def test_exact_optional_passphrase(self):
        self.assertEqual(r.bip39_seed(PHRASE, "\u00e9"), r.bip39_seed(PHRASE, "e\u0301"))
        self.assertNotEqual(r.bip39_seed(PHRASE, ""), r.bip39_seed(PHRASE, " "))
        self.assertNotEqual(r.bip39_seed(PHRASE, SECRET), r.bip39_seed(PHRASE, SECRET.lower()))

    def test_domain_separation_and_bounds(self):
        first = r.derive_inputs(PHRASE, SECRET, CHAIN)
        self.assertEqual({k: v.hex() for k, v in first.items()}, INPUTS)
        self.assertNotEqual(first, r.derive_inputs(PHRASE, "", CHAIN))
        self.assertNotEqual(first, r.derive_inputs(PHRASE, SECRET, CHAIN, 1))
        self.assertNotEqual(first, r.derive_inputs(PHRASE, SECRET, "2" * 96 + ":" + "1" * 96))
        self.assertNotEqual(first["ml-dsa-65"], first["slh-dsa-sha2-128f"][:32])
        for bad in (-1, 2**31, True, "0"):
            with self.assertRaises(ValueError):
                r.derive_inputs(PHRASE, SECRET, CHAIN, bad)
        with self.assertRaises(ValueError):
            r.derive_inputs(PHRASE, SECRET, "wrong-chain")


class NativeRecoveryQualification(unittest.TestCase):
    def test_public_keys_match_independent_nist_acvp_cases(self):
        library = os.environ.get("SOV_KEY_TEST_LIBCRYPTO")
        if not library:
            self.skipTest("run the dedicated recovery qualification with explicit libcrypto")
        from cryptogenesis.crypto import OpenSSLCrypto

        fixture = json.loads(Path(r.__file__).with_name("acvp-keygen.json").read_text(encoding="utf-8"))
        self.assertEqual([(group["suite"], len(group["cases"])) for group in fixture["groups"]],
                         [("ml-dsa-65", 25), ("slh-dsa-sha2-128f", 10)])
        backend = OpenSSLCrypto(memory_library=library)
        botan_library = os.environ.get("SOV_KEY_TEST_BOTAN_LIBRARY")
        alternative = None
        if botan_library:
            from qualification.sovereign_key_recovery.botan_backend import BotanRecovery
            from cryptogenesis.crypto import CryptoError

            with patch("qualification.sovereign_key_recovery.botan_backend.C.CDLL") as loader:
                with self.assertRaisesRegex(CryptoError, "library digest does not match"):
                    BotanRecovery(Path(botan_library), "0" * 64)
                loader.assert_not_called()
            alternative = BotanRecovery(Path(botan_library), os.environ["SOV_KEY_TEST_BOTAN_SHA256"])
        for group in fixture["groups"]:
            for case in group["cases"]:
                with self.subTest(suite=group["suite"], case=case["case"]):
                    seed = bytes.fromhex(case["seed"])
                    key = r._seeded_key(backend, group["suite"], seed)
                    # The provider validated the native SPKI before returning it.
                    # The final BIT STRING contains the raw NIST public key.
                    raw = base64.b64decode(key.public_key, validate=True)[-group["public_bytes"]:]
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), case["public_sha256"])
                    if alternative is not None:
                        independent = alternative.key(backend, group["suite"], seed)
                        self.assertEqual(independent.public_key, key.public_key)
                        message = b"SOVEREIGN public recovery vector"
                        signature = backend.sign(independent, message)
                        self.assertTrue(backend.verify(key.algorithm, key.public_key, signature, message))
                        self.assertFalse(backend.verify(key.algorithm, key.public_key, signature, message + b"!"))

    def test_two_native_families_and_legacy_vault(self):
        # Ordinary full-suite runs have their own native backend controls.
        # The dedicated workflow below requires this exact memory path.
        library = os.environ.get("SOV_KEY_TEST_LIBCRYPTO")
        if not library:
            self.skipTest("run the dedicated recovery qualification with explicit libcrypto")
        from cryptogenesis import backup, wallet
        from cryptogenesis.codec import canonical
        from cryptogenesis.crypto import OpenSSLCrypto
        from cryptogenesis.wallet_sdk import Vault

        crypto = OpenSSLCrypto(memory_library=library)
        first = r.recover_keys(crypto, PHRASE, SECRET, CHAIN)
        restored = r.recover_keys(crypto, PHRASE, SECRET, CHAIN)
        public = lambda keys: {k: v.public_key for k, v in keys.items()}
        self.assertEqual(public(first), public(restored))
        self.assertEqual({name: hashlib.sha256(base64.b64decode(key.public_key)).hexdigest()
                          for name, key in first.items()}, PUBLIC_DIGESTS)
        self.assertEqual(r.candidate_account_id(CHAIN, first), r.candidate_account_id(CHAIN, restored))
        different = r.recover_keys(crypto, PHRASE, "", CHAIN)
        self.assertNotEqual(r.candidate_account_id(CHAIN, first), r.candidate_account_id(CHAIN, different))
        message = b"SOVEREIGN/qualification/mnemonic-v1/public-test"
        for name, key in restored.items():
            sig = crypto.sign(key, message)
            self.assertTrue(crypto.verify(name, first[name].public_key, sig, message))
            self.assertFalse(crypto.verify(name, different[name].public_key, sig, message))
            self.assertFalse(crypto.verify(name, first[name].public_key, sig, message + b"!"))
        # Recreate the same native keyset in a fresh existing-format encrypted
        # vault; the original file is not needed. No real funds or network.
        local_password = "disposable local qualification unlock password"
        with TemporaryDirectory() as directory:
            vault = Vault(Path(directory) / "fresh", crypto)
            encrypted = backup._seal(canonical(wallet.wallet_document(restored)), local_password)
            entry = vault.restore("candidate", encrypted, local_password)
            self.assertEqual(entry["keys"], public(first))
            self.assertEqual(vault.check_backup(vault.extract("candidate"), local_password), public(first))
            with self.assertRaises(ValueError):
                vault.check_backup(vault.extract("candidate"), "incorrect qualification password")
