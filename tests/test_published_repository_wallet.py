from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec
from qualification import production_release as legacy, published_repository_consumer as consumer
from qualification import repository_distribution as distribution
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


class PublishedRepositoryConsumerTests(TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory())) / "consumer"
        self.source = "a" * 40
        self.tree = "b" * 40
        self.products = distribution.expected_products(self.source)
        self.names = self.products.keys() | distribution.CONTROLS
        manifest = {"files": {name: {"bytes": len(name), "sha256": sha256(name.encode()).hexdigest()}
                              for name in self.products}}
        self.raw_manifest = codec.canonical(manifest)
        self.manifest_sha256 = sha256(self.raw_manifest).hexdigest()
        self.enterContext(patch.object(consumer.platform, "system", return_value="Linux"))
        self.enterContext(patch.object(consumer.platform, "machine", return_value="x86_64"))

    def download(self, *, tamper=False, target="linux-amd64", **overrides):
        record = {**legacy._identity(self.source, self.tree), "schema": distribution.RECEIPT,
                  "scope": "software-distribution-only", "id": 42, "asset_count": len(self.names),
                  "manifest_sha256": self.manifest_sha256, "attestation_verified": True,
                  "immutable_release_verified": True, "financial_admission": False, "financial_activation": False}

        def fetch(source, tree, pin, identifier, assets, *, identity):
            self.assertEqual((source, tree, pin, identifier), (self.source, self.tree, self.manifest_sha256, 42))
            self.assertEqual(identity, LEGACY_IDENTITY)
            assets.mkdir()
            for name in self.names:
                (assets / name).write_bytes(name.encode())
            (assets / distribution.MANIFEST).write_bytes(self.raw_manifest)
            if tamper:
                (assets / distribution.D.WHEEL).write_bytes(b"x" * len(distribution.D.WHEEL))
            return {**record, **overrides}

        downloader, method = ((consumer, "_fetch_windows") if target == "windows-x64"
                              else (distribution, "fetch_published"))
        with patch.object(downloader, method, side_effect=fetch):
            return consumer.fetch(self.work, self.source, self.tree, self.manifest_sha256, 42, target)

    def test_windows_receipt_verification_without_posix_open_flags(self):
        with patch.object(consumer.platform, "system", return_value="Windows"), \
             patch.object(consumer.platform, "machine", return_value="AMD64"), \
             patch.object(consumer, "os", SimpleNamespace()):
            pin = self.download(target="windows-x64")
            verified = consumer._verified_inputs(self.work, pin)
            self.assertEqual(verified["target"], "windows-x64")
            self.assertEqual(set(verified["files"]), self.names)
            (self.work / "public-fetch.json").write_bytes(b" " * (codec.MAX_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "consumer control size"):
                consumer._verified_inputs(self.work, pin)

    def test_download_receipt_is_bound_to_exact_bytes_before_installation(self):
        pin = self.download()
        self.assertEqual(len(consumer._verified_inputs(self.work, pin)["files"]), len(self.names))
        asset = self.work / "assets" / distribution.D.WHEEL
        asset.write_bytes(b"x" * asset.stat().st_size)
        with patch.object(consumer, "install") as install, self.assertRaisesRegex(ValueError, "bytes changed"):
            consumer.exercise(self.work, pin)
        install.assert_not_called()

    def test_staged_or_substituted_readbacks_cannot_run_as_public_consumption(self):
        pin = self.download(immutable_release_verified=False)
        with patch.object(consumer, "install") as install:
            with self.assertRaisesRegex(ValueError, "receipt differs"):
                consumer.exercise(self.work, "c" * 64)
            with self.assertRaisesRegex(ValueError, "authenticated immutable"):
                consumer.exercise(self.work, pin)
        install.assert_not_called()

    def test_missing_stable_release_leaves_no_success_receipt(self):
        with patch.object(distribution, "fetch_published", side_effect=ValueError("unavailable")):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                consumer.fetch(self.work, self.source, self.tree, self.manifest_sha256, 42, "linux-amd64")
        self.assertFalse((self.work / "public-fetch.json").exists())

    def test_linux_browser_recovery_requires_an_explicit_memory_provider(self):
        pin = self.download()
        with patch.object(consumer, "install") as install:
            with self.assertRaisesRegex(ValueError, "in-memory OpenSSL library"):
                consumer.exercise(self.work, pin)
        install.assert_not_called()

    def test_wrong_runner_architecture_is_refused_before_download(self):
        with patch.object(distribution, "fetch_published") as fetch:
            with self.assertRaisesRegex(ValueError, "runner architecture"):
                consumer.fetch(self.work, self.source, self.tree, self.manifest_sha256, 42, "macos-arm64")
        fetch.assert_not_called()

    def test_changed_payload_cannot_produce_a_download_receipt(self):
        with self.assertRaisesRegex(ValueError, "payload changed after verification"):
            self.download(tamper=True)
        self.assertFalse((self.work / "public-fetch.json").exists())

    def test_download_and_install_refuse_a_substituted_tag(self):
        successor = RepositoryReleaseIdentity("sovereign-v8.17.23")
        with self.assertRaisesRegex(ValueError, "independently selected software release"):
            self.download(tag=successor.tag)
        self.assertFalse((self.work / "public-fetch.json").exists())

    def test_repeated_readback_needs_the_same_independent_tag(self):
        pin = self.download()
        with patch.object(consumer, "install") as install:
            successor = RepositoryReleaseIdentity("sovereign-v8.17.23")
            with self.assertRaisesRegex(ValueError, "authenticated immutable"):
                consumer.exercise(self.work, pin, identity=successor)
        install.assert_not_called()
