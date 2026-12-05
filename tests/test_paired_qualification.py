from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.codec import canonical
from qualification.superiority import paired


def digest(value):
    return sha256(value.encode()).hexdigest()


class PairedQualificationTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)
        implementations = {arm: {"name": arm, "version": "synthetic-control",
                                 "config_sha256": digest(arm + " config"), "artifact_sha256": digest(arm + " artifact")}
                           for arm in paired.ARMS}
        self.plan = {"schema": "sovereign.paired-measurement-plan.v1", "lane": "l1-service", "comparison_budget": "equal-resources",
                     "service_sha256": digest("service"), "budget_sha256": digest("budget"), "oracle_sha256": digest("oracle"),
                     "prices_sha256": digest("prices"), "cost_unit": "CAD-micro", "implementations": implementations, "cases": []}
        self.observations = {"schema": "sovereign.paired-observations.v1", "plan_sha256": digest("plan"), "cases": []}
        self.review = {"schema": "sovereign.paired-comparability-review.v1", "plan_sha256": digest("plan"),
                       "observations_sha256": digest("observations"), "conditions": dict.fromkeys(paired.CONDITIONS, "PASS"),
                       "review_evidence_sha256": digest("synthetic review control")}
        for scenario, split in (("a", "primary"), ("b", "held-out")):
            schedule = [[f"{scenario}-{index}", 0, "accept" if index < 4 else "refuse"] for index in range(5)]
            plan_case = {"id": scenario, "split": split, "workload_sha256": digest(scenario),
                         "schedule_sha256": sha256(b"".join(canonical(row) + b"\n" for row in schedule)).hexdigest(),
                         "offer_count": 5, "window_start_ns": 0, "window_end_ns": 100, "drain_end_ns": 300, "trials": []}
            result_case = {"id": scenario, "trials": []}
            self.plan["cases"].append(plan_case)
            self.observations["cases"].append(result_case)
            for trial_index in range(6):
                registration = {"id": str(trial_index), "seed": trial_index, "first": paired.ARMS[trial_index % 2]}
                plan_case["trials"].append(registration)
                trial = {**registration, "arms": {}}
                result_case["trials"].append(trial)
                for arm in paired.ARMS:
                    prefix = f"{scenario}-{trial_index}-{arm}"
                    times = [10, 20, 25, 30, 2] if arm == "candidate" else [20, 25, 110, 120, 2]
                    rows = [{"id": identity, "offer_ns": start, "expect": expect, "admitted_ns": 1, "result_ns": when,
                             "outcome": "finalized" if expect == "accept" else "refused", "oracle": "PASS",
                             "proof_sha256": digest(prefix + identity)}
                            for (identity, start, expect), when in zip(schedule, times, strict=True)]
                    content = b"".join(canonical(row) + b"\n" for row in rows)
                    trace = self.directory / (prefix + ".jsonl")
                    trace.write_bytes(content)
                    implementation = {k: v for k, v in implementations[arm].items() if k.endswith("sha256")}
                    trial["arms"][arm] = {**implementation, "trace": trace.name, "trace_sha256": sha256(content).hexdigest(),
                                         "raw_evidence_sha256": digest(prefix + " raw"), "finality_kind": "consensus",
                                         "invariants": dict.fromkeys(paired.INVARIANTS, "PASS"),
                                         "conformance": {"applicable": 12, "passed": 12, "coverage_sha256": digest("coverage")},
                                         "resources": dict.fromkeys(paired.RESOURCES, 50),
                                         "costs": {"unit": "CAD-micro", "prices_sha256": digest("prices"),
                                                   "categories": dict.fromkeys(paired.COSTS, 7 if arm == "candidate" else 10)}}

    def evaluate(self, with_review=True):
        return paired.evaluate(self.plan, self.observations, self.directory, plan_pin=digest("plan"),
                               observations_pin=digest("observations"), review=self.review if with_review else None,
                               review_pin=sha256(canonical(self.review)).hexdigest() if with_review else None)

    def first(self, arm="candidate"):
        return self.observations["cases"][0]["trials"][0]["arms"][arm]

    def replace_trace_row(self, arm, index, **changes):
        path = self.directory / arm["trace"]
        rows = [paired.loads(line) for line in path.read_bytes().splitlines()]
        rows[index].update(changes)
        raw = b"".join(canonical(row) + b"\n" for row in rows)
        path.write_bytes(raw)
        arm["trace_sha256"] = sha256(raw).hexdigest()

    def test_held_out_and_primary_gate_preserve_raw_counts_and_intervals(self):
        result = self.evaluate()
        for case in result["cases"]:
            self.assertTrue(all(row["status"] == "PASS" for row in case["metrics"].values()))
            self.assertEqual(case["metrics"]["throughput"]["median_interval"], ["2", "2"])
            self.assertEqual(case["metrics"]["p95_finality"]["median_interval"], ["1/4", "1/4"])
            self.assertEqual(case["metrics"]["complete_cost"]["median_interval"], ["7/10", "7/10"])
            self.assertEqual(case["observed_trials"][0]["candidate"]["outcomes"]["refused"], 1)
            self.assertEqual(case["observed_trials"][0]["candidate"]["observed_finalized_latency_ns"]["max"], 30)
            self.assertEqual(case["observed_trials"][0]["candidate"]["resources"]["cpu_ns"], 50)

    def test_missing_review_observations_or_service_finality_block_claims(self):
        self.assertEqual(self.evaluate(False)["cases"][0]["metrics"]["throughput"]["status"], "BLOCKED")
        self.first()["finality_kind"] = "inclusion"
        self.assertEqual(self.evaluate()["cases"][0]["metrics"]["p95_finality"]["status"], "BLOCKED")
        self.observations["cases"][0]["trials"].clear()
        self.assertEqual(self.evaluate()["cases"][0]["metrics"]["throughput"]["status"], "NOT RUN")

    def test_retry_and_oracle_failures_cannot_be_dropped(self):
        self.replace_trace_row(self.first(), 3, outcome="included")
        result = self.evaluate()["cases"][0]
        self.assertEqual(result["metrics"]["p95_finality"]["status"], "BLOCKED")
        self.assertEqual(result["observed_trials"][0]["candidate"]["economic_offers_without_verified_finality"], 1)
        self.replace_trace_row(self.first(), 4, outcome="finalized")
        result = self.evaluate()["cases"][0]
        self.assertEqual(result["observed_trials"][0]["candidate"]["integrity_decision"], "FAIL")
        self.assertEqual(result["metrics"]["throughput"]["status"], "BLOCKED")

    def test_incomplete_costs_do_not_turn_into_free_operation(self):
        self.first()["costs"]["categories"]["labor"] = None
        metrics = self.evaluate()["cases"][0]["metrics"]
        self.assertEqual(metrics["complete_cost"]["status"], "BLOCKED")
        self.assertEqual(metrics["throughput"]["status"], "PASS")

    def test_wrong_pins_duplicates_or_changed_workload_are_refused(self):
        arm = self.first()
        path = self.directory / arm["trace"]
        original = path.read_bytes()
        path.write_bytes(original.replace(b'"result_ns":10', b'"result_ns":11'))
        with self.assertRaisesRegex(ValueError, "pinned bytes"):
            self.evaluate()
        path.write_bytes(original)
        other = self.first("reference")
        raw = other["raw_evidence_sha256"]
        other["raw_evidence_sha256"] = arm["raw_evidence_sha256"]
        with self.assertRaisesRegex(ValueError, "reuse raw evidence"):
            self.evaluate()
        other["raw_evidence_sha256"] = raw
        held_out = self.observations["cases"][1]["trials"][0]["arms"]["candidate"]
        held_out_raw = held_out["raw_evidence_sha256"]
        held_out["raw_evidence_sha256"] = arm["raw_evidence_sha256"]
        with self.assertRaisesRegex(ValueError, "reuse raw evidence"):
            self.evaluate()
        held_out["raw_evidence_sha256"] = held_out_raw
        self.replace_trace_row(arm, 4, id="changed")
        with self.assertRaisesRegex(ValueError, "common registered schedule"):
            self.evaluate()

    def test_interval_does_not_convert_small_or_uncertain_samples_into_a_win(self):
        cases = deepcopy(self.plan["cases"])
        self.plan["cases"] = [dict(case, trials=case["trials"][:5]) for case in cases]
        for observed in self.observations["cases"]:
            observed["trials"].pop()
        self.assertEqual(self.evaluate()["cases"][0]["metrics"]["throughput"]["status"], "ABSTAIN")
        self.assertEqual(paired.median_interval([Fraction(1), *[Fraction(2)] * 5]), (Fraction(1), Fraction(2), Fraction(31, 32)))

    def test_cli_checks_retained_review_and_document_bytes(self):
        plan_raw = canonical(self.plan)
        plan_pin = sha256(plan_raw).hexdigest()
        self.observations["plan_sha256"] = self.review["plan_sha256"] = plan_pin
        observations_raw = canonical(self.observations)
        self.review["observations_sha256"] = sha256(observations_raw).hexdigest()
        inputs = {"plan": plan_raw, "observations": observations_raw, "review": canonical(self.review)}
        for name, raw in inputs.items():
            (self.directory / f"{name}.json").write_bytes(raw)
        argv = [sys.executable, "-m", "qualification.superiority.paired",
                str(self.directory / "plan.json"), str(self.directory / "observations.json"),
                "--plan-sha256", plan_pin, "--observations-sha256", self.review["observations_sha256"],
                "--review", str(self.directory / "review.json"), "--review-sha256", sha256(inputs["review"]).hexdigest()]
        result = run(argv, capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(json.loads(result.stdout)["cases"][0]["metrics"]["throughput"]["status"], "PASS")
        (self.directory / "review.json").write_bytes(inputs["review"] + b"\n")
        damaged = run(argv, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(damaged.returncode, 0)
        self.assertIn("differs from pin", damaged.stderr)
