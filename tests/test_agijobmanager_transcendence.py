from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification.agijobmanager_transcendence import audit, budget, captures, plan


class TranscendenceQualificationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.frozen = plan.make_plan(4)
        self.pin = sha256(plan.plan_bytes(4)).hexdigest()
        balances = dict.fromkeys(audit.ROLES, 0)
        balances.update({"employer": 500_000_000, "agent": 40_000_000})
        balances.update(dict.fromkeys(plan.REVIEWERS, 100_000_000))
        opening = {"chain_id": "disposable-fixture", "height": 43, "block_id": "opening-tip",
                   "state_root": "opening-root", "manager": "0x" + "ab" * 20,
                   "next_job_id": 2, "next_token_id": 1, "balances": balances,
                   "liabilities": dict.fromkeys(audit.LIABILITIES, 0), "supply": 840_000_000}
        funded = deepcopy(opening)
        funded.update({"height": 47, "block_id": "funded-tip", "state_root": "funded-root", "next_job_id": 6})
        funded["liabilities"]["lockedEscrow"] = 400_010
        funded["balances"].update({"employer": 499_599_990, "manager": 400_010})
        terminal = deepcopy(opening)
        terminal.update({"height": 66, "block_id": "terminal-tip", "state_root": "terminal-root",
                         "next_job_id": 6, "next_token_id": 4})
        terminal["balances"].update({"employer": 499_699_994, "agent": 40_156_012, "recipient30": 90_000,
                                     "recipient10": 30_000, **dict.fromkeys(plan.REVIEWERS, 100_007_998)})
        self.evidence = {"schema": audit.SCHEMA, "plan_sha256": self.pin, "lane": "native",
                         "opening": opening, "funded": funded, "terminal": terminal}
        jobs = list(plan.jobs(4))
        self.funded = [{**{key: row[key] for key in ("id", "payout_micro_units", "spec")}, "employer": "employer",
                        "assigned": False, "completed": False, "disputed": False, "expired": False,
                        "duration": 3600} for row in jobs]
        self.terminal = [{"id": row["id"], "status": row["resolution"],
                          "owner": "employer" if index < 3 else None,
                          "token_uri": "ipfs://" + row["delivery"] if index < 3 else None,
                          "token_id": index + 1 if index < 3 else None} for index, row in enumerate(jobs)]

    def lane(self, evidence=None, funded=None, terminal=None):
        locations = [self.directory / name for name in ("funded.jsonl", "terminal.jsonl")]
        for location, observations in zip(locations, (self.funded if funded is None else funded,
                                                       self.terminal if terminal is None else terminal), strict=True):
            location.write_text("".join(json.dumps(row) + "\n" for row in observations))
        selected = self.evidence if evidence is None else evidence
        return audit.reconcile(self.frozen, self.pin, selected, locations[0],
                               locations[1] if selected["terminal"] is not None else None)

    def test_plan_freeze_and_larger_escrow_requirements(self):
        raw = plan.plan_bytes(12)
        self.assertEqual(sha256(raw).hexdigest(), "bb5e583830e43e4ea399f5a40a1ccd376068d99db35f2ff048c8dc512b6180eb")
        path = self.directory / "plan.json"
        path.write_bytes(raw)
        self.assertEqual(plan.load_plan(path), (plan.make_plan(12), sha256(raw).hexdigest()))
        for population, expected in [(12, 1_200_043), (1_000, 100_003_997), (1_000_000, 100_003_999_997)]:
            with self.subTest(population=population):
                self.assertEqual(plan.escrow_required(population), expected)
        path.write_bytes(raw.replace(b'"max_assigned_per_wave":3', b'"max_assigned_per_wave":4'))
        with self.assertRaisesRegex(ValueError, "frozen"):
            plan.load_plan(path)

    def test_terminal_bonds_refund_and_payout_rounding(self):
        result = self.lane()
        self.assertEqual(result["terminal_counts"], {"settled": 3, "cancelled": 1})
        self.assertEqual(result["peak_locked_escrow_micro_units"], 400_010)
        self.assertEqual(result["terminal_liabilities_micro_units"], 0)
        self.assertEqual(result["terminal_balances"]["reviewer1"], 100_007_998)
        paired = audit.compare(result, {**result, "lane": "ethereum"})
        self.assertEqual(paired["economic_outcome_match"], "PASS")
        self.assertEqual(paired["distributed_service_superiority"], "NOT RUN")
        without_balances = {key: value for key, value in result.items() if key != "terminal_balances"}
        with self.assertRaisesRegex(ValueError, "terminal balances"):
            audit.compare(without_balances, {**without_balances, "lane": "ethereum"})

    def test_guarded_plan_binds_funding_and_measured_resources(self):
        resources = dict.fromkeys(plan.RESOURCE_AMOUNTS, 1)
        resources.update(minimum_free_bytes=3 * 1024**3, wall_budget_seconds=2, calibration_10k_sha256="a" * 64)
        raw = plan.plan_bytes(100_000, funded_only=True, resources=resources)
        path = self.directory / "fund-only.json"
        path.write_bytes(raw)
        frozen, _ = plan.load_plan(path)
        self.assertEqual(frozen["checkpoint_layout"], "FUNDED_NDJSON_V1")
        self.assertEqual(frozen["capitalization"]["required_escrow_micro_units"], 10_000_399_995)
        self.assertEqual(frozen["derived_from_plan_sha256"], sha256(plan.plan_bytes(100_000)).hexdigest())
        with self.assertRaisesRegex(ValueError, "resource"):
            plan.plan_bytes(100_000, funded_only=True, resources={**resources, "wall_budget_seconds": True})

    def test_funded_stream_refuses_wrong_digest_and_extra_rows(self):
        descriptor = {"checkpoint_layout": "FUNDED_NDJSON_V1", "population": 2}
        rows = b'{"id":2}\n{"id":3}\n'
        path = self.directory / "funded-jobs.ndjson"
        path.write_bytes(rows)
        marker = {"encoding": "NDJSON_UTF8", "file": path.name, "entries": 2,
                  "bytes": len(rows), "sha256": sha256(rows).hexdigest()}
        captured = {"jobs_stream": marker}
        hashes = {}
        self.assertEqual(list(captures.geth_funded_rows(self.directory, captured, hashes, descriptor)),
                         [{"id": 2}, {"id": 3}])
        self.assertEqual(hashes, {path.name: marker["sha256"]})
        path.write_bytes(rows.replace(b"3", b"4"))
        with self.assertRaisesRegex(ValueError, "digest"):
            list(captures.geth_funded_rows(self.directory, captured, {}, descriptor))
        path.write_bytes(rows + b'{"id":4}\n')
        with self.assertRaisesRegex(ValueError, "bound"):
            list(captures.geth_funded_rows(self.directory, captured, {}, descriptor))

    def test_counters_without_distinct_funded_jobs_fail(self):
        for rows in (self.funded[:3], [self.funded[0], self.funded[0], *self.funded[2:]]):
            with self.subTest(count=len(rows)), self.assertRaisesRegex(ValueError, "funded"):
                self.lane(funded=rows)
        wrong = [{**self.funded[0], "completed": 0}, *self.funded[1:]]
        with self.assertRaisesRegex(ValueError, "funded"):
            self.lane(funded=wrong)

    def test_terminal_claims_reject_wrong_owner_bond_or_manager(self):
        with self.assertRaisesRegex(ValueError, "disposition"):
            self.lane(terminal=[{**self.terminal[0], "owner": "agent"}, *self.terminal[1:]])
        wrong = deepcopy(self.evidence)
        wrong["terminal"]["liabilities"]["lockedAgentBonds"] = 1
        with self.assertRaisesRegex(ValueError, "liabilities"):
            self.lane(evidence=wrong)
        wrong = deepcopy(self.evidence)
        wrong["funded"]["manager"] = "0x" + "bc" * 20
        with self.assertRaisesRegex(ValueError, "Manager"):
            self.lane(evidence=wrong)

    def test_verified_prefix_is_retained_without_changing_target(self):
        prefix = deepcopy(self.evidence)
        prefix["terminal"] = None
        prefix["funded"]["next_job_id"] = 3
        prefix["funded"]["balances"].update({"employer": 499_899_999, "manager": 100_001})
        prefix["funded"]["liabilities"]["lockedEscrow"] = 100_001
        result = self.lane(evidence=prefix, funded=self.funded[:1])
        self.assertEqual((result["funded_jobs"], result["funding_status"], result["terminal_status"]),
                         (1, "BLOCKED", "NOT RUN"))
        self.assertEqual(audit.compare(result, {**result, "lane": "ethereum"})["economic_outcome_match"], "BLOCKED")

    def test_returned_bonds_do_not_replenish_transfer_allowance(self):
        frozen = plan.make_plan(1_000)
        pin = sha256(plan.plan_bytes(1_000)).hexdigest()
        bond_terms = {"basis_points": 500, "minimum": 1_000_000, "maximum": 100_000_000}
        terms = {"checkpoint": "fixture-opening", "agent_terms": bond_terms,
                 "reviewer_terms": bond_terms, "duration_limit": 259_200,
                 "allowances": {"employer": 300_000_000, "agent": 34_998_200,
                                **dict.fromkeys(plan.REVIEWERS, 85_000_000)}}
        result = budget.allowance_envelope(frozen, pin, terms)
        self.assertEqual(result["first_shortfall_by_role"], {
            "agent": {"job_id": 467, "required_micro_units": 100_004, "remaining_micro_units": 96_806}})
        self.assertEqual(result["allowance_status"], "FAIL")
        self.assertEqual(result["required_cumulative_micro_units"]["agent"], 75_002_999)
