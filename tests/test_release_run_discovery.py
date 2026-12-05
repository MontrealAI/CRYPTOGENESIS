from copy import deepcopy
from subprocess import CalledProcessError, CompletedProcess, TimeoutExpired
import unittest
from unittest.mock import patch

from qualification import testnet_prerelease as release


class ReleaseMetadataReadTests(unittest.TestCase):
    route = "actions/runs/47525164210"
    timeout_error = (f'Get "https://api.github.com/repos/{release.REPO}/{route}": '
                     "read tcp 192.0.2.1:1234->192.0.2.2:443: read: connection timed out")

    def test_reads_repeat_the_exact_request_after_transport_failure(self):
        failure = CalledProcessError(1, ["gh"], output='[{"partial":', stderr=self.timeout_error)
        result = CompletedProcess(["gh"], 0, stdout='[{"id":47525164210}]')
        with patch.object(release, "gh", side_effect=[failure, result]) as gh, patch.object(release, "sleep") as sleep:
            self.assertEqual(release.api(self.route, pages=True), [{"id": 47525164210}])
        self.assertEqual(gh.call_count, 2)
        first, second = gh.call_args_list
        self.assertEqual(first, second)
        self.assertEqual(first.args[-3:], (f"repos/{release.REPO}/{self.route}", "--paginate", "--slurp"))
        self.assertEqual(first.kwargs["timeout"], release.API_READ_TIMEOUT_SECONDS)
        sleep.assert_called_once_with(1)

    def test_read_has_a_bounded_timeout_and_retry_budget(self):
        with patch.object(release, "gh", side_effect=TimeoutExpired(["gh"], 45)) as gh, \
                patch.object(release, "sleep") as sleep, self.assertRaisesRegex(RuntimeError, "time budget"):
            release.api(self.route)
        self.assertEqual(gh.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2])

    def test_http_errors_and_mutations_do_not_repeat(self):
        for method, issue in (("GET", "gh: API rate limit exceeded (HTTP 429)"),
                              ("GET", "gh: permission denied (HTTP 403)"),
                              ("GET", "gh: service unavailable (HTTP 503)"),
                              ("POST", self.timeout_error), ("PATCH", self.timeout_error)):
            with self.subTest(method=method, issue=issue), patch.object(release, "gh", side_effect=(
                CalledProcessError(1, ["gh"], stderr=issue)
            )) as gh, patch.object(release, "sleep") as sleep, self.assertRaises(RuntimeError):
                release.api(self.route, method=method)
                gh.assert_called_once()
                sleep.assert_not_called()

    def test_missing_optional_response_and_invalid_json_do_not_repeat(self):
        with patch.object(release, "gh", side_effect=CalledProcessError(
            1, ["gh"], stderr="gh: not found (HTTP 404)"
        )) as gh, patch.object(release, "sleep") as sleep:
            self.assertIsNone(release.api(self.route, optional=True))
            gh.assert_called_once()
            sleep.assert_not_called()
        with patch.object(release, "gh", return_value=CompletedProcess(["gh"], 0, stdout="{")) as gh, \
                patch.object(release, "sleep") as sleep, self.assertRaises(ValueError):
            release.api(self.route)
        gh.assert_called_once()
        sleep.assert_not_called()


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
