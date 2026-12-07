"""Qualification of the software-only production publication boundary."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import codec, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification import production_release as production
from tests.test_release_id import ReleaseAPI


class ProductionPublicationTests(unittest.TestCase):
    source = "a" * 40
    tree = "b" * 40

    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {f"release-{n}": wallet.new_keys(cls.crypto, PQ_ONLY_ALGORITHMS) for n in range(4)}
        cls.policy = {"schema": production.POLICY, "threshold": 3,
                      "signers": {name: {suite: key.public_key for suite, key in keys.items()}
                                  for name, keys in cls.keys.items()}}
        cls.pin = production.policy_pin(cls.policy)

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.runs = {name: {"id": i} for i, name in enumerate(production.delivery.JOBS, 1)}
        self.identity = {"repository": production.delivery.REPO, "tag": production.TAG,
                         "source": self.source, "tree": self.tree}
        files = {}
        for product in production.REQUIRED_PRODUCTS:
            name = f"{product}.bin"
            content = f"disposable {product} fixture".encode("ascii")
            (self.assets / name).write_bytes(content)
            files[name] = {"product": product, "bytes": len(content), "sha256": sha256(content).hexdigest()}
        self.write("release-manifest.json", {**self.identity, "schema": production.MANIFEST, "files": files})
        self.write("acceptance-record.json", {**self.identity, "schema": production.ACCEPTANCE,
                                              "evidence": {name: codec.digest("fixture", name)
                                                           for name in production.REVIEW_EVIDENCE}})
        self.write("qualified-main-runs.json", self.runs)
        self.write("publication-policy.json", self.policy)
        self.statement = {**self.identity, "schema": production.APPROVAL, "purpose": "software-publication",
                          "manifest_sha256": self.digest("release-manifest.json"),
                          "acceptance_sha256": self.digest("acceptance-record.json"),
                          "main_qualification_sha256": self.digest("qualified-main-runs.json"),
                          "issued_at": 20, "valid_until": 30}
        self.approve(self.statement)

    def write(self, name, value):
        (self.assets / name).write_bytes(codec.canonical(value))

    def digest(self, name):
        return sha256((self.assets / name).read_bytes()).hexdigest()

    def approve(self, statement, *, authorities=3):
        transcript = production.signing_message(statement)
        signatures = {name: wallet.sign_message(self.crypto, self.keys[name], transcript)
                      for name in tuple(self.keys)[:authorities]}
        self.write("publication-approval.json", {"statement": statement, "signatures": signatures})

    def verify(self, *, pin=None, runs=None):
        return production.verify(self.assets, self.source, self.tree, pin or self.pin,
                                 expected_runs=self.runs if runs is None else runs, backend=self.crypto)

    def test_pinned_publication_quorum_and_exact_bytes(self):
        self.assertEqual(self.verify(), (20, 30))
        with self.assertRaisesRegex(ValueError, "enrolled pin"):
            self.verify(pin=codec.digest("unrelated", {}))
        with self.assertRaisesRegex(ValueError, "canonical main"):
            self.verify(runs=self.runs | {"other": {"id": 99}})
        (self.assets / "wallet.bin").write_bytes(b"x" * (self.assets / "wallet.bin").stat().st_size)
        with self.assertRaisesRegex(ValueError, "signed inventory"):
            self.verify()

    def test_approval_scope_and_quorum_are_independent_of_staging(self):
        self.approve({**self.statement, "purpose": "financial-activation"})
        with self.assertRaisesRegex(ValueError, "exact software"):
            self.verify()
        self.approve(self.statement, authorities=2)
        with self.assertRaisesRegex(ValueError, "enrolled release quorum"):
            self.verify()
        self.approve(self.statement)
        (self.assets / "extra.bin").write_bytes(b"not enrolled")
        with self.assertRaisesRegex(ValueError, "release files"):
            self.verify()

    def test_expiry_and_current_main_gate_precede_promotion(self):
        def receive(artifact_id, artifact_digest, source, output):
            output.mkdir()
            for file in self.assets.iterdir():
                (output / file.name).write_bytes(file.read_bytes())

        with patch.dict("os.environ", {"GITHUB_EVENT_NAME": "workflow_dispatch"}), \
                patch.object(production.delivery, "canonical_release_source", return_value=self.source), \
                patch.object(production.delivery, "git", return_value=self.tree), \
                patch.object(production.delivery, "gate", return_value=self.runs), \
                patch.object(production, "_receive", side_effect=receive), \
                patch.object(production, "time", return_value=30) as clock, \
                patch.object(production.delivery, "publish_verified_files") as publish:
            with self.assertRaisesRegex(ValueError, "validity window"):
                production.publish(45, "c" * 64, self.source, self.pin, None)
            publish.assert_not_called()
            clock.return_value = 25
            production.publish(45, "c" * 64, self.source, self.pin, None)
            kwargs = publish.call_args.kwargs
            self.assertEqual(kwargs["tag"], production.TAG)
            self.assertFalse(kwargs["prerelease"])
            self.assertEqual(kwargs["recheck_source"](), self.source)
            clock.return_value = 30
            with self.assertRaisesRegex(ValueError, "expired"):
                kwargs["recheck_source"]()

    def test_staging_refuses_other_source_or_unapproved_paths(self):
        archive = self.root / "payload.zip"
        with ZipFile(archive, "w") as package:
            for file in self.assets.iterdir():
                package.write(file, file.name)
            package.writestr("other/file", b"unexpected path")
        content = archive.read_bytes()
        digest = sha256(content).hexdigest()
        common = {"full_name": production.delivery.REPO}
        info = {"id": 45, "name": production.ARTIFACT, "expired": False, "digest": "sha256:" + digest,
                "size_in_bytes": len(content), "workflow_run": {"id": 8, "head_sha": self.source}}
        run = {"id": 8, "head_sha": self.source, "status": "completed", "conclusion": "success",
               "head_repository": common, "repository": common}
        output = self.root / "received"
        with patch.object(production.delivery, "api", side_effect=[info, run]), \
                patch.object(production.delivery, "gh", side_effect=lambda *args, stdout: stdout.write(content)):
            with self.assertRaisesRegex(ValueError, "archive inventory"):
                production._receive(45, digest, self.source, output)
        self.assertFalse(output.exists())
        with patch.object(production.delivery, "api", side_effect=[info, run | {"head_sha": self.tree}]), \
                patch.object(production.delivery, "gh") as download:
            with self.assertRaisesRegex(ValueError, "exact-source"):
                production._receive(45, digest, self.source, output)
            download.assert_not_called()

    def test_stable_release_readback_and_idempotent_retry(self):
        server = ReleaseAPI(self.source)
        server.tag = production.TAG
        kwargs = {"tag": production.TAG, "title": production.TITLE, "notes": "Software publication",
                  "prerelease": False, "recheck_source": lambda: self.source}
        files = {file.name: file for file in self.assets.iterdir()}
        with patch.object(production.delivery, "api", server), \
                patch.object(production.delivery, "upload_asset", server.upload), \
                patch.object(production.delivery, "require_immutable_releases"):
            first = production.delivery.publish_verified_files(files, self.source, None, **kwargs)
            self.assertFalse(first["prerelease"])
            self.assertTrue(first["immutable"])
            second = production.delivery.publish_verified_files(files, self.source, first["id"], **kwargs)
            self.assertEqual(first, second)
            self.assertEqual(server.calls.count(("releases", "POST")), 1)


if __name__ == "__main__":
    unittest.main()
