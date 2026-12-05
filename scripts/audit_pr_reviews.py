"""Collect GitHub review evidence for an unchanged pull request without altering it."""

import argparse
from datetime import datetime, timezone
from http.client import HTTPException
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener


LOGIN = r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}"
REPO = r"[a-zA-Z0-9_.-]{1,100}"
SHA = r"[a-f0-9]{40}"
DECISIONS = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}
STATES = DECISIONS | {"COMMENTED", "PENDING"}
REPO_PERMISSIONS = {"admin", "write", "read", "none"}


class GitHubReadError(ValueError):
    def __init__(self, route, status):
        self.status = status
        super().__init__(f"GitHub HTTP {status} for {route}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class GitHubReads:
    def __init__(self, token=None):
        self.opener = build_opener(NoRedirect())
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "sovereign-pr-review-audit",
        }
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def get(self, route, query=""):
        url = f"https://api.github.com/{route}{query}"
        request = Request(url, headers=self.headers, method="GET")
        try:
            with self.opener.open(request, timeout=15) as response:
                data = json.load(response)
                has_next = bool(re.search(r';\s*rel="next"', response.headers.get("Link", "")))
                return data, has_next
        except HTTPError as exc:
            exc.close()
            raise GitHubReadError(route, exc.code) from None
        except (HTTPException, OSError, ValueError):
            raise ValueError(f"GitHub read failed for {route}") from None

    def read(self, route, *, pages=False):
        if not pages:
            return self.get(route)[0]

        results = []
        for page in range(1, 101):
            data, has_next = self.get(route, f"?per_page=100&page={page}")
            results.append(data)
            if not has_next:
                return results
        raise ValueError(f"GitHub pagination limit reached for {route}")


def matching(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def account(record):
    if record is None:
        return None
    require(type(record["id"]) is int and record["id"] > 0, "invalid GitHub account ID")
    require(matching(record["login"], LOGIN + r"(?:\[bot\])?"), "invalid GitHub account login")
    require(matching(record["type"], r"[A-Za-z]{1,32}"), "invalid GitHub account type")
    return {field: record[field] for field in ("id", "login", "type")}


def pr_identity(record, repository, number):
    head, base = record["head"], record["base"]
    require(record["number"] == number and base["repo"]["full_name"].lower() == repository.lower(),
            "GitHub returned another pull request")
    require(matching(head["sha"], SHA) and matching(base["sha"], SHA), "invalid GitHub PR revision")
    require(record["state"] in {"open", "closed"} and matching(base["ref"], r"[^\x00-\x20\x7f]+"),
            "invalid GitHub PR state or base ref")
    author = account(record["user"])
    require(author is not None, "pull request author unavailable")
    return {
        "number": number,
        "state": record["state"],
        "head": head["sha"],
        "base": {"commit": base["sha"], "ref": base["ref"]},
        "author": author,
    }


def review_record(review, pr, web_url):
    review_id, state, commit = review["id"], review["state"], review["commit_id"]
    require(type(review_id) is int and review_id > 0 and state in STATES, "invalid GitHub review")
    require(commit is None or matching(commit, SHA), "invalid GitHub review revision")
    reviewer, author = account(review["user"]), pr["author"]
    author_conflict = None
    if reviewer is not None:
        author_conflict = (reviewer["id"] == author["id"]
                           or reviewer["login"].lower() == author["login"].lower())
    return {
        "id": review_id,
        "url": f"{web_url}#pullrequestreview-{review_id}",
        "reviewer": reviewer,
        "state": state,
        "commit": commit,
        "head_match": "UNKNOWN" if commit is None else ("EXACT" if commit == pr["head"] else "OTHER"),
        "stale_approval": state == "APPROVED" and commit is not None and commit != pr["head"],
        "author_conflict": author_conflict,
        "project_authority": "UNVERIFIED",
        "independence": "AUTHOR_CONFLICT" if author_conflict else "UNVERIFIED",
    }


def reviewer_permission(read, repo_route, reviewer):
    try:
        result = read(f"{repo_route}/collaborators/{reviewer['login']}/permission")
    except GitHubReadError as exc:
        if exc.status not in {401, 403, 404}:
            raise
        return {"status": "UNAVAILABLE", "http_status": exc.status}
    observed = account(result["user"])
    require(observed == reviewer and result["permission"] in REPO_PERMISSIONS,
            "GitHub collaborator permission did not identify the reviewed account")
    return {"status": "OBSERVED", "permission": result["permission"]}


def audit(read, repository, number, expected_head=None):
    owner, separator, name = repository.partition("/")
    require(separator and matching(owner, LOGIN) and matching(name, REPO) and name not in {".", ".."},
            "expected a GitHub OWNER/REPO")
    require(type(number) is int and number > 0, "expected a positive pull request number")
    require(expected_head is None or matching(expected_head, SHA),
            "expected a full lowercase 40-character commit SHA")

    repo_route = f"repos/{repository}"
    route = f"{repo_route}/pulls/{number}"
    web_url = f"https://github.com/{repository}/pull/{number}"
    pr = pr_identity(read(route), repository, number)
    require(expected_head is None or pr["head"] == expected_head,
            f"pull request head differs from the supplied SHA (observed {pr['head']}, expected {expected_head})")

    reviews, ids, latest = [], set(), {}
    for page in read(f"{route}/reviews", pages=True):
        require(isinstance(page, list), "invalid GitHub reviews page")
        for item in page:
            review = review_record(item, pr, web_url)
            require(review["id"] not in ids, "duplicate GitHub review ID")
            ids.add(review["id"])
            reviews.append(review)
            if review["reviewer"] is not None and review["state"] in DECISIONS:
                latest[review["reviewer"]["id"]] = review["id"]

    pending = {"users": [], "teams": []}
    for page in read(f"{route}/requested_reviewers", pages=True):
        require(isinstance(page["users"], list) and isinstance(page["teams"], list),
                "invalid GitHub pending requests page")
        pending["users"].extend(account(user) for user in page["users"])
        for team in page["teams"]:
            require(type(team["id"]) is int and team["id"] > 0 and matching(team["slug"], r"[\w-]+"),
                    "invalid GitHub team identity")
            pending["teams"].append({"id": team["id"], "slug": team["slug"]})

    for review in reviews:
        reviewer = review["reviewer"]
        is_latest = reviewer is not None and latest.get(reviewer["id"]) == review["id"]
        review["latest_account_decision"] = is_latest
        review["repository_access"] = {"status": "NOT_QUERIED"}
        if (is_latest and review["state"] == "APPROVED" and review["head_match"] == "EXACT"
                and review["author_conflict"] is False and reviewer["type"] == "User"
                and matching(reviewer["login"], LOGIN)):
            review["repository_access"] = reviewer_permission(read, repo_route, reviewer)

    require(pr_identity(read(route), repository, number) == pr, "pull request identity changed during the audit")
    return {
        "schema": "sovereign.pr-review-audit.v1",
        "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repository": repository,
        "pull_request_url": web_url,
        "pull_request": pr,
        "expected_head": expected_head,
        "pending_requests": pending,
        "reviews": reviews,
        "release_acceptance": "UNVERIFIED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", metavar="OWNER/REPO")
    parser.add_argument("number", type=int, metavar="PR_NUMBER")
    parser.add_argument("--expected-head", metavar="FULL_SHA")
    args = parser.parse_args()
    client = GitHubReads(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    try:
        record = audit(client.read, args.repository, args.number, args.expected_head)
    except (KeyError, TypeError, AttributeError):
        print("Review evidence unavailable. GitHub returned an unexpected response.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Review evidence unavailable. {exc}", file=sys.stderr)
        return 1
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
