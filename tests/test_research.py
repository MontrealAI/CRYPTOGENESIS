"""Adversarial checks for the advisory research workflow.

The numerical fixtures below are invented test inputs, not benchmark results.
"""

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

from cryptogenesis.research import (
    EVIDENCE_SCHEMA, PROPOSAL_SCHEMA, MAX_DOCUMENT_BYTES, ResearchError,
    ResearchJournal, evaluate_proposal, proposal_id, strict_json_loads,
    validate_proposal,
)


def proposal():
    return {
        "schema": PROPOSAL_SCHEMA,
        "title": "Illustrative verifier batching experiment",
        "hypothesis": "Batch scheduling may reduce latency without changing verification rules.",
        "baseline_rationale": "Use the complete existing verifier with its normal configuration.",
        "baseline": {"artifact_sha256": "1" * 64, "security_policy_sha256": "3" * 64},
        "candidate": {"artifact_sha256": "2" * 64, "security_policy_sha256": "3" * 64},
        "workload_sha256": "4" * 64,
        "acceptance": {
            "objective": {"metric": "latency_us", "direction": "lower", "min_improvement_bps": 500},
            "guardrails": [
                {"metric": "signature_bytes", "direction": "lower", "max_regression_bps": 0},
                {"metric": "cost_microunits", "direction": "lower", "max_regression_bps": 100},
            ],
            "required_security_cases": ["forgery_rejected", "replay_rejected", "migration_preserved"],
        },
    }


def evidence(prop=None):
    prop = prop or proposal()

    def run(role, latency, log):
        return {
            **prop[role], "workload_sha256": prop["workload_sha256"],
            "environment_sha256": "5" * 64, "run_log_sha256": log * 64,
            "measurement_kind": "observed",
            "metrics": {"latency_us": latency, "signature_bytes": 1024, "cost_microunits": 1000},
            "security_cases": {case: True for case in prop["acceptance"]["required_security_cases"]},
        }

    return {
        "schema": EVIDENCE_SCHEMA, "proposal_id": proposal_id(prop),
        "baseline": run("baseline", 1000, "6"), "candidate": run("candidate", 900, "7"),
        "notes": "Illustrative test measurements; not a real experiment.",
    }


class ResearchGateTests(unittest.TestCase):
    def test_candidate_can_reach_advisory_review_but_never_deployment(self):
        decision = evaluate_proposal(proposal(), evidence())
        self.assertEqual(decision["status"], "review-ready")
        self.assertEqual(decision["recommendation"], "independent-review")
        self.assertEqual(decision["comparisons"][0]["improvement_bps"], 1000)
        self.assertFalse(decision["deployment_authorized"])

    def test_boundary_uses_exact_integer_comparison(self):
        report = evidence()
        report["candidate"]["metrics"]["latency_us"] = 950
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "review-ready")
        report["candidate"]["metrics"]["latency_us"] = 951
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "needs-work")

    def test_capable_baseline_can_win(self):
        report = evidence()
        report["candidate"]["metrics"]["latency_us"] = 1200
        decision = evaluate_proposal(proposal(), report)
        self.assertEqual(decision["recommendation"], "retain-baseline")
        self.assertIn("objective_improvement_not_demonstrated", decision["reasons"])

    def test_cost_guardrail_blocks_faster_candidate(self):
        report = evidence()
        report["candidate"]["metrics"]["cost_microunits"] = 1011
        result = evaluate_proposal(proposal(), report)
        self.assertEqual(result["status"], "needs-work")
        self.assertIn("guardrail_regressed:cost_microunits", result["reasons"])

    def test_required_security_failure_blocks_faster_candidate(self):
        report = evidence()
        report["candidate"]["security_cases"]["replay_rejected"] = False
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "needs-work")

    def test_additional_security_failure_also_blocks_candidate(self):
        report = evidence()
        report["candidate"]["security_cases"]["newly_discovered_attack"] = False
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "needs-work")

    def test_failing_baseline_cannot_support_superiority_claim(self):
        report = evidence()
        report["baseline"]["security_cases"]["forgery_rejected"] = False
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "needs-work")

    def test_missing_required_security_case_abstains(self):
        report = evidence()
        del report["candidate"]["security_cases"]["migration_preserved"]
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")

    def test_missing_metric_abstains(self):
        report = evidence()
        del report["candidate"]["metrics"]["signature_bytes"]
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")

    def test_changed_security_policy_is_not_eligible(self):
        prop = proposal()
        prop["candidate"]["security_policy_sha256"] = "8" * 64
        self.assertEqual(evaluate_proposal(prop, evidence(prop))["status"], "needs-work")

    def test_run_cannot_substitute_policy(self):
        report = evidence()
        report["candidate"]["security_policy_sha256"] = "9" * 64
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "needs-work")

    def test_incomparable_workload_or_environment_abstains(self):
        for field in ("workload_sha256", "environment_sha256"):
            with self.subTest(field=field):
                report = evidence()
                report["candidate"][field] = "a" * 64
                self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")

    def test_evidence_binds_both_artifacts(self):
        for role in ("baseline", "candidate"):
            with self.subTest(role=role):
                report = evidence()
                report[role]["artifact_sha256"] = "b" * 64
                self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")

    def test_cannot_change_acceptance_after_measurement(self):
        prop = proposal()
        report = evidence(prop)
        prop["acceptance"]["objective"]["min_improvement_bps"] = 1
        with self.assertRaises(ResearchError):
            evaluate_proposal(prop, report)

    def test_estimate_or_missing_run_log_abstains(self):
        report = evidence()
        report["candidate"]["measurement_kind"] = "estimated"
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")
        report = evidence()
        report["baseline"]["run_log_sha256"] = None
        self.assertEqual(evaluate_proposal(proposal(), report)["status"], "abstain")

    def test_same_artifact_is_not_accepted_as_new_means(self):
        prop = proposal()
        prop["candidate"]["artifact_sha256"] = prop["baseline"]["artifact_sha256"]
        self.assertEqual(evaluate_proposal(prop, evidence(prop))["status"], "abstain")

    def test_large_valid_improvement_remains_persistable(self):
        prop = proposal()
        prop["acceptance"]["objective"]["direction"] = "higher"
        report = evidence(prop)
        report["baseline"]["metrics"]["latency_us"] = 1
        report["candidate"]["metrics"]["latency_us"] = (1 << 63) - 1
        with tempfile.TemporaryDirectory() as directory:
            journal = ResearchJournal(Path(directory) / "journal.jsonl")
            created = journal.create(prop)
            result = journal.evaluate(created["proposal_id"], report)
            comparison = result["payload"]["decision"]["comparisons"][0]
            self.assertIsNone(comparison["improvement_bps"])
            self.assertEqual(comparison["improvement_ratio"]["denominator"], 1)
            self.assertEqual(len(journal.inspect()), 2)

    def test_zero_baseline_abstains_on_percentage_improvement(self):
        report = evidence()
        report["baseline"]["metrics"]["latency_us"] = 0
        result = evaluate_proposal(proposal(), report)
        self.assertEqual(result["status"], "abstain")
        self.assertIsNone(result["comparisons"][0]["improvement_bps"])

    def test_higher_is_better_objective(self):
        prop = proposal()
        prop["acceptance"]["objective"] = {
            "metric": "throughput_per_second", "direction": "higher", "min_improvement_bps": 500,
        }
        report = evidence(prop)
        report["baseline"]["metrics"]["throughput_per_second"] = 100
        report["candidate"]["metrics"]["throughput_per_second"] = 105
        self.assertEqual(evaluate_proposal(prop, report)["status"], "review-ready")
        report["candidate"]["metrics"]["throughput_per_second"] = 104
        self.assertEqual(evaluate_proposal(prop, report)["status"], "needs-work")

    def test_bool_float_nan_and_infinity_are_not_measurements(self):
        for invalid in (True, False, 1.1, float("nan"), float("inf"), -1, 1 << 63):
            with self.subTest(invalid=invalid):
                report = evidence()
                report["candidate"]["metrics"]["latency_us"] = invalid
                with self.assertRaises(ResearchError):
                    evaluate_proposal(proposal(), report)

    def test_schema_is_strict(self):
        prop = proposal()
        prop["run_command"] = "do-not-execute"
        with self.assertRaises(ResearchError):
            validate_proposal(prop)
        prop = proposal()
        prop["acceptance"]["objective"]["min_improvement_bps"] = True
        with self.assertRaises(ResearchError):
            validate_proposal(prop)

    def test_private_key_material_is_rejected(self):
        prop = proposal()
        prop["hypothesis"] = "-----BEGIN PRIVATE KEY-----\nnot-a-real-key"
        with self.assertRaises(ResearchError):
            validate_proposal(prop)

    def test_security_cases_and_metric_names_must_be_distinct(self):
        prop = proposal()
        prop["acceptance"]["required_security_cases"] = []
        with self.assertRaises(ResearchError):
            validate_proposal(prop)
        prop = proposal()
        prop["acceptance"]["required_security_cases"].append("replay_rejected")
        with self.assertRaises(ResearchError):
            validate_proposal(prop)
        prop = proposal()
        prop["acceptance"]["guardrails"][0]["metric"] = "latency_us"
        with self.assertRaises(ResearchError):
            validate_proposal(prop)

    def test_id_is_canonical_and_input_is_detached(self):
        prop = proposal()
        other = dict(reversed(list(prop.items())))
        self.assertEqual(proposal_id(prop), proposal_id(other))
        validated = validate_proposal(prop)
        validated["candidate"]["artifact_sha256"] = "f" * 64
        self.assertNotEqual(validated, prop)

    def test_hostile_json_fails_closed(self):
        for raw in (b'{"a":1,"a":2}', b'{"outer":{"x":1,"x":2}}', b'{"a":NaN}',
                    b'{"a":Infinity}', b'{"a":1e3}', b'{"a":1.0}', b'[]', b'\xff',
                    b'{"a":9223372036854775808}', b'{"a":"\\ud800"}',
                    b' ' * (MAX_DOCUMENT_BYTES + 1)):
            with self.subTest(raw=raw[:30]):
                with self.assertRaises(ResearchError):
                    strict_json_loads(raw)
        nested = {"x": {}}
        for _ in range(20):
            nested = {"x": nested}
        with self.assertRaises(ResearchError):
            strict_json_loads(json.dumps(nested))


class ResearchJournalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "research.jsonl"
        self.journal = ResearchJournal(self.path)

    def test_preserves_failed_then_successful_experiment(self):
        record = self.journal.create(proposal())
        identifier = record["proposal_id"]
        report = evidence()
        report["candidate"]["security_cases"]["replay_rejected"] = False
        failed = self.journal.evaluate(identifier, report)
        passed = self.journal.evaluate(identifier, evidence())
        records = self.journal.inspect(identifier)
        self.assertEqual([entry["kind"] for entry in records], ["proposal", "evaluation", "evaluation"])
        self.assertEqual(failed["payload"]["decision"]["status"], "needs-work")
        self.assertEqual(passed["payload"]["decision"]["status"], "review-ready")
        self.assertEqual(records[-1]["previous"], failed["record_id"])
        self.assertEqual(self.journal.head(), passed["record_id"])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_import_export_and_duplicate_observation_are_idempotent(self):
        first = self.journal.create(proposal())
        second = self.journal.import_proposal(self.journal.export_proposal(first["proposal_id"]))
        self.assertEqual(first, second)
        one = self.journal.evaluate(first["proposal_id"], evidence())
        two = self.journal.evaluate(first["proposal_id"], evidence())
        self.assertEqual(one, two)
        self.assertEqual(len(self.journal.inspect()), 2)

    def test_failed_validation_does_not_append(self):
        self.journal.create(proposal())
        before = self.path.read_bytes()
        report = evidence()
        report["proposal_id"] = "f" * 64
        with self.assertRaises(ResearchError):
            self.journal.evaluate(proposal_id(proposal()), report)
        self.assertEqual(before, self.path.read_bytes())

    def test_unknown_proposal_cannot_be_evaluated(self):
        with self.assertRaises(ResearchError):
            self.journal.evaluate(proposal_id(proposal()), evidence())
        with self.assertRaises(ResearchError):
            self.journal.export_proposal("f" * 64)

    def test_returned_records_cannot_mutate_stored_records(self):
        created = self.journal.create(proposal())
        identifier = created["proposal_id"]
        created["payload"]["title"] = "Changed outside the journal"
        self.assertEqual(self.journal.export_proposal(identifier)["title"], proposal()["title"])

    def test_changed_record_is_detected(self):
        self.journal.create(proposal())
        original = self.path.read_bytes()
        self.path.write_bytes(original.replace(b"Illustrative", b"Manipulated"))
        with self.assertRaises(ResearchError):
            self.journal.inspect()

    def test_partial_write_is_detected_and_not_silently_discarded(self):
        self.journal.create(proposal())
        with self.path.open("ab") as stream:
            stream.write(b'{"partial":')
        before = self.path.read_bytes()
        with self.assertRaises(ResearchError):
            self.journal.create(proposal())
        self.assertEqual(before, self.path.read_bytes())

    def test_old_prefix_requires_external_head_to_detect_truncation(self):
        self.journal.create(proposal())
        old_prefix = self.path.read_bytes()
        self.journal.evaluate(proposal_id(proposal()), evidence())
        trusted_head = self.journal.head()
        self.path.write_bytes(old_prefix)
        # A valid prefix remains structurally valid: only a retained head reveals rollback.
        self.assertEqual(len(self.journal.inspect()), 1)
        self.assertNotEqual(self.journal.head(), trusted_head)

    @unittest.skipUnless(os.name == "posix", "POSIX journal locking")
    def test_busy_writer_fails_without_waiting(self):
        import fcntl
        lock_path = self.path.with_name(self.path.name + ".lock")
        with lock_path.open("wb") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ResearchError, "busy"):
                self.journal.create(proposal())

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "no-follow support")
    def test_symlink_journal_and_lock_are_rejected(self):
        target = Path(self.directory.name) / "target"
        target.write_text("unchanged")
        self.path.symlink_to(target)
        with self.assertRaises(ResearchError):
            self.journal.inspect()
        self.assertEqual(target.read_text(), "unchanged")
        self.path.unlink()
        lock_path = self.path.with_name(self.path.name + ".lock")
        lock_path.unlink()
        lock_path.symlink_to(target)
        with self.assertRaises(ResearchError):
            self.journal.create(proposal())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO support")
    def test_nonregular_journal_does_not_block(self):
        os.mkfifo(self.path)
        with self.assertRaises(ResearchError):
            self.journal.inspect()


if __name__ == "__main__":
    unittest.main()
