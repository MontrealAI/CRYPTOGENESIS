from copy import deepcopy
import unittest
from unittest.mock import patch

from qualification import testnet_prerelease as release


class OriginalCanonicalWorkflowTests(unittest.TestCase):
    sha = "a" * 40

    def material(self):
        prefix = f"https://github.com/{release.REPO}/actions/runs/"
        run = {"id": 71, "html_url": prefix + "71", "head_sha": self.sha, "head_branch": "main", "event": "push",
               "repository": {"full_name": release.REPO}, "head_repository": {"full_name": release.REPO},
               "path": ".github/workflows/qualification.yml", "status": "completed", "conclusion": "success", "run_attempt": 2}
        jobs = [{"id": i, "name": name, "head_sha": self.sha, "run_id": 71, "run_attempt": attempt,
                 "html_url": f"{prefix}71/job/{i}", "status": "completed", "conclusion": "success"}
                for i, name, attempt in ((70, "build", 1), (81, "test", 2))]
        checks = [{"details_url": j["html_url"], "head_sha": self.sha, "app": {"slug": "github-actions"}} for j in jobs]
        return run, jobs, checks

    def gate(self, run, jobs, checks):
        def read(route, *, pages=False):
            if route == f"commits/{self.sha}/check-runs?filter=all&per_page=100" and pages:
                return [{"check_runs": checks[:1]}, {"check_runs": checks[1:]}]
            if route == "actions/runs/71" and not pages:
                return run
            if route == "actions/runs/71/jobs?filter=latest&per_page=100" and pages:
                return [{"jobs": jobs[:1]}, {"jobs": jobs[1:]}]
            self.fail(f"unexpected GitHub resource {route}")
        with patch.object(release, "JOBS", {"qualification": ("build", "test")}), \
                patch.object(release, "WORKFLOWS", ("qualification",)), patch.object(release, "api", side_effect=read):
            return release.gate(self.sha)

    def test_exact_original_push_without_workflow_search_index(self):
        run, jobs, checks = self.material()
        checks += [{"details_url": "https://external.invalid/actions/runs/99/job/88", "head_sha": self.sha,
                    "app": {"slug": "github-actions"}}, {**checks[0], "app": {"slug": "unrelated"}}]
        outcome = self.gate(run, jobs, checks)["qualification"]
        self.assertEqual((outcome["id"], outcome["attempt"]), (71, 2))
        self.assertEqual([j["attempt"] for j in outcome["jobs"]], [1, 2])

    def test_reject_wrong_source_control_and_partial_or_failed_rosters(self):
        run, jobs, checks = self.material()
        for mutate in ({"head_sha": "b" * 40}, {"head_branch": "integration"}, {"event": "workflow_dispatch"},
                       {"path": ".github/workflows/elsewhere.yml"}, {"head_repository": {"full_name": "other/project"}},
                       {"conclusion": "failure"}, {"id": 72}):
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                self.gate({**run, **mutate}, jobs, checks)
        for changed in (jobs[:1], jobs + [jobs[0]], [{**jobs[0], "conclusion": "skipped"}, jobs[1]],
                        [{**jobs[0], "run_id": 10}, jobs[1]], [{**jobs[0], "head_sha": "b" * 40}, jobs[1]]):
            with self.subTest(jobs=changed), self.assertRaises(ValueError):
                self.gate(run, changed, checks)
        malformed = deepcopy(checks)
        for row in malformed:
            row["app"] = {"slug": "external"}
        with self.assertRaises(ValueError):
            self.gate(run, jobs, malformed)
