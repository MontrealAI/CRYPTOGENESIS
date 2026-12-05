from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from qualification import host_ceremony_source_admission as admission
from qualification.testnet_release_roster import JOBS


REPO = "MontrealAI/CRYPTOGENESIS"
SOURCE = "a" * 40
NEW_SOURCE = "b" * 40
BODY = {
    "number": 66,
    "state": "open",
    "base": {"repo": {"full_name": REPO}},
    "head": {"repo": {"full_name": REPO}, "ref": "research/example", "sha": SOURCE},
}


class CeremonySourceAdmission(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.event = Path(temporary.name) / "event.json"
        self.environ = {
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_EVENT_PATH": str(self.event),
            "GITHUB_REPOSITORY": REPO,
            "CEREMONY_HEAD": SOURCE,
            "GH_TOKEN": "fixture-token",
            "GITHUB_SHA": "c" * 40,
        }
        self.write_event(BODY)

    def write_event(self, pr):
        self.event.write_text(json.dumps({"number": 66, "pull_request": pr}), encoding="utf-8")

    def check_disposition(self, fetch, disposition, checkout=SOURCE):
        with self.assertRaises(admission.AdmissionError) as obtained:
            admission.admit(self.environ, checkout, fetch)
        self.assertEqual(obtained.exception.disposition, disposition)

    def test_admits_current_exact_head_without_using_the_merge_sha(self):
        fetch = Mock(return_value=BODY)
        result = admission.admit(self.environ, SOURCE, fetch)
        fetch.assert_called_once_with(REPO, 66, "fixture-token")
        self.assertEqual(result, {
            "disposition": "ADMITTED", "event": "pull_request", "source": SOURCE, "pull_request": 66, "fork": False,
        })

    def test_superseded_and_closed_are_distinct_from_unavailable_metadata(self):
        newer = deepcopy(BODY)
        newer["head"]["sha"] = NEW_SOURCE
        self.check_disposition(Mock(return_value=newer), "SUPERSEDED_SOURCE")
        self.check_disposition(Mock(return_value={**BODY, "state": "closed"}), "CLOSED_PULL_REQUEST")
        self.check_disposition(Mock(return_value={}), "API_UNAVAILABLE")
        self.check_disposition(Mock(return_value={**BODY, "number": 67}), "API_UNAVAILABLE")
        self.check_disposition(Mock(side_effect=admission.AdmissionError("API_UNAVAILABLE", "blocked")), "API_UNAVAILABLE")

    def test_ref_mismatch_is_not_evidence_of_a_superseded_source(self):
        different = deepcopy(BODY)
        different["head"]["ref"] = "research/other"
        different["head"]["sha"] = NEW_SOURCE
        self.check_disposition(Mock(return_value=different), "API_UNAVAILABLE")

    def test_fork_uses_base_repo_read_only_metadata(self):
        fork = deepcopy(BODY)
        fork["head"]["repo"]["full_name"] = "contributor/CRYPTOGENESIS"
        self.write_event(fork)
        fetch = Mock(return_value=fork)
        result = admission.admit(self.environ, SOURCE, fetch)
        self.assertTrue(result["fork"])
        fetch.assert_called_once_with(REPO, 66, "fixture-token")
        self.check_disposition(Mock(return_value=BODY), "API_UNAVAILABLE")

    def test_rejects_changed_checkout_or_event_before_network(self):
        fetch = Mock()
        self.check_disposition(fetch, "INVALID_SOURCE", NEW_SOURCE)
        self.environ["GITHUB_REPOSITORY"] = "contributor/CRYPTOGENESIS"
        self.check_disposition(fetch, "INVALID_SOURCE")
        self.environ["GITHUB_REPOSITORY"] = REPO
        self.environ["GITHUB_EVENT_NAME"] = "pull_request_target"
        self.check_disposition(fetch, "INVALID_SOURCE")
        fetch.assert_not_called()

    def test_push_and_manual_use_starting_sha_without_pr_api_access(self):
        fetch = Mock()
        for event in ("push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.environ["GITHUB_EVENT_NAME"] = event
                self.environ["GITHUB_SHA"] = SOURCE
                self.assertEqual(admission.admit(self.environ, SOURCE, fetch)["source"], SOURCE)
                self.environ["GITHUB_SHA"] = NEW_SOURCE
                self.check_disposition(fetch, "INVALID_SOURCE")
        fetch.assert_not_called()

    def test_only_canonical_provider_get_and_http_failures_fail_closed(self):
        with self.assertRaisesRegex(admission.AdmissionError, "token unavailable") as missing:
            admission.pull_request(REPO, 66, None)
        self.assertEqual(missing.exception.disposition, "API_UNAVAILABLE")
        for response_status in (200, 302, 401, 403, 404, 429, 503):
            with self.subTest(http_status=response_status):
                response = BytesIO(json.dumps(BODY).encode())
                response.status = response_status
                connection = Mock()
                connection.getresponse.return_value = response
                with patch.object(admission.http.client, "HTTPSConnection", return_value=connection) as provider:
                    if response_status == 200:
                        self.assertEqual(admission.pull_request(REPO, 66, "fixture-token"), BODY)
                    else:
                        with self.assertRaisesRegex(admission.AdmissionError, f"HTTP {response_status}") as error:
                            admission.pull_request(REPO, 66, "fixture-token")
                        self.assertEqual(error.exception.disposition, "API_UNAVAILABLE")
                provider.assert_called_once_with("api.github.com", timeout=15)
                self.assertEqual(connection.request.call_args.args, ("GET", "/repos/" + REPO + "/pulls/66"))
                connection.close.assert_called_once()

    def test_release_roster_requires_admission_and_all_seventeen_old_jobs(self):
        self.assertEqual(set(JOBS["host-ceremony"]), {"Admit exact cross-host source"} | {
            f"{label} validators and three witnesses / {count} validators / {role}"
            for label, count in (("Four", 4), ("Seven", 7))
            for role in [*(f"v{i}" for i in range(count)), "w0", "w1", "w2"]
        })
        self.assertEqual(len(JOBS["host-ceremony"]), 18)


if __name__ == "__main__":
    unittest.main()
