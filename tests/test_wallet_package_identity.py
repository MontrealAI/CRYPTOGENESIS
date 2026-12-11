"""Verify macOS bundle identity against source and embedded wheel metadata."""
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from qualification.wallet_package import WALLET_GUIDES, build_macos


class WalletPackageIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "deploy").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "deploy/wallet-macos-launcher.sh").write_bytes(b"#!/bin/sh\nexit 0\n")
        for name in WALLET_GUIDES:
            (self.root / "docs" / name).write_text("fixture\n", encoding="utf-8")

    def source(self, version, name="cryptogenesis-omega"):
        (self.root / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "{version}"\n', encoding="utf-8")

    def wheel(self, filename_version, metadata_version=None, *, duplicate=False):
        version = filename_version if metadata_version is None else metadata_version
        wheel = self.root / f"cryptogenesis_omega-{filename_version}-py3-none-any.whl"
        with ZipFile(wheel, "w") as archive:
            archive.writestr(f"cryptogenesis_omega-{filename_version}.dist-info/METADATA",
                             f"Metadata-Version: 2.4\nName: cryptogenesis-omega\nVersion: {version}\n\n")
            archive.writestr("cryptogenesis/__init__.py", "")
            if duplicate:
                archive.writestr("other.dist-info/METADATA", "Name: other\nVersion: 1.1.0\n")
        return wheel

    def package(self, wheel, output="out"):
        return build_macos(self.root, wheel, "a" * 40, 1, self.root / output)

    def assert_bundle_version(self, version):
        self.source(version)
        wheel = self.wheel(version)
        first = self.package(wheel, "first")
        second = self.package(wheel, "second")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with ZipFile(first) as archive:
            prefix = "SOVEREIGN Wallet.app/Contents/"
            plist = plistlib.loads(archive.read(prefix + "Info.plist"))
            self.assertEqual(plist["CFBundleShortVersionString"], version)
            self.assertEqual(plist["CFBundleVersion"], version)
            self.assertEqual(plist["SovereignSourceCommit"], "a" * 40)
            self.assertIn(f"Version: {version}\n".encode(), archive.read(
                prefix + f"Resources/runtime/cryptogenesis_omega-{version}.dist-info/METADATA"))

    def test_legacy_bundle_identity_and_reproducibility(self):
        self.assert_bundle_version("0.1.0")

    def test_successor_bundle_identity_and_reproducibility(self):
        self.assert_bundle_version("1.1.0")

    def test_wrong_filename_refused(self):
        self.source("1.1.0")
        with self.assertRaises(ValueError):
            self.package(self.wheel("0.1.0"))

    def test_wrong_embedded_version_refused(self):
        self.source("1.1.0")
        with self.assertRaises(ValueError):
            self.package(self.wheel("1.1.0", "0.1.0"))

    def test_duplicate_metadata_refused(self):
        self.source("1.1.0")
        with self.assertRaises(ValueError):
            self.package(self.wheel("1.1.0", duplicate=True))

    def test_wrong_source_name_refused(self):
        self.source("1.1.0", "other")
        with self.assertRaises(ValueError):
            self.package(self.wheel("1.1.0"))

    def test_legacy_tag_cannot_imply_new_package_version(self):
        self.source("1.0.0")
        with self.assertRaises(ValueError):
            self.package(self.wheel("1.0.0"))
