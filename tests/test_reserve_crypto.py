import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from cryptogenesis.crypto import ALGORITHMS, DEFAULT_ALGORITHMS, CryptoError, KeyPair, OpenSSLCrypto


RESERVE = "rsa-pss-3072-sha384"
TRANSCRIPT = b"CRYPTOGENESIS/REGENESIS/test/reserve-roundtrip/v1"


class ReserveCryptoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.key = cls.crypto.generate(RESERVE)
        cls.other_key = cls.crypto.generate(RESERVE)

    def test_reserve_is_absent_from_genesis_default_algorithms(self):
        self.assertNotIn(RESERVE, ALGORITHMS)
        self.assertNotIn(RESERVE, DEFAULT_ALGORITHMS)

    def test_real_transcripts_require_the_exact_key_and_message(self):
        signature = self.crypto.sign(self.key, TRANSCRIPT)
        self.assertEqual(len(base64.b64decode(signature)), 384)
        self.assertTrue(self.crypto.verify(RESERVE, self.key.public_key, signature, TRANSCRIPT))
        self.assertFalse(self.crypto.verify(RESERVE, self.other_key.public_key, signature, TRANSCRIPT))
        self.assertFalse(self.crypto.verify(RESERVE, self.key.public_key, signature, TRANSCRIPT + b"!"))
        mismatched = KeyPair(RESERVE, self.key.private_pem, self.other_key.public_key)
        with self.assertRaisesRegex(CryptoError, "does not match"):
            self.crypto.sign(mismatched, TRANSCRIPT)

    def test_non_profile_key_fields_are_rejected(self):
        data = base64.b64decode(self.key.public_key)
        self.assertEqual(len(data), 474)
        self.assertTrue(data.endswith(b"\x02\x03\x01\x00\x01"))
        salt = b"\xa2\x03\x02\x01\x30"
        self.assertIn(salt, data[:72])
        cases = {
            "salt-length": data.replace(salt, salt[:-1] + b"\x31", 1),
            "exponent": data[:-1] + b"\x07",
            "trailing-data": data + b"\x00",
        }
        for name, rejected in cases.items():
            with self.subTest(name=name):
                encoded = base64.b64encode(rejected).decode("ascii")
                self.assertFalse(self.crypto.validate_public_key(RESERVE, encoded))

    def test_valid_signature_with_a_different_salt_length_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="cryptogenesis-reserve-test-") as directory:
            path = Path(directory)
            private = path / "private.pem"
            descriptor = os.open(private, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(self.key.private_pem)
            message = path / "message"
            message.write_bytes(TRANSCRIPT)
            result = subprocess.run([
                self.crypto.binary, "pkeyutl", "-sign", "-rawin", "-inkey", str(private),
                "-in", str(message), "-digest", "sha384", "-pkeyopt", "rsa_padding_mode:pss",
                "-pkeyopt", "rsa_pss_saltlen:64", "-pkeyopt", "rsa_mgf1_md:sha384",
            ], check=True, capture_output=True, timeout=20)
        encoded = base64.b64encode(result.stdout).decode("ascii")
        self.assertFalse(self.crypto.verify(RESERVE, self.key.public_key, encoded, TRANSCRIPT))

    def test_openjdk_sunrsasign_interoperability_fixture(self):
        fixture_path = Path(__file__).with_name("vectors") / "rsa-pss-3072-sha384-sunrsasign.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        message = bytes.fromhex(fixture["message_hex"])
        self.assertTrue(self.crypto.verify(RESERVE, fixture["public_key"], fixture["signature"], message))
        self.assertFalse(self.crypto.verify(RESERVE, fixture["public_key"], fixture["signature"], message[:-1]))
