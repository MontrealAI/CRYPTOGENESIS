"""Unsigned review integration with local producer fixtures and no publication credentials."""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from cryptogenesis import codec
from qualification import production_candidate as candidate
from qualification import repository_distribution as distribution
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity
from tests.production_qualification_fixture import qualification_records


class SuccessorCandidateReviewTests(TestCase):
    source, tree = "a" * 40, "b" * 40
    identity = RepositoryReleaseIdentity("sovereign-v8.17.23")
    browser_id = 1234

    def setUp(self):
        self.output = Path(self.enterContext(TemporaryDirectory())) / "candidate"
        self.checkout = {"source": self.source, "tree": self.tree, "tracked_changes": False,
                         "production_candidate_sha256": "c" * 64}
        self.checkout_read = self.enterContext(patch.object(candidate, "_assembly_checkout",
                                                           return_value=self.checkout))
        self.enterContext(patch.object(candidate, "_source_tree", return_value=self.tree))
        self.enterContext(patch.object(candidate, "_verify_source"))
        self.gate = self.enterContext(patch.object(candidate.delivery, "gate",
                                                   return_value=qualification_records(successor=True)))
        self.supplement = {"source": self.source, "tree": self.tree, "fixture": True}
        self.supplemental = self.enterContext(patch.object(distribution.successor, "collect",
                                                           return_value=self.supplement))
        self.enterContext(patch.object(distribution, "_verify_successor_desktop", side_effect=self.verify_desktop))
        self.enterContext(patch.object(distribution, "_successor_evidence"))
        self.enterContext(patch.object(distribution.successor, "canonical_extras", return_value={"fixture": True}))
        self.enterContext(patch.object(distribution.successor, "require_latest_run"))
        self.recheck = self.enterContext(patch.object(distribution, "recheck_successor",
                                                       side_effect=self.check_retained))
        self.enterContext(patch.object(candidate.delivery, "api", side_effect=self.browser_api))
        self.collect = self.enterContext(patch.object(candidate.delivery, "collect_artifacts", side_effect=self.produce))
        self.project_version = self.wheel_version = self.identity.package_version
        self.browser_source = self.source
        self.module = {"qualification/repository_distribution.py": b"exact distribution module",
                       "qualification/repository_release_identity.py": b"release ID module",
                       "qualification/successor_qualification.py": b"exact supplemental gate"}
        if self.identity.tag == "sovereign-v3.3.3":
            self.module.update({name: name.encode() for name in candidate.V333_CONTINUITY_MODULES})
        self.wheel_modules = dict(self.module)
        self.enterContext(patch.object(candidate.delivery, "git", side_effect=self.project))
        self.enterContext(patch.object(candidate.subprocess, "check_output", side_effect=self.git_bytes))

    def check_retained(self, directory, source, tree, *, identity=None):
        self.assertEqual((source, tree), (self.source, self.tree))
        producers = codec.loads((directory / distribution.EVIDENCE).read_bytes())
        self.assertEqual(producers["supplemental_qualification"], self.supplement)

    def verify_desktop(self, directory, source, tree, identity):
        self.assertEqual((source, tree, identity), (self.source, self.tree, self.identity))
        identity.verify_wheel(directory / identity.wheel)
        (directory / distribution.ARM_IDENTITY).unlink()
        return {"fixture": True}

    def project(self, *args):
        self.assertEqual(args, ("show", self.source + ":pyproject.toml"))
        return '[project]\nname = "cryptogenesis-omega"\nversion = "' + self.project_version + '"\n'

    def git_bytes(self, args):
        self.assertEqual(args[:2], ["git", "show"])
        source, name = args[2].split(":")
        self.assertEqual(source, self.source)
        return self.module[name]

    def browser_api(self, path, **kwargs):
        prefix = f"actions/runs/{self.browser_id}"
        if path == prefix:
            repo = {"full_name": candidate.delivery.REPO}
            return {"id": self.browser_id, "path": distribution.BROWSER_WORKFLOW, "run_attempt": 1,
                    "head_sha": self.browser_source, "head_branch": "main", "event": "workflow_dispatch",
                    "repository": repo, "head_repository": repo, "status": "completed", "conclusion": "success"}
        self.assertEqual(path, prefix + "/attempts/1/jobs?per_page=100")
        return [{"jobs": [{"id": 4567, "name": "browser-wallet", "head_sha": self.source,
                           "run_attempt": 1, "conclusion": "success"}]}]

    def produce(self, source, runs, output, plan):
        self.assertEqual(source, self.source)
        if "wallet-browser" in plan:
            names = [f"SOVEREIGN-WALLET-{source[:12]}-browser{suffix}.html" for suffix in ("", "-relay")]
            for name in names:
                (output / name).write_bytes(name.encode())
            hashes = [candidate.delivery.checksum(output / name) for name in names]
            (output / distribution.SUMS).write_bytes("".join(
                f"{digest}  {name}\n" for name, digest in zip(names, hashes)).encode())
            for mode in ("portable", "bound"):
                record = {"source": source, "engine": "chromium", "bundled_network_profile": mode == "bound",
                          "languages": ["en-CA", "fr-CA"], "certified_payment": {"state": "certified"},
                          "independent_browser_settlement": True, "local_signer_http_requests": 0,
                          "wallet_sha256": hashes[0], "relay_sha256": hashes[1]}
                (output / f"{mode}-receipt.json").write_bytes(codec.canonical(record))
            return [{"name": distribution.BROWSER_ARTIFACT, "run": self.browser_id}]
        for choices in plan.values():
            for selection, _ in choices.values():
                for name in selection.values():
                    if name != self.identity.wheel:
                        (output / name).write_bytes(name.encode())
                        continue
                    with ZipFile(output / name, "x") as wheel:
                        wheel.writestr(ZipInfo(self.identity.dist_info + "/METADATA"),
                                       f"Name: cryptogenesis-omega\nVersion: {self.wheel_version}\n")
                        for module, contents in self.wheel_modules.items():
                            wheel.writestr(ZipInfo(module), contents)
        return [{"name": "sovereign-qualified-software"}]

    def assemble(self):
        candidate.main(["--source", self.source, "--output", str(self.output),
                        "--release-tag", self.identity.tag, "--browser-run-id", str(self.browser_id)])

    def test_exact_unsigned_inventory_matches_publisher_and_is_not_an_approval(self):
        self.assemble()
        self.supplemental.assert_called_once_with(self.source, self.tree, **(
            {"lane": distribution.successor.V333_LANE} if self.identity.tag == "sovereign-v3.3.3" else {}))
        self.recheck.assert_called_once()
        payload = self.output / "software"
        self.check_retained(payload, self.source, self.tree)
        receipt = codec.loads((self.output / "candidate-receipt.json").read_bytes())
        products = codec.loads((self.output / "products.json").read_bytes())
        self.assertEqual(products, distribution.expected_products(self.source, identity=self.identity))
        self.assertNotIn(LEGACY_IDENTITY.wheel, products)
        manifest = codec.loads((payload / distribution.MANIFEST).read_bytes())
        self.assertEqual(receipt["assembly_checkout"], self.checkout)
        self.assertEqual(receipt["manifest_sha256"], candidate.delivery.checksum(payload / distribution.MANIFEST))
        self.assertEqual(receipt["unsigned_file_count"], 15)
        self.assertEqual(receipt["browser_qualification"]["run"], self.browser_id)
        self.assertEqual(receipt["classification"], "unsigned-software-candidate")
        self.assertFalse(receipt["attestation_verified"] or receipt["publication_authorized"]
                         or receipt["financial_activation"])
        self.assertFalse((payload / distribution.PROOF).exists())
        self.assertFalse((payload / "acceptance-record.json").exists())
        with ZipFile(payload / f"SOVEREIGN-GENESIS-VERIFIER-{self.source[:12]}.zip") as archive:
            verifier = codec.loads(archive.read("identity.json"))
            self.assertEqual(archive.read(self.identity.wheel), (payload / self.identity.wheel).read_bytes())
            for key, value in self.identity.manifest_identity(self.source, self.tree).items():
                self.assertEqual((receipt[key], verifier[key], manifest[key]), (value, value, value))
        other = self.output.parent / "publisher-assembly"
        pin = distribution.assemble(other, self.source, self.tree, self.browser_id, identity=self.identity)
        self.assertEqual(receipt["manifest_sha256"], pin)
        self.assertEqual({p.name: p.read_bytes() for p in payload.iterdir()},
                         {p.name: p.read_bytes() for p in other.iterdir()})

    def test_missing_supplemental_run_discards_unsigned_candidate(self):
        self.supplemental.side_effect = ValueError("missing signer qualification")
        with self.assertRaisesRegex(ValueError, "missing signer qualification"):
            self.assemble()
        self.recheck.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_changed_supplemental_run_discards_unsigned_candidate(self):
        self.recheck.side_effect = ValueError("supplemental evidence changed")
        with self.assertRaisesRegex(ValueError, "supplemental evidence changed"):
            self.assemble()
        self.supplemental.assert_called_once_with(self.source, self.tree, **(
            {"lane": distribution.successor.V333_LANE} if self.identity.tag == "sovereign-v3.3.3" else {}))
        self.assertFalse(self.output.exists())

    def test_require_exact_clean_successor_source_and_tree(self):
        for change in ({"source": "d" * 40}, {"tree": "d" * 40}, {"tracked_changes": True}):
            self.checkout_read.return_value = self.checkout | change
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "clean assembly checkout"):
                self.assemble()
        self.gate.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_changed_checkout_discards_temporary_candidate(self):
        self.checkout_read.side_effect = [self.checkout, self.checkout | {"source": "e" * 40}]
        with self.assertRaisesRegex(ValueError, "checkout changed"):
            self.assemble()
        self.assertFalse(self.output.exists())

    def test_legacy_package_cannot_be_relabelled(self):
        self.project_version = LEGACY_IDENTITY.package_version
        with self.assertRaisesRegex(ValueError, "qualified source package"):
            self.assemble()
        self.collect.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_wrong_wheel_or_verifier_is_refused(self):
        self.wheel_version = "8.17.24"
        with self.assertRaisesRegex(ValueError, "wheel package identity"):
            self.assemble()
        self.wheel_version = self.project_version
        self.wheel_modules["qualification/repository_distribution.py"] = b"other source"
        with self.assertRaisesRegex(ValueError, "wheel verifier"):
            self.assemble()
        self.assertFalse(self.output.exists())

    def test_successor_wheel_requires_the_exact_release_identity_and_qualification_code(self):
        for name, label in (("repository_release_identity", "release identity"),
                            ("successor_qualification", "successor qualification")):
            path = f"qualification/{name}.py"
            for missing in (True, False):
                self.wheel_modules = dict(self.module)
                if missing:
                    del self.wheel_modules[path]
                else:
                    self.wheel_modules[path] = b"X" * len(self.module[path])
                with self.subTest(module=name, missing=missing), self.assertRaisesRegex(ValueError, "wheel " + label):
                    self.assemble()
                self.assertFalse(self.output.exists())

    def test_browser_must_have_run_on_the_same_source(self):
        self.browser_source = "f" * 40
        with self.assertRaisesRegex(ValueError, "canonical-source"):
            self.assemble()
        self.collect.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_cli_rejects_ambiguous_or_missing_profile_inputs(self):
        for extra in (["--release-tag", self.identity.tag], ["--browser-run-id", str(self.browser_id)],
                      ["--release-tag", "sovereign-v1.2.3-RC1", "--browser-run-id", str(self.browser_id)]):
            with self.subTest(extra=extra), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                candidate.main(["--source", self.source, "--output", str(self.output), *extra])
        self.collect.assert_not_called()

class V333CandidateReviewTests(SuccessorCandidateReviewTests):
    """Retain generic successor controls and exercise the requested launch identity."""

    identity = RepositoryReleaseIdentity("sovereign-v3.3.3")

    def test_v333_release_identity_preserves_previous_titles(self):
        self.assertEqual(self.identity.package_version, "3.3.3")
        self.assertEqual(self.identity.branch, "release/sovereign-v3.3.3")
        self.assertEqual(self.identity.verification_branch, "verification/sovereign-v3.3.3")
        self.assertEqual(self.identity.wheel, "cryptogenesis_omega-3.3.3-py3-none-any.whl")
        self.assertEqual(self.identity.title, "SOVEREIGN Ω v3.3.3 — GENESIS TRANSCENDENCE ∞")
        manifest = self.identity.manifest_identity(self.source, self.tree)
        self.assertEqual(bytes.fromhex(manifest["title_utf8"]).decode("utf-8"), self.identity.title)
        self.assertEqual(RepositoryReleaseIdentity("sovereign-v1.1.0").title,
                         "SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞")
        self.assertEqual(LEGACY_IDENTITY.title, "SOVEREIGN Ω v1.0.0 — GENESIS ∞")
        self.assertEqual(LEGACY_IDENTITY.package_version, "0.1.0")

    def test_missing_or_substituted_continuity_reader_prevents_assembly(self):
        for name in ("qualification/chartered_controller.py", "qualification/chartered_recovery.py",
                     "cryptogenesis/continuity_machine.py",
                     "cryptogenesis/chartered_procedure.py", "cryptogenesis/panel_recovery_test.py",
                     "qualification/stellar_domain_reader.py", "qualification/stellar_state_wave_source.py"):
            for missing in (True, False):
                self.wheel_modules = dict(self.module)
                if missing:
                    del self.wheel_modules[name]
                else:
                    self.wheel_modules[name] = b"X" * len(self.module[name])
                with self.subTest(module=name, missing=missing), self.assertRaisesRegex(ValueError, "wheel continuity"):
                    self.assemble()
                self.assertFalse(self.output.exists())

    def test_previous_successor_cannot_be_relabelled_v333(self):
        self.project_version = "1.1.0"
        with self.assertRaisesRegex(ValueError, "qualified source package"):
            self.assemble()
        self.collect.assert_not_called()
        self.assertFalse(self.output.exists())
