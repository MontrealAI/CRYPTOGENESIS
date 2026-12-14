"""Fixture-only tests: no live signing, publication or production admission."""
from hashlib import sha256
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import codec
from qualification import production_release as legacy
from qualification import production_candidate as candidate
from qualification import repository_distribution as profile
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity, SUCCESSOR_TITLE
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
        def download(path, asset, *, identity):
            self.assertEqual(identity, LEGACY_IDENTITY)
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

        def download(path, asset, *, identity):
            self.assertEqual(identity, LEGACY_IDENTITY)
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

    def successor_bundle(self):
        identity = RepositoryReleaseIdentity("sovereign-v8.17.23")
        (self.assets / LEGACY_IDENTITY.wheel).rename(self.assets / identity.wheel)
        self.products = profile.expected_products(self.source, identity=identity)
        self.write_wheel(identity, identity.package_version)
        runs = {key: index for index, key in enumerate(profile.successor.REQUIRED, 1)}
        head, base = "e" * 40, profile.successor.BASE
        archive = f"SOVEREIGN-WALLET-{self.source[:12]}-macos.zip"
        installed = {
            "schema": "sovereign.wallet.macos-installed-identity.v1", "source_commit": self.source,
            "tree": self.tree, "archive": archive, "archive_sha256": profile.D.checksum(self.assets / archive),
            "wheel": identity.wheel, "wheel_sha256": profile.D.checksum(self.assets / identity.wheel),
            "package_version": identity.package_version, "bundle_short_version": identity.package_version,
            "bundle_version": identity.package_version,
        }
        comparison = {
            "schema": "sovereign.frozen-specification-review.v1",
            "canonical_pre_integration": {"commit": profile.successor.FROZEN_SOURCE},
            "base": base, "head": head, "zero_drift": True, "tracked_specification_zero_drift": True,
            "canonical_drift": [], "independent_baseline_accepted": False, "independent_review_accepted": False,
            "merge_authorized": False, "publication_authorized": False, "financial_activation": False,
            "prospective_merge": {"commit": self.source, "tree": self.tree, "parents": [base, head]},
            "rendered_site": {"zero_drift": True, "changes": [], "baseline_files": 100, "candidate_files": 100,
                              "baseline_sha256": profile.successor.SITE, "candidate_sha256": profile.successor.SITE},
        }
        core = {"origins": {"base": base, "head": head}}
        self.enterContext(patch.object(profile.successor, "verify", side_effect=self.check_core_evidence))
        (self.assets / profile.EVIDENCE).write_bytes(codec.canonical({
            **identity.manifest_identity(self.source, self.tree), "schema": "sovereign.repository-producers.v1",
            "supplemental_qualification": core,
            "installed_macos_arm64": {"installed_identity": {**installed, "architecture": "arm64"}},
            "successor_qualification": {"schema": "sovereign.successor-qualification.v1", "source": self.source,
                "tree": self.tree, "pull_request": profile.successor.DOCKET_PR, "runs": runs,
                "installed_wheel_sha256": installed["wheel_sha256"],
                "canonical_frozen": {"run": {"id": runs[profile.successor.CANONICAL_SPEC]}, "artifacts": [{"id": 21}],
                                     "comparison": comparison},
                "intel_wallet": {"run": {"id": runs[profile.successor.INTEL_KEY]}, "artifacts": [{"id": 22}],
                                 "installed_identity": {**installed, "architecture": "x86_64"}}},
        }))
        for name in profile.CONTROLS - {profile.RUNS}:
            (self.assets / name).unlink()
        (self.assets / profile.RUNS).write_bytes(codec.canonical(qualification_records(successor=True)))
        self.manifest = profile.build_manifest(self.assets, self.source, self.tree, identity=identity)
        self.seal()
        return identity

    def check_core_evidence(self, core, source, tree):
        self.assertEqual((source, tree), (self.source, self.tree))
        if core["origins"]["base"] != profile.successor.BASE:
            raise ValueError("supplemental qualification origin differs")

    def write_wheel(self, identity, version):
        with ZipFile(self.assets / identity.wheel, "w") as archive:
            archive.writestr(identity.dist_info + "/METADATA",
                             f"Name: cryptogenesis-omega\nVersion: {version}\n")

    def test_canonical_numeric_release_identity_preserves_the_legacy_mapping(self):
        for invalid in ("sovereign-v0.99.99", "sovereign-v1.00.1", "sovereign-v1.0.1-rc.1",
                        "SOVEREIGN-v1.0.1", "sovereign-v1.0.1/foreign", "sovereign-vΩ.∞"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                RepositoryReleaseIdentity(invalid)
        self.assertEqual(RepositoryReleaseIdentity("sovereign-v1.0.10").package_version, "1.0.10")
        self.assertEqual(LEGACY_IDENTITY.wheel, profile.D.WHEEL)
        self.assertEqual(LEGACY_IDENTITY.title, legacy.TITLE)
        self.assertEqual(LEGACY_IDENTITY.manifest_identity(self.source, self.tree),
                         legacy._identity(self.source, self.tree))

    def test_manifest_and_attestation_bind_exact_successor_tag_and_package(self):
        with patch.object(profile.D, "gh") as gh:
            successor = RepositoryReleaseIdentity("sovereign-v8.17.23")
            with self.assertRaisesRegex(ValueError, "unexpected, missing"):
                self.verify(identity=successor)
            gh.assert_not_called()
            self.assertEqual(self.successor_bundle(), successor)
            receipt = self.verify(identity=successor)
            self.assertEqual(receipt["tag"], successor.tag)
            self.assertEqual(receipt.keys(), {
                "repository", "tag", "source", "tree", "schema", "manifest_sha256", "scope",
                "asset_count", "attestation_verified", "immutable_release_verified",
                "financial_admission", "financial_activation",
            })
            self.assertEqual(bytes.fromhex(self.manifest["title_utf8"]).decode("utf-8"), SUCCESSOR_TITLE)
            self.assertEqual(self.manifest["package_version"], successor.package_version)
            self.assertIn("refs/heads/" + successor.branch, gh.call_args.args)
            gh.reset_mock()
            for wrong in (LEGACY_IDENTITY, RepositoryReleaseIdentity("sovereign-v8.17.24")):
                with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "unexpected, missing"):
                    self.verify(identity=wrong)
            gh.assert_not_called()
            self.manifest["title_utf8"] = legacy.TITLE.encode("utf-8").hex()
            self.seal()
            with self.assertRaisesRegex(ValueError, "identity or scope"):
                self.verify(identity=successor)

    def test_successor_evidence_must_bind_the_expected_runs_and_tree(self):
        identity = self.successor_bundle()
        path = self.assets / profile.EVIDENCE
        good = codec.loads(path.read_bytes())
        for wrong in ({"tree": "0" * 40}, {"runs": {}}, {"pull_request": 181}):
            with self.subTest(wrong=wrong):
                evidence = {**good, "successor_qualification": {**good["successor_qualification"], **wrong}}
                path.write_bytes(codec.canonical(evidence))
                self.manifest["files"][profile.EVIDENCE].update(bytes=path.stat().st_size,
                                                               sha256=profile.D.checksum(path))
                self.seal()
                with patch.object(profile.D, "gh"), self.assertRaisesRegex(ValueError, "supplemental qualification"):
                    self.verify(identity=identity)

    def test_resealed_successor_without_supplemental_qualification_is_refused(self):
        successor = self.successor_bundle()
        path = self.assets / profile.EVIDENCE
        data = codec.loads(path.read_bytes())
        del data["supplemental_qualification"]
        path.write_bytes(codec.canonical(data))
        self.manifest["files"][profile.EVIDENCE].update(bytes=path.stat().st_size, sha256=profile.D.checksum(path))
        self.seal()
        with patch.object(profile.D, "gh"), self.assertRaisesRegex(ValueError, "supplemental qualification missing"):
            self.verify(identity=successor)

    def test_supplemental_evidence_for_different_release_is_refused(self):
        successor = self.successor_bundle()
        wrong = RepositoryReleaseIdentity("sovereign-v8.17.24").manifest_identity(self.source, self.tree)
        with patch.object(profile.D, "gh"), patch.object(profile, "check_successor_evidence", return_value=wrong):
            with self.assertRaisesRegex(ValueError, "mismatched successor producer evidence"):
                self.verify(identity=successor)

    def test_selected_version_must_match_real_wheel_metadata(self):
        successor = self.successor_bundle()
        self.write_wheel(successor, LEGACY_IDENTITY.package_version)
        name = successor.wheel
        wheel = self.assets / name
        self.manifest["files"][name].update(bytes=wheel.stat().st_size, sha256=profile.D.checksum(wheel))
        self.seal()
        with patch.object(profile.D, "gh"), self.assertRaisesRegex(ValueError, "wheel package identity"):
            self.verify(identity=successor)

    def test_successor_assembly_refuses_the_unversioned_source_before_artifact_collection(self):
        successor = RepositoryReleaseIdentity("sovereign-v8.17.23")
        project = '[project]\nname = "cryptogenesis-omega"\nversion = "0.1.0"\n'
        with patch.object(candidate, "_source_tree", return_value=self.tree), \
                patch.object(profile.D, "git", return_value=project) as git, patch.object(profile.D, "gate") as gate:
            with self.assertRaisesRegex(ValueError, "qualified source package"):
                profile.assemble(self.root / "successor", self.source, self.tree, 19, identity=successor)
            git.assert_called_once_with("show", self.source + ":pyproject.toml")
            gate.assert_not_called()

    def test_immutable_lookup_binds_tag_title_source_and_independent_release_id(self):
        successor = self.successor_bundle()
        entry, rows = self.public_inventory()
        entry.update(tag_name=successor.tag, name=successor.title, body=f"**{successor.title}**\n\nSoftware only")

        def api(path, *, optional=False):
            self.assertIn(path, ("releases/tags/" + successor.tag, "git/ref/tags/" + successor.tag))
            return entry if optional else {"object": {"type": "commit", "sha": self.source}}

        with patch.object(legacy, "_public_api", side_effect=api), \
                patch.object(legacy, "_public_inventory", return_value=rows), patch.object(profile.D, "gh"):
            receipt = profile.reverify_published(self.source, self.tree, self.pin, 42, self.assets, identity=successor)
            self.assertTrue(receipt["immutable_release_verified"])
            with self.assertRaisesRegex(ValueError, "immutable release is unavailable"):
                profile.reverify_published(self.source, self.tree, self.pin, 43, self.assets, identity=successor)
            original = entry.copy()
            for wrong in ({"tag_name": LEGACY_IDENTITY.tag}, {"name": LEGACY_IDENTITY.title},
                          {"target_commitish": "f" * 40}, {"body": "A different release"}):
                with self.subTest(wrong=wrong):
                    entry.update(wrong)
                    with self.assertRaisesRegex(ValueError, "official"):
                        profile.reverify_published(self.source, self.tree, self.pin, 42, self.assets, identity=successor)
                    entry.update(original)


class ContinuityDesktopTests(unittest.TestCase):
    """Exercise the actual Linux and macOS packagers with a miniature TEST wheel."""

    source, tree = "a" * 40, "b" * 40
    identity = RepositoryReleaseIdentity("sovereign-v3.3.3")
    procedure = "cryptogenesis/chartered_procedure.py"

    def setUp(self):
        from qualification import wallet_package

        self.output = Path(self.enterContext(TemporaryDirectory()))
        self.wheel = self.output / self.identity.wheel
        self.payload = {self.procedure: b"procedure", "cryptogenesis/wallet.py": b"wallet",
                        self.identity.dist_info + "/METADATA": b"Name: cryptogenesis-omega\nVersion: 3.3.3\n"}
        with ZipFile(self.wheel, "w") as archive:
            for name, data in self.payload.items():
                archive.writestr(name, data)
        root = Path(__file__).resolve().parents[1]
        args = root, self.wheel, self.source, 1_700_000_000, self.output
        wallet_package.build(*args)
        self.mac = wallet_package.build_macos(*args)
        self.receipt = self.output / profile.ARM_IDENTITY
        self.receipt.write_bytes(codec.canonical({
            "schema": "sovereign.wallet.macos-installed-identity.v1", "source_commit": self.source,
            "tree": self.tree, "architecture": "arm64", "archive": self.mac.name,
            "archive_sha256": profile.D.checksum(self.mac), "wheel": self.wheel.name,
            "wheel_sha256": profile.D.checksum(self.wheel), "package_version": "3.3.3",
            "bundle_short_version": "3.3.3", "bundle_version": "3.3.3",
        }))
        self.windows(self.payload)

    def windows(self, payload, changed_manifest=False):
        path = self.output / f"SOVEREIGN-WALLET-{self.source[:12]}-windows-x64.zip"
        with ZipFile(path, "w") as archive:
            files = {}
            for name, data in payload.items():
                archive.writestr("SOVEREIGN-WALLET/wallet/" + name, data)
                files["wallet/" + name] = sha256(data).hexdigest()
            if changed_manifest:
                files["wallet/" + self.procedure] = "0" * 64
            archive.writestr("SOVEREIGN-WALLET/install.json", codec.canonical({
                "schema": "cryptogenesis.wallet.windows-install.v1", "source_commit": self.source, "files": files,
            }))

    def verify(self):
        return profile._verify_successor_desktop(self.output, self.source, self.tree, self.identity)

    def test_same_payload_across_all_three_packages(self):
        self.assertEqual(self.verify()["installed_identity"]["source_commit"], self.source)
        self.assertFalse(self.receipt.exists())

    def test_windows_manifest_and_application_bytes_are_both_required(self):
        for payload, stale in ((self.payload, True), (self.payload | {self.procedure: b"different"}, False),
                               (self.payload | {"cryptogenesis/extra.py": b"unreviewed"}, False)):
            self.windows(payload, stale)
            with self.assertRaisesRegex(ValueError, "Windows runtime"):
                self.verify()
            self.assertTrue(self.receipt.exists())

    def test_macos_cannot_omit_the_procedure_even_with_a_new_archive_digest(self):
        with ZipFile(self.mac) as archive:
            kept = {name: archive.read(name) for name in archive.namelist() if not name.endswith(self.procedure)}
        with ZipFile(self.mac, "w") as archive:
            for name, data in kept.items():
                archive.writestr(name, data)
        record = codec.loads(self.receipt.read_bytes())
        self.receipt.write_bytes(codec.canonical(record | {"archive_sha256": profile.D.checksum(self.mac)}))
        with self.assertRaisesRegex(ValueError, "missing desktop continuity procedure"):
            self.verify()
        self.assertTrue(self.receipt.exists())


class SuccessorBrowserRecheckTests(unittest.TestCase):
    source = "a" * 40
    tree = "b" * 40

    def setUp(self):
        self.assets = Path(self.enterContext(TemporaryDirectory()))
        self.supplement = {"fixture": True}
        self.identity = RepositoryReleaseIdentity("sovereign-v8.17.23")
        self.extras = {"runs": {"fixture": 12}}
        repo = {"full_name": profile.D.REPO}
        self.run = {"id": 11, "path": profile.BROWSER_WORKFLOW, "run_attempt": 2, "head_sha": self.source,
                    "head_branch": "main", "event": "workflow_dispatch", "repository": repo, "head_repository": repo,
                    "status": "completed", "conclusion": "success"}
        self.job = {"id": 12, "name": "browser-wallet", "run_attempt": 2, "head_sha": self.source,
                    "status": "completed", "conclusion": "success", "run_id": 11}
        self.artifact = {"id": 13, "name": profile.BROWSER_ARTIFACT, "expired": False, "size_in_bytes": 400,
                         "digest": "sha256:" + "c" * 64, "workflow_run": {"id": 11, "head_sha": self.source}}
        self.jobs, self.artifacts = [self.job], [self.artifact]
        self.record = {
            **self.identity.manifest_identity(self.source, self.tree),
            "schema": "sovereign.repository-producers.v1", "supplemental_qualification": self.supplement,
            "successor_qualification": self.extras,
            "browser_qualification": {"run": 11, "job": 12, "attempt": 2},
            "artifacts": [{"workflow": "wallet-browser", "name": profile.BROWSER_ARTIFACT, "id": 13,
                           "run": 11, "sha256": self.artifact["digest"], "bytes": 400}],
        }
        self.api = self.enterContext(patch.object(profile.D, "api", side_effect=self.read_api))
        self.verify = self.enterContext(patch.object(profile, "_successor_evidence", return_value=self.record))
        self.live = self.enterContext(patch.object(profile.successor, "recheck"))
        self.enterContext(patch.object(profile, "_successor_inputs", return_value={}))
        self.enterContext(patch.object(profile.successor, "canonical_extras", return_value=self.extras))
        self.enterContext(patch.object(profile.successor, "require_latest_run"))

    def read_api(self, path, *, pages=False):
        if path == "actions/runs/11":
            self.assertFalse(pages)
            return self.run
        self.assertTrue(pages)
        if path == "actions/runs/11/attempts/2/jobs?per_page=100":
            return [{"jobs": self.jobs}]
        self.assertEqual(path, "actions/runs/11/artifacts?per_page=100")
        return [{"artifacts": self.artifacts}]

    def recheck(self):
        (self.assets / profile.EVIDENCE).write_bytes(codec.canonical(self.record))
        profile.recheck_successor(self.assets, self.source, self.tree, identity=self.identity)

    def test_valid_browser_dispatch_is_rechecked_with_supplemental_producers(self):
        self.recheck()
        self.verify.assert_called_once_with(self.assets, self.source, self.tree, self.identity)
        self.live.assert_called_once_with(self.supplement, self.source, self.tree)

    def test_missing_dispatch_id_prevents_live_recheck(self):
        self.record["browser_qualification"]["run"] = 0
        with self.assertRaises(ValueError):
            self.recheck()
        self.api.assert_not_called()

    def test_browser_job_must_still_be_the_verified_attempt(self):
        for jobs in ([], [self.job, self.job], [self.job | {"id": 14}], [self.job | {"run_attempt": 1}],
                     [self.job | {"head_sha": self.tree}], [self.job | {"conclusion": "cancelled"}]):
            self.jobs = jobs
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                self.recheck()

    def test_browser_artifact_must_match_retained_bytes_and_run(self):
        artifact = self.artifact
        changes = [{"id": 14}, {"name": "replacement"}, {"expired": True}, {"size_in_bytes": 401},
                   {"digest": "sha256:" + "d" * 64}, {"workflow_run": {"id": 30, "head_sha": self.source}},
                   {"workflow_run": {"id": 11, "head_sha": self.tree}}]
        for artifacts in ([], [artifact, artifact | {"id": 17}], *([artifact | update] for update in changes)):
            self.artifacts = artifacts
            with self.subTest(artifacts=artifacts), self.assertRaises(ValueError):
                self.recheck()
