from argparse import Namespace
from contextlib import redirect_stdout
from dataclasses import replace
from hashlib import sha256
import importlib.util
from io import StringIO
import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[1] / "deploy" / "prepare-genesis-successor.py"
spec = importlib.util.spec_from_file_location("successor_workstation_fixture", path)
workstation = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = workstation
spec.loader.exec_module(workstation)


class SuccessorWorkstationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.document = {"schema": workstation.PINS_SCHEMA, "release_tag": "sovereign-v99.0.0", "release_id": 42,
                         "source": "a" * 40, "tree": "b" * 40, "manifest_sha256": "c" * 64, "launcher_sha256": "d" * 64}
        self.pins = workstation.Pins.parse(self.document)
        self.policy = "a" * 96 + ":" + "b" * 96
        self.root = self.home / "SOVEREIGN-Genesis-Releases" / self.pins.tag

    def test_pins_require_exact_stable_version_and_published_id(self):
        for changed in ({"release_tag": "sovereign-v99.00.0"}, {"release_tag": "sovereign-v0.99.0"},
                        {"release_id": True}, {"release_id": None}, {"tree": "c" * 64}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                workstation.Pins.parse({**self.document, **changed})

    def test_legacy_and_successor_software_receipts_are_distinct(self):
        legacy = replace(self.pins, tag=workstation.LEGACY_TAG)
        record = {"schema": workstation.LEGACY_RECEIPT, **legacy.readiness,
                  "scope": "software-preparation-only", "platform": "Darwin", "architecture": "arm64",
                  "asset_count": 16, "publisher_attestation_verified": True, "immutable_release_verified": True,
                  "financial_activation": False}
        workstation.check_receipt(record, legacy)
        with self.assertRaisesRegex(ValueError, "exact release and launcher"):
            workstation.check_receipt(record, self.pins)
        successor = {**record, **self.pins.readiness, "schema": workstation.RECEIPT, "financial_admission": False}
        workstation.check_receipt(successor, self.pins)
        for key in ("launcher_sha256", "manifest_sha256", "source", "tree", "release_tag", "release_id"):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "exact release and launcher"):
                workstation.check_receipt({**successor, key: None}, self.pins)
        with self.assertRaisesRegex(ValueError, "cannot grant financial admission"):
            workstation.check_receipt({**successor, "financial_admission": True}, self.pins)

    def test_bootstrap_bytes_require_manifest_hook_before_loading(self):
        path = self.home / "manifest.json"
        wheel_digest = "e" * 64
        value = {"schema": "sovereign.repository-software-distribution.v1", "repository": workstation.REPOSITORY,
                 "tag": self.pins.tag, "source": self.pins.source, "tree": self.pins.tree, "financial_activation": False,
                 "files": {self.pins.wheel: {"bytes": 123, "sha256": wheel_digest}}}
        raw = json.dumps(value).encode()
        path.write_bytes(raw)
        pins = replace(self.pins, manifest_sha256=sha256(raw).hexdigest())
        workstation.bootstrap_manifest(path, pins, (3, 123, wheel_digest))
        with self.assertRaisesRegex(ValueError, "disagree on the bootstrap wheel"):
            workstation.bootstrap_manifest(path, pins, (3, 123, "1" * 64))
        path.write_bytes(raw + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from its independent pin"):
            workstation.bootstrap_manifest(path, pins, (3, 123, wheel_digest))

    def test_case_identity_and_legacy_paths_are_protected(self):
        path = self.home / "enrolled-case"
        self.assertEqual(workstation.case_workspace(path, self.home, self.root, self.pins, self.policy, resume=False), path)
        self.assertFalse(path.exists())
        path.mkdir(mode=0o700)
        self.assertEqual(workstation.case_workspace(path, self.home, self.root, self.pins, self.policy, resume=False), path)
        (path / "control.lock").touch(mode=0o600)
        self.assertEqual(workstation.case_workspace(path, self.home, self.root, self.pins, self.policy, resume=False), path)
        record = {"schema": "sovereign.genesis-bootstrap.v2", "id": "c" * 32, "source": self.pins.source,
                  "tree": self.pins.tree, "repository_release": self.pins.identity, "publication_policy": self.policy}
        (path / "ceremony.json").write_text(json.dumps(record))
        self.assertEqual(workstation.case_workspace(path, self.home, self.root, self.pins, self.policy, resume=True), path)
        with self.assertRaisesRegex(ValueError, "retained case differs"):
            workstation.case_workspace(path, self.home, self.root, replace(self.pins, release_id=43), self.policy, resume=True)
        with self.assertRaisesRegex(ValueError, "retained case differs"):
            workstation.case_workspace(path, self.home, self.root, self.pins, "b" * 96 + ":" + "a" * 96, resume=True)
        with self.assertRaisesRegex(ValueError, "existing folder"):
            workstation.case_workspace(path, self.home, self.root, self.pins, self.policy, resume=False)
        legacy = self.home / "SOVEREIGN-Genesis-v1" / "ceremony"
        legacy.mkdir(parents=True)
        marker = legacy / "ceremony.json"
        marker.write_bytes(b"retained legacy case")
        with self.assertRaisesRegex(ValueError, "separate case path"):
            workstation.case_workspace(legacy, self.home, self.root, self.pins, self.policy, resume=True)
        with self.assertRaisesRegex(ValueError, "existing legacy ceremony"):
            workstation.case_workspace(self.home / "second-case", self.home, self.root, self.pins, self.policy, resume=False)
        self.assertEqual(marker.read_bytes(), b"retained legacy case")

    def test_reused_launcher_and_engine_must_match_independent_pins(self):
        helper = self.home / "downloaded-helper.py"
        body = b"deterministic local fixture"
        helper.write_bytes(body)
        pins = replace(self.pins, launcher_sha256=sha256(body).hexdigest())
        args = Namespace(command="prepare")
        members = {PurePosixPath("qualification/fixture.py"): b"authenticated engine file"}

        def prepared_fixture(_pins, assets, _stage, _environment, **_options):
            assets.mkdir(mode=0o700, exist_ok=True)
            (assets / pins.wheel).write_bytes(b"wheel fixture")
            return {"asset_count": 16}, members

        with (patch.object(Path, "home", return_value=self.home),
              redirect_stdout(StringIO()),
              patch.object(workstation, "tooling", return_value={}),
              patch.object(workstation, "verified_release", side_effect=prepared_fixture) as authenticate,
              patch.object(workstation, "crypto_readback", return_value={})):
            self.assertEqual(workstation.workstation(args, pins, helper), 0)
            launcher = self.root / "bin" / workstation.LAUNCHER
            self.assertEqual(launcher.read_bytes(), body)
            args.command = "verify"
            self.assertEqual(workstation.workstation(args, pins, helper), 0)
            self.assertEqual(authenticate.call_count, 2)
            launcher.write_bytes(b"different launcher")
            with self.assertRaisesRegex(ValueError, "retained launcher differs"):
                workstation.workstation(args, pins, helper)
            self.assertEqual(authenticate.call_count, 2)
            launcher.write_bytes(body)
            engine = self.root / "software" / "verified-engine"
            (engine / "unexpected.py").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "Unexpected or altered engine file"):
                workstation.workstation(args, pins, helper)

    def test_existing_workspace_is_held_even_under_the_software_location(self):
        self.root.mkdir(parents=True, mode=0o700)
        (self.root / "intake").mkdir()
        with self.assertRaisesRegex(ValueError, "already contains a ceremony"):
            with workstation.locked(self.root, prepare=True):
                self.fail("must not open a software lock inside the existing ceremony")
        self.assertFalse((self.root / "software").exists())
