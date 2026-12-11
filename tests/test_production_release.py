"""Qualification of the software-only production publication boundary."""

from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from cryptogenesis import codec, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification import genesis_release_ops as operation
from qualification import production_candidate as candidate
from qualification import production_release as production
from qualification import production_staging
from tests.production_qualification_fixture import qualification_records
from tests.test_release_id import ReleaseAPI


class ProductionCandidateTests(unittest.TestCase):
    def test_candidate_is_reproducible_and_needs_signed_publication_controls(self):
        source, tree = "a" * 40, "b" * 40
        runs = qualification_records()
        verifier = b"exact-source verifier fixture"

        def collect(_, __, directory, plan):
            for choices in plan.values():
                for selection, _ in choices.values():
                    for name in selection.values():
                        if name == production.delivery.WHEEL:
                            with ZipFile(directory / name, "x") as package:
                                # The mocked canonical producer must return the same wheel bytes on both reads.
                                package.writestr(ZipInfo(candidate.VERIFIER_MODULE), verifier)
                        else:
                            (directory / name).write_bytes(name.encode("ascii"))
            return []

        with TemporaryDirectory() as work, patch.object(candidate, "_source_tree", return_value=tree), \
             patch.object(candidate.delivery, "gate", return_value=runs), \
             patch.object(candidate.delivery, "collect_artifacts", side_effect=collect), \
             patch.object(candidate, "_verify_source"), \
             patch.object(candidate.subprocess, "check_output", return_value=verifier):
            first, second = Path(work) / "first", Path(work) / "second"
            candidate.assemble(source, first)
            candidate.assemble(source, second)
            for path in first.rglob("*"):
                if path.is_file():
                    self.assertEqual(path.read_bytes(), (second / path.relative_to(first)).read_bytes())
            payload = first / "software"
            manifest = codec.loads((payload / "release-manifest.json").read_bytes())
            self.assertEqual(manifest["files"][production.delivery.WHEEL]["product"], "validator")
            self.assertEqual(len(manifest["files"]), 9)
            self.assertFalse({path.name for path in payload.iterdir()} & {
                "acceptance-record.json", "publication-policy.json", production.APPROVAL_FILE})
            self.assertEqual(json.loads((first / "candidate-receipt.json").read_bytes())["classification"],
                             "unsigned-software-candidate")
            with self.assertRaises((OSError, ValueError)):
                production.verify(payload, source, tree, "fixture")
            with self.assertRaisesRegex(ValueError, "fresh review output"):
                candidate.assemble(source, first)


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
        self.runs = qualification_records()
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

    def independent_software_acceptance(self):
        self.write("acceptance-record.json", {**self.identity, "schema": production.SOFTWARE_ACCEPTANCE,
                   "evidence": {name: codec.digest("fixture", name) for name in production.SOFTWARE_REVIEW_EVIDENCE}})
        self.statement["acceptance_sha256"] = self.digest("acceptance-record.json")
        self.approve(self.statement)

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

    def test_publication_requires_independent_constitutional_and_capital_evidence(self):
        name = "acceptance-record.json"
        accepted = wallet.read_json(self.assets / name)
        self.write(name, {**accepted, "schema": "sovereign.production-release-acceptance.v1"})
        self.approve({**self.statement, "acceptance_sha256": self.digest(name)})
        with self.assertRaisesRegex(ValueError, "constitutional acceptance record"):
            self.verify()
        for required in ("founder-authority", "founder-personal-custody", "institutional-capital", "succession"):
            with self.subTest(required=required):
                remaining = dict(accepted["evidence"])
                del remaining[required]
                self.write(name, {**accepted, "evidence": remaining})
                self.approve({**self.statement, "acceptance_sha256": self.digest(name)})
                with self.assertRaisesRegex(ValueError, "production acceptance evidence"):
                    self.verify()

    def test_separate_software_review_preserves_scope_and_excludes_live_runtime_files(self):
        with self.assertRaisesRegex(ValueError, "independent software acceptance"):
            production.verify(self.assets, self.source, self.tree, self.pin, software_only=True)
        self.independent_software_acceptance()
        self.assertEqual(self.verify(), (20, 30))
        name = "opening-operator-runtime-approvals.json"
        (self.assets / name).write_bytes(b"{}")
        manifest = wallet.read_json(self.assets / "release-manifest.json")
        manifest["files"][name] = {"product": "validator", "bytes": 2, "sha256": self.digest(name)}
        self.write("release-manifest.json", manifest)
        self.approve({**self.statement, "manifest_sha256": self.digest("release-manifest.json")})
        with self.assertRaisesRegex(ValueError, "protected founding package"):
            self.verify()

    def test_production_operator_prepares_and_assembles_exact_publication_bytes(self):
        stage = self.root / "unsigned-delivery"
        stage.mkdir()
        products = {f"{name}.bin": name for name in production.REQUIRED_PRODUCTS}
        for name in products.keys() | {"acceptance-record.json", "publication-policy.json"}:
            (stage / name).write_bytes((self.assets / name).read_bytes())
        classifications = self.root / "products.json"
        wallet.write_json(classifications, products)
        identity = [str(stage), "--approved-source", self.source, "--tree", self.tree]
        production.main(["manifest", *identity, "--products", str(classifications)])
        self.assertEqual(wallet.read_json(stage / "release-manifest.json"),
                         wallet.read_json(self.assets / "release-manifest.json"))

        runs = qualification_records()
        with patch.object(production.delivery, "git", return_value=self.tree) as git, \
                patch.object(production.delivery, "gate", return_value=runs) as gate:
            production.main(["capture-qualification", *identity])
        git.assert_called_once_with("rev-parse", self.source + "^{tree}")
        gate.assert_called_once_with(self.source)
        params = [*identity, "--policy-pin", self.pin]
        request_path = self.root / "unsigned-request.json"
        qualification = stage / "qualified-main-runs.json"
        workflow = next(iter(runs))
        incomplete = {**runs, workflow: {**runs[workflow], "jobs": []}}
        with patch.object(production, "time", return_value=25):
            wallet.write_json(qualification, incomplete, replace=True)
            with self.assertRaisesRegex(ValueError, "incomplete canonical main job roster"):
                production.prepare(stage, self.source, self.tree, self.pin, 20, 30)
            wallet.write_json(qualification, runs, replace=True)
            production.main(["prepare", *params, "--issued-at", "20", "--valid-until", "30",
                             "--output", str(request_path)])
        request = wallet.read_json(request_path)
        self.assertEqual(request["statement"]["purpose"], "software-publication")
        self.assertEqual(request["statement"]["main_qualification_sha256"],
                         sha256((stage / "qualified-main-runs.json").read_bytes()).hexdigest())
        message = b64decode(request["transcript_base64"], validate=True)
        self.assertEqual(message, production.signing_message(request["statement"]))
        fragments = []
        for name in tuple(self.keys)[:3]:
            fragment = self.root / f"{name}.json"
            wallet.write_json(fragment, {"authority": name,
                                         "signatures": wallet.sign_message(self.crypto, self.keys[name], message)})
            fragments.append(fragment)

        changed_request = self.root / "changed-request.json"
        wallet.write_json(changed_request, {**request, "transcript_base64": "Y2hhbmdlZA=="})
        with patch.object(production, "time", return_value=25):
            with self.assertRaisesRegex(ValueError, "exact prepared statement and transcript"):
                production.assemble(stage, self.source, self.tree, self.pin, changed_request, fragments)
            with self.assertRaisesRegex(ValueError, "duplicate publication authority"):
                production.assemble(stage, self.source, self.tree, self.pin, request_path, [fragments[0]] * 3)
            with self.assertRaisesRegex(ValueError, "enrolled release quorum"):
                production.assemble(stage, self.source, self.tree, self.pin, request_path, fragments[:2])
            contents = (stage / "wallet.bin").read_bytes()
            (stage / "wallet.bin").write_bytes(b"X" * len(contents))
            with self.assertRaisesRegex(ValueError, "signed inventory"):
                production.assemble(stage, self.source, self.tree, self.pin, request_path, fragments)
            (stage / "wallet.bin").write_bytes(contents)
        with patch.object(production, "time", return_value=30):
            with self.assertRaisesRegex(ValueError, "outside its validity window"):
                production.assemble(stage, self.source, self.tree, self.pin, request_path, fragments)
        self.assertFalse((stage / production.APPROVAL_FILE).exists())

        with patch.object(production, "time", return_value=25):
            args = ["assemble", *params, "--request", str(request_path)]
            for path in fragments:
                args.extend(("--fragment", str(path)))
            production.main(args)
        self.assertEqual(production.verify(stage, self.source, self.tree, self.pin, expected_runs=runs), (20, 30))
        with patch("builtins.print") as output:
            production.main(["verify", *params])
        self.assertTrue(json.loads(output.call_args.args[0])["package_verified"])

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
            self.assertEqual(kwargs["tag"], "sovereign-v1.0.0")
            self.assertEqual(kwargs["title"], "SOVEREIGN Ω v1.0.0 — GENESIS ∞")
            self.assertTrue(kwargs["notes"].startswith("**THE BIRTH OF A SOVEREIGN ECONOMY**\n\n"))
            self.assertIn("\n\n**LA NAISSANCE D’UNE ÉCONOMIE SOUVERAINE**\n\n", kwargs["notes"])
            self.assertFalse(kwargs["prerelease"])
            self.assertEqual(kwargs["recheck_source"](), self.source)
            clock.return_value = 30
            with self.assertRaisesRegex(ValueError, "expired"):
                kwargs["recheck_source"]()
            clock.return_value = 25
            production.publish(45, "c" * 64, self.source, self.pin, None, ceremony_valid_until=26)
            clock.return_value = 26
            with self.assertRaisesRegex(ValueError, "expired"):
                publish.call_args.kwargs["recheck_source"]()
            publish.reset_mock()
            with self.assertRaisesRegex(ValueError, "validity window"):
                production.publish(45, "c" * 64, self.source, self.pin, None, ceremony_valid_until=26)
            publish.assert_not_called()

    def test_enrolled_release_service_recovers_a_lost_dispatch_and_requires_separate_approval(self):
        self._exercise_release_service(software_only=False)

    def test_enrolled_release_service_publishes_before_any_ceremony(self):
        self.independent_software_acceptance()
        self._exercise_release_service(software_only=True)

    def _exercise_release_service(self, *, software_only):
        origin = "https://delivery.example/"
        public = self.root / "https"
        public.mkdir()
        intake = self.root / "intake"
        intake.mkdir(mode=0o700)
        if not software_only:
            wallet.write_json(self.root / "ceremony.json", {"source": self.source, "tree": self.tree})
        generation = self.root / "software-handoff" / ("1" * 64)
        generation.parent.mkdir(mode=0o700)
        generation.mkdir(mode=0o700)
        archive = generation / (production.TAG + "-" + generation.name + ".zip")
        with ZipFile(archive, "w") as package:
            for asset in self.assets.iterdir():
                package.write(asset, asset.name)
        inputs = {"approved_source": self.source, "archive_url": origin + archive.name,
                  "archive_sha256": production.delivery.checksum(archive)}
        wallet.write_json(generation / "stage-request.json", {
            "repository": production.delivery.REPO, "workflow": operation.STAGE, "ref": operation.REF,
            "inputs": inputs, "valid_until": 30,
        })
        approved = {"id": 11, "name": operation.ENVIRONMENT}
        run = {"id": 17, "event": "workflow_dispatch", "head_branch": operation.REF, "head_sha": self.source,
               "path": ".github/workflows/" + operation.STAGE, "display_title": operation._title(operation.STAGE, inputs),
               "head_repository": {"full_name": production.delivery.REPO},
               "repository": {"full_name": production.delivery.REPO}, "status": "completed", "conclusion": "success",
               "actor": {"id": 5}, "triggering_actor": {"id": 5}}
        environment = None
        recent = []
        reviewer = 5
        submitted = []
        published = None

        def api(path, *, optional=False):
            if path == "environments/" + operation.ENVIRONMENT:
                return environment
            if path.startswith("actions/workflows/"):
                return {"workflow_runs": recent}
            rows = {
                "releases/tags/" + production.TAG: published,
                f"environments/{operation.ENVIRONMENT}/variables/SOVEREIGN_PUBLICATION_POLICY_PIN": {"value": self.pin},
                f"environments/{operation.ENVIRONMENT}/variables/SOVEREIGN_PUBLIC_STAGING_ORIGIN": {"value": origin},
                "git/ref/heads/" + operation.REF: {"object": {"type": "commit", "sha": self.source}},
                "git/commits/" + self.source: {"tree": {"sha": self.tree}},
                f"compare/{self.source}...main": {"merge_base_commit": {"sha": self.source}},
                "actions/runs/17": run,
                "actions/runs/17/approvals": [{"state": "approved", "user": {"id": reviewer}, "environments": [approved]}],
                "actions/runs/17/artifacts?per_page=100": {"artifacts": [
                    {"name": production.ARTIFACT, "id": 41, "expired": False, "digest": "sha256:" + "2" * 64}
                ]},
            }
            return rows[path]

        def dispatch(workflow, arguments):
            submitted.append((workflow, arguments))
            return None

        def receive(identifier, digest, source, output):
            self.assertEqual((identifier, digest, source), (41, "2" * 64, self.source))
            copytree(self.assets, output)
            return 17

        def fetch_published(source, tree, pin, destination):
            self.assertEqual((source, tree, pin), (self.source, self.tree, self.pin))
            copytree(self.assets, destination)
            return published

        def service():
            return operation.ReleaseOperation(self.root, self.source, self.tree, public, api=api, dispatch=dispatch,
                                              receive=receive, clock=lambda: 25, software_only=software_only,
                                              fetch_published=fetch_published)

        with self.assertRaisesRegex(ValueError, "enrolled environment"):
            service().advance()
        self.assertFalse(submitted)
        self.assertEqual(list(public.iterdir()), [])
        environment = approved | {"protection_rules": [
            {"type": "required_reviewers", "prevent_self_review": True, "reviewers": [{"type": "User", "reviewer": {"id": 6}}]}
        ]}
        self.assertEqual(service().advance(), "stage_pending")
        self.assertEqual(service().advance(), "stage_pending")
        self.assertEqual(submitted, [(operation.STAGE, inputs)])
        recent.append(run)
        with self.assertRaisesRegex(ValueError, "independent enrolled deployment approval"):
            service().advance()
        self.assertFalse((intake / "stage-pins.json").exists())
        reviewer = 6
        if software_only:
            publisher = service()
            self.assertEqual(publisher.advance(), "publication_pending")
            self.assertEqual(service().advance(), "publication_pending")
            self.assertEqual(submitted, [(operation.STAGE, inputs), (operation.PUBLISH, {
                "approved_source": self.source, "artifact_id": "41", "artifact_sha256": "2" * 64,
            })])
            self.assertFalse((self.root / "ceremony.json").exists())
            self.assertFalse((intake / "stage-pins.json").exists())
            published = {"id": 95, "draft": False}
            self.assertEqual(service().advance(), "software_released")
            self.assertEqual(wallet.read_json(self.root / "release-operation" / "software-release.json"), published)
            return
        self.assertEqual(service().advance(), "awaiting_independent_genesis_pins")
        pins = {"source": self.source, "tree": self.tree, "publication_policy": self.pin,
                "genesis_review": codec.digest("disposable", "genesis"), "opening_witness": codec.digest("disposable", "opening"),
                "current_witness": codec.digest("disposable", "current")}
        wallet.write_json(intake / "genesis-pins.json", pins)
        self.assertEqual(service().advance(), "stage_verified")
        self.assertEqual(wallet.read_json(intake / "stage-pins.json"),
                         pins | {"staged_artifact_id": 41, "staged_artifact_sha256": "2" * 64})
        self.assertEqual((public / archive.name).read_bytes(), archive.read_bytes())
        self.assertEqual(service().advance(), "awaiting_founder_decisions")
        self.assertEqual(submitted, [(operation.STAGE, inputs)])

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
               "head_repository": common, "repository": common, "event": "workflow_dispatch",
               "path": ".github/workflows/production-stage.yml", "head_branch": "release/" + production.TAG}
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

    def test_downloaded_release_requires_immutability_exact_source_and_every_signed_byte(self):
        files = sorted(self.assets.iterdir())
        entry = {"id": 83, "name": production.TITLE, "tag_name": production.TAG, "prerelease": False,
                 "draft": False, "immutable": True, "target_commitish": self.source,
                 "published_at": "1970-01-01T00:00:25Z"}
        target = {"object": {"type": "commit", "sha": self.source}}
        rows = [{"id": identifier, "name": path.name, "state": "uploaded", "size": path.stat().st_size,
                 "digest": production.delivery.digest_value(path)} for identifier, path in enumerate(files, 1)]
        payloads = {row["id"]: file.read_bytes() for row, file in zip(rows, files)}

        def download(*args, stdout, timeout):
            self.assertEqual(args[:3], ("api", "-H", "Accept: application/octet-stream"))
            stdout.write(payloads[int(args[3].rsplit("/", 1)[1])])

        def verify():
            return production.verify_published(self.assets, self.source, self.tree, self.pin)

        with patch.object(production.delivery, "api", return_value=None):
            self.assertIsNone(verify())
        with patch.object(production.delivery, "api", side_effect=[entry | {"immutable": False}, target]):
            with self.assertRaisesRegex(ValueError, "official immutable release"):
                verify()
        with patch.object(production.delivery, "api", side_effect=[entry, {"object": {"sha": self.tree, "type": "commit"}}]):
            with self.assertRaisesRegex(ValueError, "enrolled source"):
                verify()
        with patch.object(production.delivery, "api", side_effect=[entry | {"published_at": "1970-01-01T00:00:30Z"}, target]):
            with self.assertRaisesRegex(ValueError, "approval window"):
                verify()
        with patch.object(production.delivery, "api", side_effect=[entry, target, [rows[:-1]]]):
            with self.assertRaisesRegex(ValueError, "asset inventory"):
                verify()
        with patch.object(production.delivery, "api", side_effect=[entry, target, [rows]]), \
                patch.object(production.delivery, "gh", side_effect=download) as readback:
            receipt = verify()
        self.assertEqual(readback.call_count, len(files))
        self.assertEqual(receipt["manifest_sha256"], self.digest("release-manifest.json"))
        payloads[1] = b"x" * len(payloads[1])
        with patch.object(production.delivery, "api", side_effect=[entry, target, [rows]]), \
                patch.object(production.delivery, "gh", side_effect=download):
            with self.assertRaisesRegex(ValueError, "downloaded official release"):
                verify()

    def test_official_software_download_works_without_any_ci_stage(self):
        self.independent_software_acceptance()
        entry = {"id": 83, "name": production.TITLE, "tag_name": production.TAG, "prerelease": False,
                 "draft": False, "immutable": True, "target_commitish": self.source,
                 "published_at": "1970-01-01T00:00:25Z"}
        target = {"object": {"type": "commit", "sha": self.source}}
        payloads = {identifier: path for identifier, path in enumerate(self.assets.iterdir(), 1)}
        rows = [{"id": identifier, "name": path.name, "state": "uploaded", "size": path.stat().st_size,
                 "digest": production.delivery.digest_value(path)} for identifier, path in payloads.items()]
        destination = self.root / "download"

        paths = {
            f"releases/tags/{production.TAG}": entry,
            f"git/ref/tags/{production.TAG}": target,
            "releases/83/assets?per_page=100&page=1": rows,
        }
        contents = {path.name: path.read_bytes() for path in payloads.values()}

        def response(url, hosts):
            if url.startswith("https://api.github.com/"):
                self.assertEqual(hosts, {"api.github.com"})
                return BytesIO(json.dumps(paths[url.split(production.delivery.REPO + "/", 1)[1]]).encode())
            self.assertIn("github.com", hosts)
            return BytesIO(contents[url.rsplit("/", 1)[1]])

        with patch.object(production, "_response", side_effect=response) as reads, \
                patch.object(production.delivery, "gh", side_effect=AssertionError("public readback needs no credential")):
            receipt = production.fetch_published(self.source, self.tree, self.pin, destination)
        self.assertEqual(receipt["manifest_sha256"], self.digest("release-manifest.json"))
        self.assertEqual({path.name: path.read_bytes() for path in destination.iterdir()},
                         contents)
        self.assertEqual(reads.call_count, 3 + len(contents))

    def test_read_only_stage_produces_exact_verified_public_files(self):
        with BytesIO() as archive:
            with ZipFile(archive, "w") as package:
                for file in self.assets.iterdir():
                    package.write(file, file.name)
            zipped = archive.getvalue()
        origin = "https://release-input.invalid"
        url = origin + "/staging.zip"
        approved_digest = sha256(zipped).hexdigest()
        output = self.root / "verified-delivery"
        with patch.dict("os.environ", {"GITHUB_EVENT_NAME": "workflow_dispatch"}), \
                patch.object(production.delivery, "canonical_release_source", return_value=self.source), \
                patch.object(production.delivery, "git", return_value=self.tree), \
                patch.object(production.delivery, "gate", return_value=self.runs), \
                patch.object(production, "time", return_value=25) as clock, \
                patch.object(production_staging, "_response", side_effect=lambda *args: BytesIO(zipped)) as fetch:
            with self.assertRaisesRegex(ValueError, "enrolled public HTTPS origin"):
                production_staging.stage("https://other.invalid/delivery.zip", origin, approved_digest,
                                         self.source, self.pin, output)
            fetch.assert_not_called()
            with self.assertRaisesRegex(ValueError, "approved SHA-256"):
                production_staging.stage(url, origin, "c" * 64, self.source, self.pin, output)
            self.assertFalse(output.exists())
            clock.return_value = 30
            with self.assertRaisesRegex(ValueError, "validity window"):
                production_staging.stage(url, origin, approved_digest, self.source, self.pin, output)
            self.assertFalse(output.exists())
            clock.return_value = 25
            production_staging.stage(url, origin, approved_digest, self.source, self.pin, output)
        self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()},
                         {p.name: p.read_bytes() for p in self.assets.iterdir()})


if __name__ == "__main__":
    unittest.main()
