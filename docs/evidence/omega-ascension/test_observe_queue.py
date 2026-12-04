"""Fail-closed tests for live-evidence queue classifications."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from observe_queue import verify


class QueueObservationTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("queue-observation.json")
        self.observation = json.loads(path.read_text(encoding="utf-8"))
        self.candidate = self.observation["candidate_run"]
        self.stale = self.observation["compares"][0]["run_id"]

    def test_complete_observation_preserves_current_and_active_runs(self):
        receipt = verify(self.observation)
        self.assertEqual(receipt["pending_counts"], {
            "CURRENT_HEAD": 19, "SUPERSEDED_PENDING": 9, "MANUAL_REVIEW": 0,
        })
        superseded = receipt["superseded_pending_run_ids_for_operator_review"]
        self.assertNotIn(self.candidate, superseded)
        self.assertNotIn(receipt["active_run_ids"][0], superseded)

    def test_incomplete_queue_is_rejected(self):
        self.observation["pending"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            verify(self.observation)

    def test_missing_or_inconsistent_ancestry_requires_review(self):
        comparison = self.observation["compares"][0]
        for field, value in (("status", "diverged"), ("behind_by", 1), ("head", "a" * 40)):
            changed = deepcopy(self.observation)
            changed["compares"][0] = comparison | {field: value}
            receipt = verify(changed)
            self.assertNotIn(self.stale, receipt["superseded_pending_run_ids_for_operator_review"])
            self.assertEqual(receipt["pending_counts"]["MANUAL_REVIEW"], 1)

    def test_wrong_workflow_cannot_enter_queue(self):
        self.observation["pending"][0]["workflow_id"] += 1
        with self.assertRaisesRegex(ValueError, "reviewed workflow"):
            verify(self.observation)

    def test_run_that_advanced_is_rejected_as_pending(self):
        run = next(run for run in self.observation["pending"] if run["id"] == self.stale)
        run["status"] = "in_progress"
        with self.assertRaisesRegex(ValueError, "active or completed"):
            verify(self.observation)

    def test_changed_candidate_head_requires_new_candidate(self):
        pr = next(pr for pr in self.observation["pull_request_heads"] if pr["pr"] == 66)
        pr["head"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "no longer the current"):
            verify(self.observation)


if __name__ == "__main__":
    unittest.main()
