import base64
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from cryptogenesis import codec, crypto


def encode(raw):
    return base64.b64encode(raw).decode("ascii")


class CanonicalEncodingTests(unittest.TestCase):
    def test_object_order_and_signature_domains(self):
        value = {"é": "Québec", "a": [0, True, None, 7]}
        expected = '{"a":[0,true,null,7],"é":"Québec"}'.encode()
        self.assertEqual(codec.canonical(value), expected)
        self.assertEqual(codec.loads(expected), value)
        self.assertEqual(codec.digest(value), hashlib.sha256(expected).hexdigest())
        self.assertNotEqual(codec.message("transfer", value), codec.message("vote", value))
        with self.assertRaises(ValueError):
            codec.message("transfer\0vote", value)

    def test_ambiguous_or_unsupported_values_are_rejected(self):
        for raw in (
            br'{"a":1,"\u0061":2}', b'{"a":1.0}', b'{"a":1e0}', b'{"a":NaN}',
            b'{"a":9007199254740992}', b'{"a":-0}', br'"\ud800"', b'"\xff"',
            b'{} []',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                codec.loads(raw)
        for value in ({1: "numeric key"}, ("tuple",), "\udc00", 2**53):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                codec.canonical(value)


class SignatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public, cls.private = crypto.generate()
        cls.message = codec.message("transfer", {"account": "alice", "amount": 7})
        cls.signatures = crypto.sign(cls.private, cls.message, crypto.ALGORITHMS)

    def test_threshold_and_registry(self):
        self.assertTrue(crypto.validate_public_keys(self.public))
        self.assertTrue(crypto.verify(self.public, self.message, self.signatures, threshold=3))
        for name in crypto.ALGORITHMS:
            with self.subTest(algorithm=name):
                singleton = {name: self.signatures[name]}
                survivor_ids = tuple(alg for alg in crypto.ALGORITHMS if alg != name)
                survivors = {alg: self.signatures[alg] for alg in survivor_ids}
                self.assertTrue(crypto.verify(self.public, self.message, singleton, (name,), 1))
                self.assertFalse(crypto.verify(self.public, self.message, singleton))
                self.assertTrue(crypto.verify(self.public, self.message, survivors, survivor_ids))
                self.assertFalse(crypto.verify(self.public, self.message, self.signatures, survivor_ids))

    def test_malformed_signatures_and_key_substitutions_fail(self):
        signatures = dict(self.signatures)
        raw = base64.b64decode(signatures["ed25519"])
        signatures["ed25519"] = encode(bytes([raw[0] ^ 1]) + raw[1:])
        self.assertFalse(crypto.verify(self.public, self.message, signatures))
        signatures["ed25519"] = self.signatures["ed25519"] + "\n"
        self.assertFalse(crypto.verify(self.public, self.message, signatures))
        public = self.public | {"ed25519": self.public["ml-dsa-44"]}
        self.assertFalse(crypto.validate_public_keys(public))
        self.assertFalse(crypto.verify(public, self.message, self.signatures))
        keys = self.private | {"ed25519": self.private["ml-dsa-44"]}
        with self.assertRaises(ValueError):
            crypto.sign(keys, self.message, ("ed25519",))
        self.assertFalse(crypto.verify(self.public, self.message + b"!", self.signatures))

    def test_rfc_8032_ed25519_known_answer(self):
        # RFC 8032 section 7.1, TEST 2. The bytes are public test data.
        name = "ed25519"
        key = bytes.fromhex("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
        sig = bytes.fromhex(
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
            "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
        )
        public = {name: encode(crypto.REGISTRY[name].public_prefix + key)}
        self.assertTrue(crypto.verify(public, b"r", {name: encode(sig)}, (name,), 1))
        self.assertFalse(crypto.verify(public, b"s", {name: encode(sig)}, (name,), 1))

    def test_ed25519_public_key_enrollment_rejects_invalid_points(self):
        name = "ed25519"
        prefix = crypto.REGISTRY[name].public_prefix
        for point in (bytes(32), b"\x01" + bytes(31), b"\xff" * 32):
            with self.subTest(point=point.hex()):
                public = {name: encode(prefix + point)}
                self.assertFalse(crypto.validate_public_keys(public, (name,)))

    def test_nist_acvp_post_quantum_provider_known_answers(self):
        fixture = Path(__file__).with_name("vectors") / "nist-acvp-signature.json"
        for row in json.loads(fixture.read_text(encoding="utf-8")):
            name = row["algorithm"]
            with self.subTest(algorithm=name, case=row["tcId"]), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                raw_key = crypto.REGISTRY[name].public_prefix + bytes.fromhex(row["pk"])
                raw_message = bytes.fromhex(row["message"])
                raw_signature = bytes.fromhex(row["signature"])
                (root / "public").write_bytes(raw_key)
                (root / "message").write_bytes(raw_message)
                (root / "signature").write_bytes(raw_signature)
                # NIST's selected vectors use nonempty contexts. The provider is
                # exercised directly here. GENESIS binds domains inside its messages.
                command = [
                    "openssl", "pkeyutl", "-provider", "default", "-verify", "-rawin",
                    "-pubin", "-keyform", "DER", "-inkey", str(root / "public"),
                    "-in", str(root / "message"), "-sigfile", str(root / "signature"),
                    "-pkeyopt", "hexcontext-string:" + row["context"],
                ]
                result = subprocess.run(command, capture_output=True, timeout=20, check=False)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertFalse(crypto.verify(
                    {name: encode(raw_key)}, raw_message, {name: encode(raw_signature)}, (name,), 1,
                ))
