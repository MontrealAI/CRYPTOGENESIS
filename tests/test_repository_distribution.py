"""Fixture-only tests: no live signing, publication or production admission."""
from hashlib import sha256
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import codec
from qualification import production_release as legacy
from qualification import repository_distribution as profile
from tests.production_qualification_fixture import qualification_records


class RepositoryDistributionTests(unittest.TestCase):
    source = "a" * 40
    tree = "b" * 40

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.products = profile.expected_products(self.source)
        for name in self.products:
            (self.assets / name).write_bytes(("fixture: " + name).encode("ascii"))
        (self.assets / profile.RUNS).write_bytes(codec.canonical(qualification_records()))
        self.manifest = profile.build_manifest(self.assets, self.source, self.tree)
        self.seal()

    def seal(self):
        (self.assets / profile.MANIFEST).write_bytes(codec.canonical(self.manifest))
        self.pin = sha256((self.assets / profile.MANIFEST).read_bytes()).hexdigest()
        names = set(self.products) | {profile.MANIFEST, profile.RUNS}
        (self.assets / profile.SUMS).write_text("".join(
            f"{sha256((self.assets / name).read_bytes()).hexdigest()}  {name}\n" for name in sorted(names)),
            encoding="ascii")
        (self.assets / profile.PROOF).write_bytes(b"fixture attestation; not a real signature")

    def verify(self, **changes):
        args = {"directory": self.assets, "source": self.source, "tree": self.tree,
                "manifest_sha256": self.pin, **changes}
        return profile.verify_directory(**args)

    def test_local_scope_and_exact_workflow_pin(self):
        with patch.object(profile.D, "gh") as gh:
            receipt = self.verify()
        gh.assert_called_once_with("attestation", "verify", str(self.assets / profile.SUMS),
            "--bundle", str(self.assets / profile.PROOF), "--repo", profile.D.REPO,
            "--signer-workflow", profile.WORKFLOW, "--source-digest", self.source,
            "--source-ref", "refs/heads/release/" + legacy.TAG, "--deny-self-hosted-runners", timeout=120)
        self.assertTrue(receipt["attestation_verified"])
        self.assertFalse(receipt["immutable_release_verified"])
        self.assertFalse(receipt["financial_admission"])
        self.assertFalse(receipt["financial_activation"])

    def test_substitution_and_wrong_identity(self):
        for changes in ({"tree": "c" * 40}, {"manifest_sha256": "0" * 64}):
            with self.subTest(changes=changes), patch.object(profile.D, "gh") as gh:
                with self.assertRaises(ValueError):
                    self.verify(**changes)
                gh.assert_not_called()
        self.manifest["financial_activation"] = True
        self.seal()
        with self.assertRaisesRegex(ValueError, "scope"):
            self.verify()

    def test_payload_tampering_and_missing_browser(self):
        browser = self.assets / ("SOVEREIGN-WALLET-" + self.source[:12] + "-browser.html")
        original = browser.read_bytes()
        browser.write_bytes(b"X" * len(original))
        with self.assertRaisesRegex(ValueError, "signed inventory"):
            self.verify()
        browser.unlink()
        with self.assertRaisesRegex(ValueError, "unexpected, missing"):
            self.verify()
        browser.write_bytes(original)
        (self.assets / "acceptance-record.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "unexpected, missing"):
            self.verify()

    def test_incomplete_canonical_roster_even_with_updated_pin(self):
        runs = qualification_records()
        runs.pop(next(iter(runs)))
        raw = codec.canonical(runs)
        (self.assets / profile.RUNS).write_bytes(raw)
        self.manifest["qualification_sha256"] = sha256(raw).hexdigest()
        self.seal()
        with self.assertRaisesRegex(ValueError, "complete canonical job roster"):
            self.verify()

    def test_attestation_rejection_is_not_a_readback(self):
        with patch.object(profile.D, "gh", side_effect=CalledProcessError(1, "gh")):
            with self.assertRaises(CalledProcessError):
                self.verify()

    def test_legacy_financial_reader_does_not_admit_new_profile(self):
        with self.assertRaises((ValueError, OSError)):
            legacy.verify(self.assets, self.source, self.tree, "0" * 96, software_only=True)

    def test_no_published_receipt_without_immutable_release(self):
        dest = self.root / "published"
        with patch.object(legacy, "_official_release", return_value=None):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                profile.fetch_published(self.source, self.tree, self.pin, 42, dest)
        self.assertFalse(dest.exists())

    def public_inventory(self):
        entry = {"id": 42, "published_at": "2026-12-09T00:00:00Z", "tag_name": legacy.TAG,
                 "target_commitish": self.source, "name": legacy.TITLE, "draft": False,
                 "prerelease": False, "immutable": True}
        inventory = {path.name: {"size": path.stat().st_size, "id": number, "state": "uploaded",
                     "digest": "sha256:" + sha256(path.read_bytes()).hexdigest(), "download_count": 0}
                     for number, path in enumerate(sorted(self.assets.iterdir()), 1)}
        return entry, inventory

    def test_fresh_public_readback_and_no_promotion_of_changed_bytes(self):
        entry, inventory = self.public_inventory()
        later_inventory = {name: {**row, "download_count": 1} for name, row in inventory.items()}
        def download(path, asset):
            path.write_bytes((self.assets / path.name).read_bytes())
        dest = self.root / "published"
        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", side_effect=[inventory, later_inventory]), \
                patch.object(legacy, "_download_public_asset", side_effect=download), patch.object(profile.D, "gh"):
            receipt = profile.fetch_published(self.source, self.tree, self.pin, 42, dest)
        self.assertTrue(receipt["immutable_release_verified"])
        self.assertFalse(receipt["financial_admission"])
        self.assertEqual(receipt["id"], 42)
        dest = self.root / "changed"
        changed = {**inventory, profile.PROOF: {**inventory[profile.PROOF], "digest": "sha256:" + "0" * 64}}
        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", side_effect=[inventory, changed]), \
                patch.object(legacy, "_download_public_asset", side_effect=download), patch.object(profile.D, "gh"):
            with self.assertRaisesRegex(ValueError, "changed during readback"):
                profile.fetch_published(self.source, self.tree, self.pin, 42, dest)
        self.assertFalse(dest.exists())

    def test_retained_readback_checks_release_and_attestation_without_downloading(self):
        entry, inventory = self.public_inventory()
        original = {path.name: path.read_bytes() for path in self.assets.iterdir()}
        destination = self.root / "fresh"

        def download(path, asset):
            path.write_bytes(original[path.name])

        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", return_value=inventory) as public_inventory, \
                patch.object(legacy, "_download_public_asset", side_effect=download) as transfer, \
                patch.object(profile.D, "gh") as attestation:
            fresh = profile.fetch_published(self.source, self.tree, self.pin, 42, destination)
            transfer.reset_mock()
            attestation.reset_mock()
            public_inventory.reset_mock()
            retained = profile.reverify_published(self.source, self.tree, self.pin, 42, self.assets)
            public_inventory.assert_called_with(42)
            self.assertEqual(public_inventory.call_count, 2)
            attestation.assert_called_once()
            transfer.assert_not_called()
        self.assertEqual(retained, fresh)
        self.assertEqual({path.name: path.read_bytes() for path in self.assets.iterdir()}, original)

    def test_retained_readback_rejects_changed_local_or_public_evidence(self):
        entry, inventory = self.public_inventory()
        arguments = self.source, self.tree, self.pin, 42, self.assets
        proof = self.assets / profile.PROOF
        original = proof.read_bytes()
        later = {**inventory, profile.PROOF: {**inventory[profile.PROOF], "digest": "sha256:" + "0" * 64}}
        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", return_value=inventory), patch.object(profile.D, "gh"):
            proof.write_bytes(b"X" * len(original))
            with self.assertRaisesRegex(ValueError, "public byte inventory changed"):
                profile.reverify_published(*arguments)
            self.assertEqual(proof.read_bytes(), b"X" * len(original))
        proof.write_bytes(original)
        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", side_effect=[inventory, later]), patch.object(profile.D, "gh"):
            with self.assertRaisesRegex(ValueError, "changed during readback"):
                profile.reverify_published(*arguments)
        with patch.object(legacy, "_official_release", return_value=entry), \
                patch.object(legacy, "_public_inventory", return_value=inventory), \
                patch.object(profile.D, "gh", side_effect=CalledProcessError(1, "gh")):
            with self.assertRaises(CalledProcessError):
                profile.reverify_published(*arguments)
        with patch.object(legacy, "_official_release", return_value=None):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                profile.reverify_published(*arguments)
