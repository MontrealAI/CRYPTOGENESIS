"""Fail-closed successor qualification bounds with deterministic Actions fixtures."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qualification import successor_qualification as qualification
from qualification.repository_release_identity import RepositoryReleaseIdentity


class SuccessorQualificationTests(TestCase):
    source = "1" * 40
    tree = "2" * 40
    base = qualification.FROZEN_SOURCE
    head = "3" * 40
    prospective = "4" * 40
    digest = "5" * 64

    def test_missing_or_duplicate_run_choices_fail_before_api_access(self):
        identity = RepositoryReleaseIdentity("sovereign-v1.1.0")
        with patch.object(qualification.D, "api") as api:
            for selected in (None, {}, dict.fromkeys(qualification.REQUIRED, 12)):
                with self.subTest(selected=selected), self.assertRaisesRegex(ValueError, "distinct exact successor"):
                    qualification.qualify(Path("."), self.source, self.tree, selected, identity=identity,
                                          wheel_sha256=self.digest, macos_sha256=self.digest)
            api.assert_not_called()

    def test_run_requires_successful_complete_latest_attempt_with_exact_provenance(self):
        repository = {"full_name": qualification.D.REPO}
        path = ".github/workflows/" + qualification.CAPACITY + ".yml"
        run = {"id": 42, "path": path, "head_sha": self.source, "head_branch": "main",
               "event": "workflow_dispatch", "html_url": qualification.PREFIX + "42", "status": "completed",
               "conclusion": "success", "repository": repository, "head_repository": repository, "run_attempt": 3}
        job = {"id": 71, "name": "qualify-local", "run_id": 42, "run_attempt": 3, "head_sha": self.source,
               "status": "completed", "conclusion": "success", "html_url": qualification.PREFIX + "42/job/71"}
        selected = (42, qualification.CAPACITY, self.source, "main", "workflow_dispatch", ("qualify-local",))
        listed = [{"workflow_runs": [run]}]
        with patch.object(qualification.D, "api", side_effect=[run, listed, [{"jobs": [job]}]]):
            self.assertEqual(qualification.successful_run(*selected)["jobs"][0]["id"], 71)
        superseded = [{"workflow_runs": [run, {**run, "id": 43, "conclusion": "failure"}]}]
        with patch.object(qualification.D, "api", side_effect=[run, superseded]):
            with self.assertRaisesRegex(ValueError, "superseded successor run"):
                qualification.successful_run(*selected)
        for wrong in ({"conclusion": "failure"}, {"head_sha": self.head}, {"head_branch": "foreign"}, {"path": ""}):
            with self.subTest(run=wrong), patch.object(qualification.D, "api", return_value={**run, **wrong}):
                with self.assertRaisesRegex(ValueError, "unsuccessful successor run"):
                    qualification.successful_run(*selected)
        for wrong in ({"run_attempt": 2}, {"conclusion": "skipped"}, {"head_sha": self.head}, {"name": "unrelated"}):
            with self.subTest(job=wrong), patch.object(qualification.D, "api",
                                                     side_effect=[run, listed, [{"jobs": [{**job, **wrong}]}]]):
                with self.assertRaisesRegex(ValueError, "missing, stale or unsuccessful successor jobs"):
                    qualification.successful_run(*selected)

    def test_frozen_receipts_require_exact_merge_tree_and_rendered_commitment(self):
        parents = [self.base, self.head]
        comparison = {"schema": "sovereign.frozen-specification-review.v1",
                      "canonical_pre_integration": {"commit": self.base},
                      "head": self.head, "base": self.base, "prospective_merge": {
                          "tree": self.tree, "commit": self.prospective, "parents": parents},
                      "canonical_drift": [], "post_freeze_drift": [], "zero_drift": True,
                      "tracked_specification_zero_drift": True, "post_freeze_zero_drift": True,
                      "rendered_site": {"zero_drift": True, "changes": [], "candidate_files": 100,
                                        "baseline_files": 100, "candidate_sha256": self.digest,
                                        "baseline_sha256": self.digest}}
        self.assertEqual(self.prospective, qualification._frozen(
            comparison, self.source, self.tree, self.head, parents, prospective=True)["commit"])
        for wrong in ({"tree": self.head}, {"parents": []}):
            changed = {**comparison, "prospective_merge": {**comparison["prospective_merge"], **wrong}}
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "merge tree"):
                qualification._frozen(changed, self.source, self.tree, self.head, parents, prospective=True)
        with self.assertRaisesRegex(ValueError, "rendered bytes"):
            changed = {**comparison, "rendered_site": {**comparison["rendered_site"], "baseline_sha256": "0" * 64}}
            qualification._frozen(changed, self.source, self.tree, self.head, parents, prospective=True)

    def test_explicit_attempt_artifact_and_signed_digest_remain_bound(self):
        payload = b'{"source":"synthetic"}\n'
        run = {"id": 42, "attempt": 3}
        with TemporaryDirectory() as directory:
            def collect(source, runs, export, plan):
                self.assertEqual(self.source, source)
                self.assertEqual(runs, {qualification.CAPACITY: run})
                self.assertEqual(plan, {qualification.CAPACITY: {
                    "native-capacity-prequalification-attempt-3": ({"report.json": "report.json"}, None)}})
                (export / "report.json").write_bytes(payload)
                return [{"id": 54}]
            with patch.object(qualification.D, "collect_artifacts", side_effect=collect):
                documents, artifacts = qualification._run_receipt(Path(directory), self.source, run,
                    qualification.CAPACITY, {qualification.CAPACITY: {"report.json": "report.json"}})
        self.assertEqual(artifacts, [{"id": 54}])
        self.assertEqual(documents["report.json"], ({"source": "synthetic"}, qualification.sha256(payload).hexdigest()))
