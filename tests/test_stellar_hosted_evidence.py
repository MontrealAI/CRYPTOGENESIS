from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
import json

from qualification import stellar_hosted_evidence as hosted


class HostedEvidenceTests(TestCase):
    def test_read_only_pr_and_wrong_repository_or_revision_cannot_become_canonical(self):
        source, rid = "1" * 40, 71
        repo = {"full_name": hosted.REPO}
        valid = {"id": rid, "head_sha": source, "head_branch": "main", "status": "completed",
                 "conclusion": "success", "path": hosted.WORKFLOW, "repository": repo, "head_repository": repo}
        for event in ("workflow_dispatch", "push"):
            with patch.object(hosted, "api", return_value={**valid, "event": event}):
                self.assertEqual(hosted._run(source, rid)["id"], rid)
        for change in ({"event": "pull_request"}, {"head_branch": "candidate"}, {"head_sha": "2" * 40},
                       {"head_repository": {"full_name": "sample/other"}}, {"conclusion": "cancelled"}):
            with patch.object(hosted, "api", return_value={**valid, "event": "push", **change}):
                with self.assertRaisesRegex(ValueError, "canonical"):
                    hosted._run(source, rid)

    def test_job_list_cannot_substitute_a_pr_or_a_missing_campaign(self):
        source, rid = "1" * 40, 71
        names = [*(f"Valueless successor {case}" for case in hosted.gate.CASES), "register", "attest"]
        jobs = [dict(id=i, name=name, run_attempt=1, head_sha=source, run_id=rid, status="completed", conclusion="success",
                     html_url=f"https://github.com/{hosted.REPO}/actions/runs/{rid}/job/{i}")
                for i, name in enumerate(names, 1)]
        with patch.object(hosted, "api", return_value=[{"jobs": jobs}]):
            self.assertEqual(len(hosted._jobs(source, rid)), 9)
        for different in (jobs[:-1], [{**jobs[0], "head_sha": "2" * 40}, *jobs[1:]]):
            with patch.object(hosted, "api", return_value=[{"jobs": different}]):
                with self.assertRaises(ValueError):
                    hosted._jobs(source, rid)

    def test_signed_invocation_binding_rejects_another_run_and_uses_signed_attempt(self):
        invocation = f"https://github.com/{hosted.REPO}/actions/runs/71/attempts/2"
        statement = {"predicateType": "https://slsa.dev/provenance/v1",
                     "predicate": {"runDetails": {"metadata": {"invocationId": invocation}}}}
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "statement.json"
            target.write_text(json.dumps({"dsseEnvelope": {"payload": b64encode(json.dumps(statement).encode()).decode()}}))
            self.assertEqual(hosted._authenticated_run(target, 71), 2)
            with self.assertRaisesRegex(ValueError, "different workflow run"):
                hosted._authenticated_run(target, 17)

    def test_allowlisted_member_extraction_rejects_extra_file_before_writing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for extra in (False, True):
                archive, target = root / f"archive-{extra}.zip", root / "SS-04.json"
                with ZipFile(archive, "w") as zipped:
                    zipped.writestr(target.name, b"{}")
                    if extra:
                        zipped.writestr("unrelated", b"extra")
                if extra:
                    with self.assertRaisesRegex(ValueError, "one regular"):
                        hosted._extract(archive, target)
                    self.assertFalse(target.exists())
                else:
                    hosted._extract(archive, target)
                    self.assertEqual(target.read_bytes(), b"{}")
                    target.unlink()
