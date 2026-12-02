"""Verify the separate policy, data-only staging and durable audit boundary."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis import continuity_research as continuity, research_quarantine as quarantine
from cryptogenesis import continuity_program as programs
from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import sha256


KNOWN = "1" * 64
UNKNOWN = "2" * 64
QUESTION = {
    "schema": continuity.TASK_SCHEMA, "id": "retained-checkpoint",
    "checks": [{"id": "independently-pinned", "units": 2}, {"id": "witness-quorum", "units": 2}],
    "requirements": [{"id": "continuity", "routes": [["independently-pinned", "witness-quorum"]]}],
    "budget": 4,
}
FACTS = {"independently-pinned": True, "witness-quorum": False}


class ResearchQuarantineTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name)
        self.state = self.base / "research"
        self.policy_file = self.base / "review-policy.json"
        self.policy = {
            "schema": quarantine.POLICY, "kind": quarantine.KIND, "scope": quarantine.PROFILE,
            "task": QUESTION, "facts": FACTS, "approved_generators": [KNOWN],
            "verifier_sources": quarantine.verifier_identity(), "qualification_limits": {},
        }
        self.policy_digest = self.write_policy(self.policy)
        self.task = continuity.Task.read(QUESTION)
        self.judgment = continuity.recommend(self.task, FACTS)["judgment"]

    def write_policy(self, policy):
        data = canonical(policy)
        self.policy_file.write_bytes(data)
        return sha256(data)

    def candidate(self, judgment=None, *, generator=KNOWN, policy=None):
        return quarantine.continuity_candidate(
            self.judgment if judgment is None else judgment,
            generator_sha256=generator, policy_sha256=policy or self.policy_digest,
        )

    def stage(self, *args, **kwargs):
        return quarantine.stage_candidate(self.state, self.candidate(*args, **kwargs), parent_cycle="3" * 64)

    def review(self, staged, *, pin=None):
        return quarantine.review_candidate(self.state, staged["stage_receipt"], self.policy_file,
                                           pin or self.policy_digest)

    def test_independent_review_and_cli_audit_of_retained_candidate(self):
        staged = self.stage()
        self.assertEqual(staged, self.stage())
        self.assertEqual(staged["state"], "quarantined")
        review = self.review(staged)
        self.assertEqual(review["decision"], "eligible-for-research-review")
        self.assertEqual(review["result"]["conclusion"], "refuted")
        self.assertFalse(review["approval_authority"])
        self.assertFalse(review["production_authority"])
        self.assertFalse(review["generator_origin_authenticated"])
        self.assertEqual(review["parent_cycle"], staged["parent_cycle"])
        self.assertEqual(review, self.review(staged))
        audit = subprocess.check_output([
            sys.executable, "-m", "cryptogenesis.research_quarantine", "--state", str(self.state),
            "verify", staged["stage_receipt"], review["review_receipt"], "--policy", str(self.policy_file),
            "--policy-sha256", self.policy_digest,
        ], timeout=10)
        self.assertEqual(json.loads(audit), review)

    def test_false_observations_and_unapproved_generator_remain_quarantined(self):
        false_judgment = {**self.judgment, "observations": {**FACTS, "witness-quorum": True}, "verdict": "supported"}
        false_review = self.review(self.stage(false_judgment))
        unknown_review = self.review(self.stage(generator=UNKNOWN))
        self.assertEqual(false_review["decision"], "retained-in-quarantine")
        self.assertEqual(false_review["reason"], "candidate-fails-independent-checks")
        self.assertEqual(unknown_review["reason"], "generator-identity-not-admitted")
        self.assertIsNone(false_review["result"])

    def test_policy_and_verifier_pins_cannot_be_changed_by_the_candidate(self):
        staged = self.stage()
        self.write_policy({**self.policy, "facts": {**FACTS, "witness-quorum": True}})
        with self.assertRaisesRegex(ValueError, "independent SHA-256"):
            self.review(staged)
        digest = self.write_policy({**self.policy, "verifier_sources": {}})
        with self.assertRaisesRegex(ValueError, "verifier sources"):
            self.review(staged, pin=digest)
        self.policy_file = self.state / "self-approved.json"
        self.write_policy(self.policy)
        with self.assertRaisesRegex(ValueError, "outside the writable"):
            self.review(staged)

    def test_unknown_fields_and_program_types_cannot_be_staged(self):
        for change in ({"kind": "python"}, {"shell": "command"}, {"payload": {**self.judgment, "argv": []}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                quarantine.stage_candidate(self.state, {**self.candidate(), **change})
        self.assertFalse(self.state.exists())
        staged = self.stage(policy=UNKNOWN)
        with self.assertRaisesRegex(ValueError, "different pinned policy"):
            self.review(staged)

    def test_worker_constructs_a_program_then_separate_review_checks_every_world(self):
        source = self.base / "task.json"
        source.write_bytes(canonical(QUESTION))
        self.policy_digest = self.write_policy({
            **self.policy, "kind": quarantine.PROGRAM_KIND, "scope": quarantine.PROGRAM_PROFILE,
            "facts": {}, "approved_generators": [quarantine.reviewed_generator_digest()],
            "qualification_limits": {"minimum_resolved": 4, "maximum_evidence_units": 12},
        })
        command = [
            sys.executable, "-m", "cryptogenesis.continuum", "--state", str(self.state),
            "--construct-candidate", str(source), "--task-sha256", sha256(source.read_bytes()),
            "--review-policy-sha256", self.policy_digest,
        ]
        staged = json.loads(subprocess.check_output(command, timeout=10))
        self.assertGreater(staged["explored_states"], 1)
        self.assertEqual(staged, json.loads(subprocess.check_output(command, timeout=10)))
        self.assertEqual(staged["state"], "quarantined")
        review = self.review(staged)
        self.assertEqual(review["decision"], "eligible-for-research-review")
        self.assertEqual(review["result"]["metrics"]["assignments"], 4)
        self.assertEqual(review["result"]["metrics"]["resolved"], 4)
        self.assertEqual(review["result"]["metrics"]["evidence_units"], 12)
        self.assertFalse(review["production_authority"])
        self.assertEqual(quarantine.verify_review(self.state, staged["stage_receipt"], review["review_receipt"],
                                                  self.policy_file, self.policy_digest), review)
        exported = quarantine.export_candidate(self.state, staged["stage_receipt"], review["review_receipt"],
                                                self.policy_file, self.policy_digest)
        self.assertEqual(exported["review"], review)
        self.assertEqual(exported["candidate"]["kind"], quarantine.PROGRAM_KIND)

    def test_vacuous_program_misses_qualification_and_fabricated_program_fails_validation(self):
        self.policy_digest = self.write_policy({
            **self.policy, "kind": quarantine.PROGRAM_KIND, "scope": quarantine.PROGRAM_PROFILE,
            "facts": {}, "qualification_limits": {"minimum_resolved": 1, "maximum_evidence_units": 12},
        })
        for verdict, reason in (("needs-evidence", "program-misses-pinned-qualification-limits"),
                                ("supported", "candidate-fails-independent-checks")):
            payload = {"schema": programs.PROGRAM_SCHEMA, "task_sha256": self.task.sha256,
                       "root": 0, "nodes": [{"verdict": verdict}]}
            candidate = quarantine.continuity_candidate(payload, generator_sha256=KNOWN,
                                                         policy_sha256=self.policy_digest, kind=quarantine.PROGRAM_KIND)
            staged = quarantine.stage_candidate(self.state, candidate)
            check = self.review(staged)
            self.assertEqual(check["decision"], "retained-in-quarantine")
            self.assertEqual(check["reason"], reason)
            with self.assertRaisesRegex(ValueError, "remains in quarantine"):
                quarantine.export_candidate(self.state, staged["stage_receipt"], check["review_receipt"],
                                            self.policy_file, self.policy_digest)
        cyclic = {**candidate, "payload": {**payload, "nodes": [{"check": "witness-quorum", "false": 0, "true": 0}]}}
        with self.assertRaisesRegex(ValueError, "program operation"):
            quarantine.stage_candidate(self.state, cyclic)

    def test_wrong_construction_pin_is_rejected_before_quarantine_write(self):
        source = self.base / "task.json"
        source.write_bytes(canonical(QUESTION))
        with self.assertRaisesRegex(ValueError, "construction task"):
            quarantine.construct_candidate(self.state, source, UNKNOWN, self.policy_digest)
        self.assertFalse(self.state.exists())

    def test_retry_after_commit_kill_persists_one_stage_and_review(self):
        # Abrupt termination after an INSERT but before COMMIT exercises
        # reopening the actual local transaction rather than a mocked store.
        expected = self.stage()
        other = self.base / "crash"
        source = """
import json
import os
import sys
from pathlib import Path
from cryptogenesis import research_quarantine as quarantine

append = quarantine._append

def interrupt(db, row):
    append(db, row)
    os._exit(47)

quarantine._append = interrupt
quarantine.stage_candidate(Path(sys.argv[1]), json.loads(sys.argv[2]), parent_cycle="3" * 64)
"""
        finished = subprocess.run([sys.executable, "-c", source, str(other), json.dumps(self.candidate())],
                                  capture_output=True, timeout=10)
        self.assertEqual(finished.returncode, 47, finished.stderr)
        resumed = quarantine.stage_candidate(other, self.candidate(), parent_cycle="3" * 64)
        self.assertEqual(resumed, expected)
        reviewed = quarantine.review_candidate(other, resumed["stage_receipt"], self.policy_file, self.policy_digest)
        self.assertEqual(reviewed["decision"], "eligible-for-research-review")
        with sqlite3.connect(other / "research-quarantine.sqlite") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM records").fetchone(), (3,))

    def test_concurrent_retry_and_retained_bytes_are_checked(self):
        with ThreadPoolExecutor(max_workers=4) as workers:
            events = list(workers.map(lambda _: self.stage(), range(8)))
        self.assertTrue(all(item == events[0] for item in events))
        reviewed = self.review(events[0])
        with sqlite3.connect(self.state / "research-quarantine.sqlite") as db:
            db.execute("UPDATE records SET data = ? WHERE receipt = ?", (b"{}", reviewed["review_receipt"]))
        with self.assertRaisesRegex(ValueError, "differs from its receipt"):
            quarantine.verify_review(self.state, events[0]["stage_receipt"], reviewed["review_receipt"],
                                     self.policy_file, self.policy_digest)


if __name__ == "__main__":
    unittest.main()
