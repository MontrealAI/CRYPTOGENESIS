"""Classify a complete, captured SOVEREIGN hosted ceremony queue without mutating it."""

import argparse
import json
from pathlib import Path
import re


REPOSITORY = "MontrealAI/CRYPTOGENESIS"
WORKFLOW_ID = 436227295
OBSERVATION_SCHEMA = "sovereign.cross-host-queue-observation.v1"
RECEIPT_SCHEMA = "sovereign.cross-host-queue-receipt.v1"
COMMIT = re.compile(r"[a-f0-9]{40}")


def index(items, key):
    indexed = {}
    for item in items:
        value = item[key]
        if type(value) is not int or value < 1 or value in indexed:
            raise ValueError(f"invalid or duplicate {key} in snapshot")
        indexed[value] = item
    return indexed


def classify(run, current, comparison):
    """Classify conservatively using a fresh PR head and exact Git ancestry."""
    if current is None:
        return "MANUAL_REVIEW", "fresh associated PR identity missing"
    if current["state"] != "open" or current["head_branch"] != run["head_branch"]:
        return "MANUAL_REVIEW", "associated PR or branch no longer matches"
    head = current["head"]
    if not isinstance(head, str) or not COMMIT.fullmatch(head):
        return "MANUAL_REVIEW", "fresh PR head is absent or invalid"
    if head == run["head_sha"]:
        return "CURRENT_HEAD", "the queued run matches the current PR head"
    if (
        comparison is None
        or comparison["base"] != run["head_sha"]
        or comparison["head"] != head
        or comparison["status"] != "ahead"
        or type(comparison["ahead_by"]) is not int
        or comparison["ahead_by"] < 1
        or type(comparison["behind_by"]) is not int
        or comparison["behind_by"] != 0
    ):
        return "MANUAL_REVIEW", "strict ancestry to the current PR head not established"
    return "SUPERSEDED_PENDING", "the queued SHA is a strict ancestor of the current PR head"


def verify(observation):
    if (
        observation["schema"] != OBSERVATION_SCHEMA
        or observation["repository"] != REPOSITORY
        or observation["workflow_id"] != WORKFLOW_ID
        or observation["concurrency_group"] != "sovereign-hosted-ceremony"
    ):
        raise ValueError("unexpected repository, workflow or queue scope")
    active = index(observation["live"], "id")
    pending = index(observation["pending"], "id")
    if observation["pending_count"] != len(pending):
        raise ValueError("pending snapshot is incomplete")
    if len(active) > 1 or active.keys() & pending.keys():
        raise ValueError("active and pending observations disagree with one shared queue")
    for run in [*pending.values(), *active.values()]:
        if (
            run["workflow_id"] != WORKFLOW_ID
            or run["repository"] != REPOSITORY
            or not isinstance(run["head_sha"], str)
            or not COMMIT.fullmatch(run["head_sha"])
        ):
            raise ValueError("run does not belong to the exact reviewed workflow")
    if any(run["status"] != "in_progress" for run in active.values()):
        raise ValueError("active snapshot has a non-active run")
    candidate_run = observation["candidate_run"]
    candidate = pending.get(candidate_run) or active.get(candidate_run)
    if candidate is None or candidate["head_sha"] != observation["candidate_commit"]:
        raise ValueError("candidate run missing or bound to another SHA")

    heads = index(observation["pull_request_heads"], "pr")
    comparisons = index(observation["compares"], "run_id")
    classifications = []
    for run in sorted(pending.values(), key=lambda run: run["number"]):
        if run["status"] != "pending":
            raise ValueError("pending snapshot has an active or completed run")
        associated = run["pull_requests"]
        pr = associated[0] if len(associated) == 1 and type(associated[0]) is int else None
        if run["event"] != "pull_request" or run["head_repository"] != REPOSITORY:
            category, reason = "MANUAL_REVIEW", "different event or head repository"
        else:
            category, reason = classify(run, heads.get(pr), comparisons.get(run["id"]))
        if run["id"] == candidate_run and category != "CURRENT_HEAD":
            raise ValueError("candidate is no longer the current PR head")
        classifications.append({
            "run_id": run["id"],
            "run_number": run["number"],
            "pr": pr,
            "queued_head": run["head_sha"],
            "current_head": heads.get(pr, {}).get("head"),
            "category": category,
            "reason": reason,
        })

    candidate_row = next((row for row in classifications if row["run_id"] == candidate_run), None)
    return {
        "schema": RECEIPT_SCHEMA,
        "observed_at_toronto": observation["observed_at_toronto"],
        "repository": REPOSITORY,
        "candidate_commit": observation["candidate_commit"],
        "candidate_run": candidate_run,
        "candidate_status": candidate["status"],
        "active_run_ids": list(active),
        "pending_counts": {
            category: sum(row["category"] == category for row in classifications)
            for category in ("CURRENT_HEAD", "SUPERSEDED_PENDING", "MANUAL_REVIEW")
        },
        "current_pending_earlier_by_run_number": (
            [row["run_id"] for row in classifications
             if row["category"] == "CURRENT_HEAD" and row["run_number"] < candidate_row["run_number"]]
            if candidate_row else []
        ),
        "superseded_pending_run_ids_for_operator_review": [
            row["run_id"] for row in classifications if row["category"] == "SUPERSEDED_PENDING"
        ],
        "pending": classifications,
        "scope": "Read-only decision support. Run number is an observation, not a guarantee of execution order.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        with args.snapshot.open(encoding="utf-8") as stream:
            result = verify(json.load(stream))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(2, f"queue observation rejected: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
