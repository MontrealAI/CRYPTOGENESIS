from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch

from scripts.audit_pr_reviews import GitHubReadError, GitHubReads, NoRedirect, audit


REPO = "MontrealAI/CRYPTOGENESIS"
REPO_ROUTE = f"repos/{REPO}"
PR_ROUTE = f"{REPO_ROUTE}/pulls/67"
HEAD = "a" * 40
BASE = "b" * 40
AUTHOR = {"id": 101, "login": "MontrealAI", "type": "User"}
REVIEWER = {"id": 205, "login": "enrolled-account", "type": "User"}


def review(number, state, user=REVIEWER, commit=HEAD):
    return {"id": number, "state": state, "user": user, "commit_id": commit}


class ReviewAuditTests(unittest.TestCase):
    def setUp(self):
        self.pr = {
            "number": 67,
            "state": "open",
            "head": {"sha": HEAD},
            "base": {"sha": BASE, "ref": "main", "repo": {"full_name": REPO}},
            "user": AUTHOR,
        }
        self.responses = {
            PR_ROUTE: self.pr,
            f"{PR_ROUTE}/reviews": [[]],
            f"{PR_ROUTE}/requested_reviewers": [{
                "users": [REVIEWER], "teams": [{"id": 8, "slug": "release-security"}],
            }],
            f"{REPO_ROUTE}/collaborators/{REVIEWER['login']}/permission": {
                "user": REVIEWER, "permission": "write",
            },
        }

    def read(self, route, *, pages=False):
        self.assertEqual(pages, route in (f"{PR_ROUTE}/reviews", f"{PR_ROUTE}/requested_reviewers"))
        result = self.responses[route]
        if isinstance(result, Exception):
            raise result
        return deepcopy(result)

    def test_records_current_stale_and_author_approval_and_pending_requests(self):
        renamed_author = {**AUTHOR, "login": "renamed-author"}
        self.responses[f"{PR_ROUTE}/reviews"] = [
            [review(1, "APPROVED", commit=BASE), review(2, "APPROVED", renamed_author)],
            [review(3, "APPROVED"), review(4, "COMMENTED"),
             review(5, "APPROVED", None, None)],
        ]

        result = audit(self.read, REPO, 67, HEAD)

        self.assertEqual(result["pull_request"]["head"], HEAD)
        self.assertEqual(result["pull_request"]["base"], {"commit": BASE, "ref": "main"})
        self.assertEqual(result["release_acceptance"], "UNVERIFIED")
        previous, author, current, comment, unknown = result["reviews"]
        self.assertTrue(previous["stale_approval"])
        self.assertFalse(previous["latest_account_decision"])
        self.assertTrue(author["author_conflict"])
        self.assertEqual(author["independence"], "AUTHOR_CONFLICT")
        self.assertTrue(current["latest_account_decision"])
        self.assertEqual(current["head_match"], "EXACT")
        self.assertEqual(current["repository_access"], {"status": "OBSERVED", "permission": "write"})
        self.assertEqual(current["project_authority"], "UNVERIFIED")
        self.assertEqual(current["independence"], "UNVERIFIED")
        self.assertFalse(comment["latest_account_decision"])
        self.assertIsNone(unknown["author_conflict"])
        self.assertEqual(unknown["head_match"], "UNKNOWN")
        self.assertEqual(result["pending_requests"], self.responses[f"{PR_ROUTE}/requested_reviewers"][0])

    def test_adverse_decision_and_account_conflict_preclude_access_inference(self):
        same_login = {**AUTHOR, "id": 777, "login": "montrealai"}
        bot = {"id": 1001, "login": "automation[bot]", "type": "Bot"}
        for state in ("CHANGES_REQUESTED", "DISMISSED"):
            with self.subTest(state=state):
                self.responses[f"{PR_ROUTE}/reviews"] = [[
                    review(1, "APPROVED"), review(2, state), review(3, "APPROVED", same_login),
                    review(4, "APPROVED", bot),
                ]]
                former, adverse, author, automation = audit(self.read, REPO, 67)["reviews"]
                self.assertFalse(former["latest_account_decision"])
                self.assertTrue(adverse["latest_account_decision"])
                self.assertTrue(author["author_conflict"])
                self.assertEqual(automation["independence"], "UNVERIFIED")
                for row in (former, adverse, author, automation):
                    self.assertEqual(row["repository_access"], {"status": "NOT_QUERIED"})

    def test_permission_denial_reports_unavailable_but_missing_core_evidence_fails(self):
        self.responses[f"{PR_ROUTE}/reviews"] = [[review(1, "APPROVED")]]
        route = f"{REPO_ROUTE}/collaborators/{REVIEWER['login']}/permission"
        self.responses[route] = GitHubReadError(route, 403)
        current = audit(self.read, REPO, 67)["reviews"][0]
        self.assertEqual(current["repository_access"], {"status": "UNAVAILABLE", "http_status": 403})
        self.assertEqual(current["project_authority"], "UNVERIFIED")

        route = f"{PR_ROUTE}/requested_reviewers"
        self.responses[route] = GitHubReadError(route, 403)
        with self.assertRaises(GitHubReadError):
            audit(self.read, REPO, 67)

    def test_wrong_or_moving_identity_and_duplicate_evidence_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "differs"):
            audit(self.read, REPO, 67, BASE)

        def moving_head(route, *, pages=False):
            result = self.read(route, pages=pages)
            if route.endswith("/requested_reviewers"):
                self.pr["base"]["sha"] = "c" * 40
            return result

        with self.assertRaisesRegex(ValueError, "changed during"):
            audit(moving_head, REPO, 67, HEAD)
        self.responses[f"{PR_ROUTE}/reviews"] = [[review(1, "APPROVED")], [review(1, "APPROVED")]]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit(self.read, REPO, 67, HEAD)

    def test_invalid_scope_does_not_read_and_pagination_uses_fixed_routes(self):
        with self.assertRaisesRegex(ValueError, "GitHub OWNER/REPO"):
            audit(self.read, "owner/../repo", 67)
        with self.assertRaisesRegex(ValueError, "positive"):
            audit(self.read, REPO, -1)
        with self.assertRaisesRegex(ValueError, "full lowercase"):
            audit(self.read, REPO, 67, "abc")

        client = GitHubReads()
        route = f"{PR_ROUTE}/reviews"
        first, second = BytesIO(b'["one"]'), BytesIO(b'["two"]')
        first.headers = {"Link": '<https://redirect.invalid/other>; rel="next"'}
        second.headers = {}
        with patch.object(client.opener, "open", side_effect=[first, second]) as get:
            self.assertEqual(client.read(route, pages=True), [["one"], ["two"]])
        requests = [call.args[0] for call in get.call_args_list]
        self.assertEqual([request.get_method() for request in requests], ["GET", "GET"])
        self.assertEqual([request.full_url for request in requests], [
            f"https://api.github.com/{route}?per_page=100&page=1",
            f"https://api.github.com/{route}?per_page=100&page=2",
        ])
        self.assertTrue(any(isinstance(handler, NoRedirect) for handler in client.opener.handlers))
