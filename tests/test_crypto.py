"""Real cryptographic interoperability and malformed-input rejection tests."""

import base64
from dataclasses import FrozenInstanceError
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from cryptogenesis.crypto import (
    ALGORITHMS, DEFAULT_ALGORITHMS, MAX_MESSAGE_BYTES, MAX_PRIVATE_KEY_BYTES,
    MAX_PUBLIC_KEY_BYTES, SIGNATURE_CONTEXT, CryptoError, KeyPair, OpenSSLCrypto,
)


class CryptoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {name: cls.crypto.generate(name) for name in DEFAULT_ALGORITHMS}
        cls.other_keys = {name: cls.crypto.generate(name) for name in DEFAULT_ALGORITHMS}
        cls.message = b"CRYPTOGENESIS/v1/test\x00canonical transcript"
        cls.signatures = {name: cls.crypto.sign(key, cls.message) for name, key in cls.keys.items()}

    def test_all_real_schemes_accept_valid_signatures(self):
        for name, pair in self.keys.items():
            with self.subTest(algorithm=name):
                self.assertTrue(self.crypto.validate_public_key(name, pair.public_key))
                self.assertTrue(self.crypto.verify(name, pair.public_key, self.signatures[name], self.message))
                self.assertEqual(len(base64.b64decode(self.signatures[name])), ALGORITHMS[name].signature_bytes)

    def test_changed_message_key_or_signature_is_rejected(self):
        for name, pair in self.keys.items():
            with self.subTest(algorithm=name):
                signature = self.signatures[name]
                self.assertFalse(self.crypto.verify(name, pair.public_key, signature, self.message + b"!"))
                self.assertFalse(self.crypto.verify(name, self.other_keys[name].public_key, signature, self.message))
                altered = bytearray(base64.b64decode(signature))
                altered[len(altered) // 2] ^= 1
                self.assertFalse(self.crypto.verify(name, pair.public_key, base64.b64encode(altered).decode(), self.message))

    def test_algorithm_relabeling_does_not_create_another_family(self):
        for actual, pair in self.keys.items():
            for claimed in DEFAULT_ALGORITHMS:
                if actual != claimed:
                    with self.subTest(actual=actual, claimed=claimed):
                        self.assertFalse(self.crypto.validate_public_key(claimed, pair.public_key))
                        self.assertFalse(self.crypto.verify(claimed, pair.public_key, self.signatures[actual], self.message))

    def test_public_key_der_structure_and_oid_are_strict(self):
        raw = base64.b64decode(self.keys["ed25519"].public_key)
        invalid = [
            b"", raw + b"\x00", raw[:-1], b"\x30\x80" + raw[2:] + b"\x00\x00",
            b"\x30\x81" + raw[1:], raw.replace(bytes.fromhex("2b6570"), bytes.fromhex("2b6571")),
            raw[:11] + b"\x01" + raw[12:],
        ]
        for data in invalid:
            with self.subTest(data=data[:16].hex()):
                self.assertFalse(self.crypto.validate_public_key("ed25519", base64.b64encode(data).decode()))

    def test_ed25519_enrollment_rejects_noncanonical_low_and_mixed_order_points(self):
        prefix = base64.b64decode(self.keys["ed25519"].public_key)[:-32]
        mixed_order = bytes.fromhex("b0bfe83c17bc76a56d48f558b2e481436367d330d13b69733f32aa0ed50b99f3")
        for point in (bytes(32), b"\x01" + bytes(31), b"\xff" * 32, mixed_order):
            with self.subTest(point=point.hex()):
                public_key = base64.b64encode(prefix + point).decode("ascii")
                self.assertFalse(self.crypto.validate_public_key("ed25519", public_key))

    def test_ed25519_rfc_8032_known_answer(self):
        # RFC 8032 section 7.1, test case 2. Only public material is used.
        raw_key = bytes.fromhex("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
        raw_signature = bytes.fromhex(
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
            "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
        )
        public_key = base64.b64encode(bytes.fromhex("302a300506032b6570032100") + raw_key).decode("ascii")
        signature = base64.b64encode(raw_signature).decode("ascii")
        self.assertTrue(self.crypto.verify("ed25519", public_key, signature, b"r"))
        self.assertFalse(self.crypto.verify("ed25519", public_key, signature, b"s"))

    def test_nist_acvp_known_answers_for_the_two_post_quantum_suites(self):
        path = Path(__file__).with_name("vectors") / "nist-acvp-signature.json"
        for vector in json.loads(path.read_text(encoding="utf-8")):
            name = vector["algorithm"]
            with self.subTest(algorithm=name, case=vector["tcId"]), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                public_key, message, signature = (base64.b64decode(vector[key]) for key in (
                    "public_key", "message", "signature",
                ))
                (root / "public.der").write_bytes(public_key)
                (root / "message").write_bytes(message)
                (root / "signature").write_bytes(signature)
                self.assertTrue(self.crypto.validate_public_key(name, vector["public_key"]))
                # The public ACVP fixtures define their own contexts. Verify
                # independently against those contexts and reject in GENESIS.
                result = subprocess.run([
                    self.crypto.binary, "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                    "-inkey", str(root / "public.der"), "-in", str(root / "message"),
                    "-sigfile", str(root / "signature"), "-pkeyopt",
                    "hexcontext-string:" + vector["context"], "-provider", "default",
                ], capture_output=True, timeout=20, check=False)
                self.assertEqual(result.returncode, 0, result.stderr.decode("ascii", errors="replace"))
                self.assertFalse(self.crypto.verify(name, vector["public_key"], vector["signature"], message))

    def test_noncanonical_base64_and_oversized_material_fail_closed(self):
        public = self.keys["ed25519"].public_key
        signature = self.signatures["ed25519"]
        for invalid in [None, [], b"abc", "", public + "\n", public + "=", "é" * 10, "A" * (MAX_PUBLIC_KEY_BYTES * 4)]:
            with self.subTest(kind=type(invalid).__name__):
                self.assertFalse(self.crypto.validate_public_key("ed25519", invalid))
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        pad_bits = public[:-2] + alphabet[alphabet.index(public[-2]) + 1] + "="
        self.assertEqual(base64.b64decode(public), base64.b64decode(pad_bits))
        self.assertFalse(self.crypto.validate_public_key("ed25519", pad_bits))
        for invalid in [None, [], b"abc", "", signature + "\n", "A" * 100000]:
            self.assertFalse(self.crypto.verify("ed25519", public, invalid, self.message))

    def test_unknown_algorithm_is_never_accepted(self):
        for unknown in ["rsa", "ML-DSA-65", "", None, []]:
            with self.subTest(algorithm=unknown):
                with self.assertRaises(CryptoError):
                    self.crypto.generate(unknown)
                self.assertFalse(self.crypto.validate_public_key(unknown, self.keys["ed25519"].public_key))
                self.assertFalse(self.crypto.verify(unknown, self.keys["ed25519"].public_key, self.signatures["ed25519"], self.message))

    def test_private_public_mismatch_is_rejected(self):
        for name, pair in self.keys.items():
            with self.subTest(algorithm=name):
                wrong = KeyPair(name, pair.private_pem, self.other_keys[name].public_key)
                with self.assertRaisesRegex(CryptoError, "does not match"):
                    self.crypto.sign(wrong, self.message)

    def test_private_key_cannot_be_relabelled(self):
        wrong = KeyPair("ml-dsa-65", self.keys["ed25519"].private_pem, self.keys["ml-dsa-65"].public_key)
        with self.assertRaises(CryptoError):
            self.crypto.sign(wrong, self.message)

    def test_private_keys_are_not_printed_in_repr_or_errors(self):
        pair = self.keys["ed25519"]
        self.assertNotIn("PRIVATE KEY", repr(pair))
        malformed = KeyPair("ed25519", b"secret-marker-invalid-pem", pair.public_key)
        with self.assertRaises(CryptoError) as raised:
            self.crypto.sign(malformed, self.message)
        self.assertNotIn("secret-marker", str(raised.exception))
        self.assertNotIn("cryptogenesis-sign-", str(raised.exception))

    def test_message_and_private_key_bounds(self):
        pair = self.keys["ed25519"]
        for message in ["string", bytearray(b"data"), None, b"x" * (MAX_MESSAGE_BYTES + 1)]:
            with self.subTest(kind=type(message).__name__):
                with self.assertRaises(CryptoError):
                    self.crypto.sign(pair, message)
                self.assertFalse(self.crypto.verify("ed25519", pair.public_key, self.signatures["ed25519"], message))
        for private in [b"", "private", b"x" * (MAX_PRIVATE_KEY_BYTES + 1)]:
            with self.assertRaises(CryptoError):
                self.crypto.sign(KeyPair("ed25519", private, pair.public_key), self.message)

    def test_empty_transcript_is_explicitly_rejected(self):
        for name, pair in self.keys.items():
            with self.subTest(algorithm=name):
                with self.assertRaisesRegex(CryptoError, "nonempty"):
                    self.crypto.sign(pair, b"")
                self.assertFalse(self.crypto.verify(name, pair.public_key, self.signatures[name], b""))

    def test_signatures_interoperate_with_direct_openssl_calls(self):
        for name, pair in self.keys.items():
            with self.subTest(algorithm=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory)
                (path / "public.der").write_bytes(base64.b64decode(pair.public_key))
                (path / "message").write_bytes(self.message)
                (path / "signature").write_bytes(base64.b64decode(self.signatures[name]))
                descriptor = os.open(path / "private.pem", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(pair.private_pem)
                context = [] if name == "ed25519" else ["-pkeyopt", f"context-string:{SIGNATURE_CONTEXT}"]
                verify = subprocess.run([
                    self.crypto.binary, "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                    "-inkey", str(path / "public.der"), "-in", str(path / "message"),
                    "-sigfile", str(path / "signature"), *context,
                ], capture_output=True, timeout=20, check=False)
                self.assertEqual(verify.returncode, 0)
                generated = subprocess.run([
                    self.crypto.binary, "pkeyutl", "-sign", "-rawin", "-inkey", str(path / "private.pem"),
                    "-in", str(path / "message"), *context,
                ], capture_output=True, timeout=20, check=False)
                self.assertEqual(generated.returncode, 0)
                self.assertTrue(self.crypto.verify(name, pair.public_key, base64.b64encode(generated.stdout).decode(), self.message))

    def test_pqc_context_mismatch_rejects_an_otherwise_valid_signature(self):
        for name in ["ml-dsa-65", "slh-dsa-sha2-128f"]:
            pair = self.keys[name]
            with self.subTest(algorithm=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory)
                (path / "public.der").write_bytes(base64.b64decode(pair.public_key))
                (path / "message").write_bytes(self.message)
                (path / "signature").write_bytes(base64.b64decode(self.signatures[name]))
                result = subprocess.run([
                    self.crypto.binary, "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                    "-inkey", str(path / "public.der"), "-in", str(path / "message"),
                    "-sigfile", str(path / "signature"), "-pkeyopt", "context-string:another-protocol",
                ], capture_output=True, timeout=20, check=False)
                self.assertNotEqual(result.returncode, 0)

    def test_algorithms_and_keypair_are_immutable(self):
        with self.assertRaises(TypeError):
            ALGORITHMS["attacker"] = ALGORITHMS["ed25519"]
        with self.assertRaises(FrozenInstanceError):
            self.keys["ed25519"].algorithm = "ml-dsa-65"

    def test_missing_binary_and_old_version_are_rejected(self):
        with self.assertRaises(CryptoError):
            OpenSSLCrypto("/this-executable-does-not-exist")
        completed = subprocess.CompletedProcess(["openssl", "version"], 0, b"OpenSSL 3.4.0", b"")
        with mock.patch("cryptogenesis.crypto.subprocess.run", return_value=completed):
            with self.assertRaisesRegex(CryptoError, "3.5"):
                OpenSSLCrypto()

    def test_process_timeout_and_failure_are_sanitized(self):
        with mock.patch("cryptogenesis.crypto.subprocess.run", side_effect=subprocess.TimeoutExpired("secret", 20)):
            self.assertFalse(self.crypto.verify("ed25519", self.keys["ed25519"].public_key, self.signatures["ed25519"], self.message))
            with self.assertRaises(CryptoError) as raised:
                self.crypto.sign(self.keys["ed25519"], self.message)
            self.assertNotIn("secret", str(raised.exception))

    def test_external_openssl_configuration_is_ignored(self):
        with mock.patch.dict(os.environ, {"OPENSSL_CONF": "/nonexistent/config.cnf", "OPENSSL_MODULES": "/nonexistent/modules"}):
            backend = OpenSSLCrypto()
            self.assertTrue(backend.verify("ed25519", self.keys["ed25519"].public_key, self.signatures["ed25519"], self.message))

    def test_transient_public_validation_failure_does_not_poison_cache(self):
        backend = OpenSSLCrypto()
        public = self.keys["ed25519"].public_key
        with mock.patch("cryptogenesis.crypto.subprocess.run", side_effect=subprocess.TimeoutExpired("openssl", 20)):
            self.assertFalse(backend.validate_public_key("ed25519", public))
        self.assertTrue(backend.validate_public_key("ed25519", public))

    def test_doctor_exercises_all_three_real_schemes(self):
        report = self.crypto.doctor()
        self.assertTrue(report["ok"])
        self.assertEqual({item["algorithm"] for item in report["algorithms"]}, set(DEFAULT_ALGORITHMS))
        self.assertTrue(all(item["ok"] for item in report["algorithms"]))


if __name__ == "__main__":
    unittest.main()
