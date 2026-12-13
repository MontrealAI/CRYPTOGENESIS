"""Verify macOS bundle identity against source and embedded wheel metadata."""
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from qualification.installed_macos_wallet import verify
from qualification.wallet_package import WALLET_GUIDES, build_macos


class WalletPackageIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "deploy").mkdir()
        (self.root / "docs").mkdir()
        guides = self.root / "deploy/wallet-guides"
        guides.mkdir()
        for lang in ("EN", "FR"):
            name = f"WALLET-{lang}.md"
            (guides / name).write_bytes((Path(__file__).parents[1] / "deploy/wallet-guides" / name).read_bytes())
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

    def assert_bundle_version(self, version, compression):
        self.source(version)
        wheel = self.wheel(version)
        first = self.package(wheel, "first")
        second = self.package(wheel, "second")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with ZipFile(first) as archive:
            self.assertEqual({entry.compress_type for entry in archive.infolist()}, {compression})
            prefix = "SOVEREIGN Wallet.app/Contents/"
            plist = plistlib.loads(archive.read(prefix + "Info.plist"))
            self.assertEqual(plist["CFBundleShortVersionString"], version)
            self.assertEqual(plist["CFBundleVersion"], version)
            self.assertEqual(plist["SovereignSourceCommit"], "a" * 40)
            self.assertIn(f"Version: {version}\n".encode(), archive.read(
                prefix + f"Resources/runtime/cryptogenesis_omega-{version}.dist-info/METADATA"))

    def test_legacy_bundle_identity_and_reproducibility(self):
        self.assert_bundle_version("0.1.0", ZIP_DEFLATED)

    def test_successor_bundle_identity_and_reproducibility(self):
        self.assert_bundle_version("1.1.0", ZIP_STORED)

    @patch("qualification.installed_macos_wallet.machine", return_value="x86_64")
    @patch("qualification.installed_macos_wallet.system", return_value="Darwin")
    def test_installed_successor_identity_and_refusal(self, operating_system, _architecture):
        self.source("1.1.0")
        wheel = self.wheel("1.1.0")
        archive = self.package(wheel)
        with ZipFile(archive) as bundle:
            bundle.extractall(self.root)
        installed = self.root / "SOVEREIGN Wallet.app"
        receipts = {"source": "a" * 40, "tree": "b" * 40, "architecture": "x86_64"}
        receipt = verify(self.root, wheel, archive, installed, **receipts)
        self.assertEqual(receipt["tree"], receipts["tree"])
        self.assertEqual(receipt["package_version"], "1.1.0")
        self.assertEqual(receipt["bundle_version"], receipt["package_version"])
        with self.assertRaisesRegex(ValueError, "different architecture"):
            verify(self.root, wheel, archive, installed, **dict(receipts, architecture="arm64"))
        with self.assertRaisesRegex(ValueError, "source differs"):
            verify(self.root, wheel, archive, installed, **dict(receipts, source="c" * 40))
        metadata = installed / "Contents/Resources/runtime/cryptogenesis_omega-1.1.0.dist-info/METADATA"
        metadata.write_text("Name: cryptogenesis-omega\nVersion: 0.1.0\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "metadata differs"):
            verify(self.root, wheel, archive, installed, **receipts)
        operating_system.return_value = "Linux"
        with self.assertRaisesRegex(ValueError, "requires a macOS host"):
            verify(self.root, wheel, archive, installed, **receipts)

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

    def test_v333_bundle_identity_and_reproducibility(self):
        self.assert_bundle_version("3.3.3", ZIP_STORED)

    def test_v333_installed_identity_both_architectures_and_plist_refusals(self):
        self.source("3.3.3")
        wheel = self.wheel("3.3.3")
        archive = self.package(wheel)
        with ZipFile(archive) as bundle:
            bundle.extractall(self.root)
        installed = self.root / "SOVEREIGN Wallet.app"
        plist_path = installed / "Contents/Info.plist"
        original_plist = plist_path.read_bytes()
        for architecture in ("x86_64", "arm64"):
            with (self.subTest(architecture=architecture),
                  patch("qualification.installed_macos_wallet.machine", return_value=architecture),
                  patch("qualification.installed_macos_wallet.system", return_value="Darwin")):
                pins = {"source": "a" * 40, "tree": "b" * 40, "architecture": architecture}
                receipt = verify(self.root, wheel, archive, installed, **pins)
                self.assertEqual(receipt["package_version"], "3.3.3")
                self.assertEqual(receipt["bundle_version"], "3.3.3")
                for key in ("CFBundleShortVersionString", "CFBundleVersion"):
                    with self.subTest(field=key):
                        value = plistlib.loads(original_plist)
                        value[key] = "1.1.0"
                        plist_path.write_bytes(plistlib.dumps(value))
                        try:
                            with self.assertRaisesRegex(ValueError, "bundle version differs"):
                                verify(self.root, wheel, archive, installed, **pins)
                        finally:
                            plist_path.write_bytes(original_plist)

    def test_v333_rejects_relabelled_previous_wheel(self):
        self.source("3.3.3")
        with self.assertRaises(ValueError):
            self.package(self.wheel("1.1.0"))
        with self.assertRaises(ValueError):
            self.package(self.wheel("3.3.3", "1.1.0"))

    def test_v333_tracks_bilingual_offline_guides_and_refuses_legacy_instructions(self):
        self.source("3.3.3")
        wheel = self.wheel("3.3.3")
        with ZipFile(self.package(wheel)) as bundle:
            for lang in ("EN", "FR"):
                name = f"WALLET-{lang}.md"
                data = bundle.read(name)
                self.assertEqual(data, (self.root / "deploy/wallet-guides" / name).read_bytes())
                for expected in (b"3.3.3", b"SHA-256", b"TEST", b"./install-wallet", b"Install-Wallet.cmd",
                                 b"SovereignSourceCommit", b"install.json"):
                    self.assertIn(expected, data)
                self.assertNotIn(b"GENESIS-PARTICIPATION-", data)
                self.assertNotIn(b"v1.0.0", data)
        for lang in ("EN", "FR"):
            path = self.root / "deploy/wallet-guides" / f"WALLET-{lang}.md"
            good = path.read_bytes()
            for wrong in (b"", b"# Wallet 1.0.0", good + b"Install v1.0.0"):
                path.write_bytes(wrong)
                with self.assertRaisesRegex(ValueError, "wrong distribution"):
                    self.package(wheel)
            path.write_bytes(good)
