"""Cross-check latent-state discovery and the independent review boundary."""

import json
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import continuum, diagnostic_review as review, research_quarantine as quarantine
from cryptogenesis.codec import canonical
from cryptogenesis.continuity_program import serialize
from cryptogenesis.continuity_research import TASK_SCHEMA
from cryptogenesis.research_storage import retain, sha256
from qualification.defensive_discovery import FaultWorlds, exact_plan, measure


INTAKE = Path(__file__).resolve().parents[1] / "qualification/diagnostic_intake.json"


class DefensiveDiscoveryTests(unittest.TestCase):
    def test_zero_upper_bound_and_exact_diagnostic_construction(self):
        _, case, _ = review.read_intake(INTAKE, sha256(INTAKE.read_bytes()))
        model = FaultWorlds(case)
        desired = case.available[0]
        redundant = next(item for item in case.available if item.name == "published-epoch-copy")
        self.assertEqual(model.hidden.bit_count(), 16)
        self.assertEqual(measure(model, None)["metrics"]["resolved"], 48)
        self.assertEqual(model.potential(desired), 16)
        self.assertEqual(model.potential(redundant), 0)
        self.assertEqual(measure(model, redundant)["metrics"]["resolved_ambiguous_worlds"], 0)
        program, states = exact_plan(model, desired)
        self.assertGreater(states, 1)
        self.assertEqual(review.qualification_metrics(case, desired, program)["resolved"], 64)

    def test_pinned_review_refuses_bad_witness_and_unsafe_program(self):
        pin = sha256(INTAKE.read_bytes())
        _, case, _ = review.read_intake(INTAKE, pin)
        model = FaultWorlds(case)
        probe = case.available[0]
        valid, _ = exact_plan(model, probe)
        artifact = {"schema": review.CANDIDATE, "intake_sha256": pin, "case": case.identity,
                    "probe": probe.name, "witness": model.witness(probe), "program": valid, **review.NO_AUTHORITY}
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            receipt = retain(state / "diagnostic-candidates", artifact)
            accepted = review.review(state, INTAKE, pin, receipt)
            self.assertEqual(accepted["metrics"]["resolved_ambiguous_worlds"], 16)
            left, right = artifact["witness"]
            for facts in (left, right):
                observations = {item.name: review.evaluate(item.routes, facts) for item in (*case.installed, probe)}
                execution = review.run_diagnostic(state, INTAKE, pin, receipt, accepted["review_receipt"], observations)
                self.assertEqual(execution["verdict"] == "supported", review.accepts(case, facts))
                self.assertFalse(execution["production_authority"])
            for change, reason in (
                ({"witness": [left, left]}, "genuinely ambiguous"),
                ({"program": serialize(case.scope(probe), "supported")}, "unsupported judgment"),
                ({"approval_authority": True}, "outside the pinned"),
            ):
                invalid = retain(state / "diagnostic-candidates", {**artifact, **change})
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    review.review(state, INTAKE, pin, invalid)
            with self.assertRaisesRegex(ValueError, "expected pin"):
                review.review(state, INTAKE, "a" * 64, receipt)

    def test_exact_specialist_uses_a_separate_approved_generator_pin(self):
        task = {"schema": TASK_SCHEMA, "id": "recover", "checks": [{"id": "trusted-proof", "units": 1}],
                "requirements": [{"id": "proof", "routes": [["trusted-proof"]]}], "budget": 1}
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp)
            state = outside / "candidates"
            task_file = outside / "task.json"
            task_file.write_bytes(canonical(task))
            policy_file = outside / "policy.json"
            for generator, decision in ((continuum.specialist_generator_digest(), "eligible-for-research-review"),
                                        (quarantine.reviewed_generator_digest(), "retained-in-quarantine")):
                policy = {"schema": quarantine.POLICY, "kind": quarantine.PROGRAM_KIND, "scope": quarantine.PROGRAM_PROFILE,
                          "task": task, "facts": {}, "approved_generators": [generator],
                          "verifier_sources": quarantine.verifier_identity(),
                          "qualification_limits": {"minimum_resolved": 2, "maximum_evidence_units": 2}}
                policy_file.write_bytes(canonical(policy))
                policy_pin = sha256(policy_file.read_bytes())
                stage = continuum.construct_specialist(state, task_file, sha256(task_file.read_bytes()), policy_pin)
                result = quarantine.review_candidate(state, stage["stage_receipt"], policy_file, policy_pin)
                self.assertEqual(result["decision"], decision)

    def test_unbounded_intake_and_duplicate_workload_are_rejected(self):
        data = json.loads(INTAKE.read_text())
        data["cases"].append({**data["cases"][0], "id": "duplicated-case"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "intake.json"
            path.write_bytes(canonical(data))
            with self.assertRaisesRegex(ValueError, "repeats a case"):
                review.read_intake(path, sha256(path.read_bytes()))


if __name__ == "__main__":
    unittest.main()
