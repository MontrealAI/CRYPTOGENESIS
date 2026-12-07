"""Release selection with a fixture registry and a separately supplied approval."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from scripts import verify_operator_release as operator


class OperatorGuideTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[1]
    entry = "deploy/OPERATOR-START-HERE.md"
    verifier = "scripts/verify_operator_release.py"

    def test_both_languages_use_the_packaged_verifier_route(self):
        guide = (self.root / self.entry).read_text(encoding="utf-8")
        verifier = (self.root / self.verifier).read_bytes()
        self.assertIn(hashlib.sha256(verifier).hexdigest(), guide)
        self.assertRegex(guide, r"raw\.githubusercontent\.com/MontrealAI/CRYPTOGENESIS/[a-f0-9]{40}/scripts/verify_operator_release\.py")
        with ZipFile(self.root / "explorer/worldwide-operator-kit.zip") as kit:
            self.assertEqual(kit.read("sources/" + self.verifier), verifier)
            self.assertEqual(kit.read("sources/" + self.entry), (self.root / self.entry).read_bytes())
            for suffix in ("", "-FR"):
                name = "UBUNTU-TESTNET-SERVICES" + suffix
                runbook = f"docs/{name}.md"
                markdown = (self.root / runbook).read_bytes()
                self.assertEqual(kit.read("sources/" + runbook), markdown)
                self.assertIn("../" + runbook, guide)
                self.assertIn(b"../deploy/OPERATOR-START-HERE.md", markdown)
                html = kit.read(f"guides/{name}.html").decode("utf-8")
                self.assertIn("../sources/" + self.entry, html)
                self.assertNotIn("TESTNET-PRERELEASE.md", html)

    @unittest.skipUnless(shutil.which("sh") and shutil.which("sha256sum") and os.name == "posix",
                         "the documented operator shell runs on Ubuntu")
    def test_offline_verification_command_checks_helper_before_trusting_it(self):
        guide = (self.root / self.entry).read_text(encoding="utf-8")
        commands = re.search(r"```sh\n(.*?)\n```", guide, re.S)[1]
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            helper = directory / "original.py"
            helper.write_bytes((self.root / self.verifier).read_bytes())
            pins = directory / "pins.json"
            pins.write_text(json.dumps({"tag": "another-site-release"}))
            env = {**os.environ, "VERIFIER_PATH": str(helper), "PINS": str(pins),
                   "RELEASE_TAG": "sovereign-testnet-v0.1.0-rc.13"}

            def run():
                return subprocess.run(["sh", "-c", commands], cwd=directory, env=env,
                                      capture_output=True, text=True)

            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("requested tag differs from the independently approved tag", result.stderr)
            helper.write_text("from pathlib import Path\nPath('executed').touch()\n")
            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((directory / "executed").exists())
            self.assertFalse((directory / "verified").exists())


class OperatorReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "verification"
        self.source = "a" * 40
        self.tag = "sovereign-testnet-v0.1.0-rc.8"
        self.provenance_override = {}
        self.build_release()
        self.attest = self.enterContext(patch.object(operator.subprocess, "run"))
        self.attest.return_value.stdout = b"[{}]"
        self.network = self.enterContext(patch.object(operator, "curl", side_effect=self.curl))

    def build_release(self):
        names = list(operator.OPERATOR_ASSETS)
        if int(self.tag.rsplit(".", 1)[1]) >= 7:
            names.append(operator.WORLDWIDE)
        self.blobs = {name: f"fixture {name}".encode() for name in names}
        provenance = {
            "schema": "sovereign.valueless-source-prerelease.v1",
            "repository": operator.REPO,
            "source": self.source,
            "tag": self.tag,
            "financial_activation": False,
            **self.provenance_override,
        }
        self.blobs["provenance.json"] = json.dumps(provenance).encode()
        self.blobs[operator.SUMS] = "".join(
            f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(self.blobs.items())
        ).encode()
        self.blobs[operator.BUNDLE] = b"attestation fixture"
        self.release = {
            "id": 12,
            "tag_name": self.tag,
            "immutable": True,
            "draft": False,
            "prerelease": True,
            "published_at": "2026-12-04T00:00:00Z",
            "target_commitish": self.source,
            "assets": [
                {
                    "name": name,
                    "state": "uploaded",
                    "browser_download_url": f"https://github.com/{operator.REPO}/releases/download/{self.tag}/{name}",
                    "size": len(data),
                    "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
                }
                for name, data in self.blobs.items()
            ],
        }
        self.approval = {
            "tag": self.tag,
            "source_sha": self.source,
            "manifest_sha256": hashlib.sha256(self.blobs[operator.SUMS]).hexdigest(),
        }
        self.tag_source = self.source

    def curl(self, url, output=None):
        if output is not None:
            output.write_bytes(self.blobs[url.rsplit("/", 1)[1]])
            return None
        if "/releases/tags/" in url:
            return json.dumps(self.release).encode()
        return json.dumps({"sha": self.tag_source}).encode()

    def verify(self):
        return operator.verify(self.tag, self.approval, self.output)

    def test_rc9_verifies_worldwide_kit_and_binds_attestation_to_publisher(self):
        self.tag = "sovereign-testnet-v0.1.0-rc.9"
        self.build_release()
        result = self.verify()
        self.assertEqual(set(result["operator_assets"]), {*operator.OPERATOR_ASSETS, operator.WORLDWIDE})
        self.assertEqual(json.loads((self.output / "operator-release.json").read_bytes()), result)
        command = self.attest.call_args.args[0]
        self.assertEqual(command[command.index("--source-digest") + 1], self.source)
        self.assertEqual(command[command.index("--source-ref") + 1], f"refs/heads/release/{self.tag}")
        self.assertEqual(command[command.index("--signer-workflow") + 1],
                         f"{operator.REPO}/.github/workflows/testnet-prerelease.yml")
        self.assertIn("--deny-self-hosted-runners", command)

    def test_predecessor_profiles(self):
        for version in (5, 6, 7, 8):
            with self.subTest(version=version):
                self.tag = f"sovereign-testnet-v0.1.0-rc.{version}"
                self.build_release()
                receipt = operator.verify(self.tag, self.approval, self.output.with_suffix(f".{version}"))
                self.assertEqual(operator.WORLDWIDE in receipt["operator_assets"], version >= 7)

    def test_unsupported_candidate_never_downloads(self):
        for tag in ("sovereign-testnet-v0.1.0-rc.4", "sovereign-testnet-v0.1.0-rc.010", "production"):
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "unsupported operator release tag"):
                operator.verify(tag, self.approval, self.output)
        self.network.assert_not_called()

    def test_successor_retains_approved_tag_scope_and_operator_kit_requirement(self):
        self.tag = "sovereign-testnet-v0.1.0-rc.24"
        self.build_release()
        world = next(row for row in self.release["assets"] if row["name"] == operator.WORLDWIDE)
        self.release["assets"].remove(world)
        with self.assertRaisesRegex(ValueError, "missing required operator assets"):
            self.verify()
        self.assertFalse(self.output.exists())
        self.release["assets"].append(world)
        result = self.verify()
        self.assertEqual(result["tag"], self.tag)
        self.assertEqual(result["manifest_sha256"], self.approval["manifest_sha256"])
        command = self.attest.call_args.args[0]
        self.assertEqual(command[command.index("--source-ref") + 1], f"refs/heads/release/{self.tag}")
        self.assertEqual(command[command.index("--source-digest") + 1], self.source)
        self.assertIn("--deny-self-hosted-runners", command)

    def test_mismatched_manifest_pin_never_downloads_assets(self):
        self.approval["manifest_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "approved pin"):
            self.verify()
        self.assertFalse(self.output.exists())

    def test_mutable_release_is_refused(self):
        self.release["immutable"] = False
        with self.assertRaisesRegex(ValueError, "mutable"):
            self.verify()

    def test_resolved_git_source_is_required(self):
        self.tag_source = "b" * 40
        with self.assertRaisesRegex(ValueError, "tag resolved to another source"):
            self.verify()

    def test_missing_worldwide_kit_is_refused_before_asset_download(self):
        self.release["assets"] = [row for row in self.release["assets"] if row["name"] != operator.WORLDWIDE]
        with self.assertRaisesRegex(ValueError, "missing required operator assets"):
            self.verify()
        self.assertFalse(self.output.exists())

    def test_modified_kit_yields_no_success_receipt(self):
        old = self.blobs[operator.WORLDWIDE]
        self.blobs[operator.WORLDWIDE] = bytes([old[0] ^ 1]) + old[1:]
        with self.assertRaisesRegex(ValueError, "asset differs from immutable registry"):
            self.verify()
        self.assertFalse((self.output / "operator-release.json").exists())

    def test_negative_attestation_yields_no_success_receipt(self):
        self.attest.side_effect = subprocess.CalledProcessError(1, "fixture gh attestation verify")
        with self.assertRaises(subprocess.CalledProcessError):
            self.verify()
        self.assertFalse((self.output / "operator-release.json").exists())

    def test_provenance_with_different_authority_or_source_is_refused(self):
        overrides = ({"financial_activation": True}, {"source": "b" * 40}, {"tag": "another-release"})
        for index, values in enumerate(overrides):
            with self.subTest(values=values):
                self.provenance_override = values
                self.build_release()
                target = self.output.with_suffix(f".{index}")
                with self.assertRaisesRegex(ValueError, "different source or financial authority"):
                    operator.verify(self.tag, self.approval, target)
                self.assertFalse((target / "operator-release.json").exists())
