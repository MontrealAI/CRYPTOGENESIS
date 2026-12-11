"""Use disposable native keys to check the successor publication boundary."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import codec, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification import production_release as release, repository_release_quorum as quorum
from qualification.repository_release_identity import RepositoryReleaseIdentity


class RepositoryReleaseQuorumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = OpenSSLCrypto()
        cls.keys = {f"authority-{number}": wallet.new_keys(cls.backend, PQ_ONLY_ALGORITHMS) for number in range(3)}
        cls.policy = {
            "schema": release.POLICY,
            "threshold": 3,
            "signers": {
                name: {suite: key.public_key for suite, key in keys.items()}
                for name, keys in cls.keys.items()
            },
        }
        cls.pin = release.policy_pin(cls.policy)

    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        (directory / quorum.MANIFEST).write_bytes(b"fixture manifest")
        (directory / quorum.SUMS).write_bytes(b"fixture checksums")
        self.statement = quorum.expected(directory, "a" * 40, "b" * 40, sha256(b"fixture manifest").hexdigest(),
                                         identity=RepositoryReleaseIdentity("sovereign-v1.1.0"))

    def signed(self, *, threshold=3, **changes):
        approved = {**self.statement, "issued_at": 20, "valid_until": 30, **changes}
        transcript = release.signing_message(approved)
        signatures = {
            name: wallet.sign_message(self.backend, self.keys[name], transcript)
            for name in list(self.keys)[:threshold]
        }
        return codec.canonical({"policy": self.policy, "approval": {"statement": approved, "signatures": signatures}})

    def test_enrolled_quorum_binds_exact_software_and_expires(self):
        raw = self.signed()
        with patch.object(release, "time", return_value=25):
            window, receipt = quorum.verify(raw, self.statement, self.pin, backend=self.backend)
        self.assertEqual(window, (20, 30))
        self.assertEqual(receipt["approval_sha256"], sha256(raw).hexdigest())
        self.assertFalse(receipt["financial_activation"])
        with patch.object(release, "time", return_value=30), self.assertRaisesRegex(ValueError, "validity window"):
            quorum.verify(raw, self.statement, self.pin, backend=self.backend)

    def test_wrong_inventory_scope_and_incomplete_quorum_are_refused(self):
        for changes, error in (
            ({"checksums_sha256": "c" * 64}, "exact software"),
            ({"tree": "c" * 40}, "exact software"),
            ({"purpose": "financial-activation"}, "exact software"),
            ({"threshold": 2}, "enrolled release quorum"),
        ):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, error):
                quorum.verify(self.signed(**changes), self.statement, self.pin, backend=self.backend)


if __name__ == "__main__":
    unittest.main()
