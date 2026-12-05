import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import wallet

from qualification.agijobmanager_transcendence.native_adapter import (
    allowance_amendment,
    allowance_steps,
    fee_envelope,
    jobs_at,
    normal_schedule,
    read_evidence,
    verify_terminal_economics,
    write_evidence,
)


class NativeAdapterTests(unittest.TestCase):
    def test_original_plan_funds_all_jobs_before_starting_terminal_waves(self):
        jobs = jobs_at(12)
        sequence = list(normal_schedule(jobs))
        assert [step[0] for step in sequence[:15]] == ["fund"] * 12 + ["cancel"] * 3
        assert [step[-1]["id"] for step in sequence[12:15]] == [5, 9, 13]
        assert [step[-1]["id"] for step in sequence[15:18]] == [2, 3, 4]
        assert len(sequence) == 69
        assert sum(job["payout_micro_units"] for job in jobs) == 1_200_043


    def test_finite_approval_changes_only_agent_allowance_and_fee_horizon(self):
        jobs = jobs_at(1000)
        amendment = allowance_amendment(jobs, "frozen-plan")
        assert amendment["opening_allowances_micro_units"]["reviewer1"] == 85_000_000
        assert sum(job["payout_micro_units"] for job in jobs) == 100_003_997
        assert list(allowance_steps(amendment)) == [
            ("approve_allowance", "agent", "approve(address,uint256)", ("manager", 75_002_999), {"id": None})
        ]
        assert len(list(normal_schedule(jobs))) == 5750
        baseline = fee_envelope(jobs, "frozen-plan")
        amended = fee_envelope(jobs, "frozen-plan", amendment)
        assert amended["maximum_calls_by_role"] == baseline["maximum_calls_by_role"] | {"agent": 1501}
        assert amended["native_genesis_endowments"] == baseline["native_genesis_endowments"] | {
            "agent": baseline["native_genesis_endowments"]["agent"] + amended["signed_fee_reservation_per_call"]
        }


    def test_independent_terminal_oracle_reconciles_rounding_and_refuses_a_retained_bond(self):
        opening = {"balances": {"employer": "200000", "governor": "0", "manager": "0", "agent": "0",
                                "reviewer1": "0", "reviewer2": "0", "reviewer3": "0",
                                "recipient30": "0", "recipient10": "0"}, "supply": "200000"}
        terminal = {"balances": opening["balances"] | {"employer": "99999", "agent": "52003",
                                "reviewer1": "2666", "reviewer2": "2666", "reviewer3": "2666",
                                "recipient30": "30000", "recipient10": "10000"},
                    "supply": "200000", "liabilities": {"lockedAgentBonds": "0"},
                    "next_job_id": 3, "next_token_id": 2}
        verify_terminal_economics(opening, terminal, jobs_at(1))
        with self.assertRaisesRegex(ValueError, "balance, reward and bond arithmetic"):
            verify_terminal_economics(opening, terminal | {"liabilities": {"lockedAgentBonds": "1"}}, jobs_at(1))

    def test_one_thousand_observed_jobs_use_authenticated_bounded_host_pages(self):
        jobs = [{"id": i, **{f"field{j}": j for j in range(13)}} for i in range(1000)]
        evidence = {"checkpoint": {"height": 1043}, "observation": {"jobs": jobs}}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "funded.json"
            write_evidence(path, evidence)
            manifest = wallet.read_json(path)["observation"]["jobs"]
            self.assertEqual((manifest["count"], len(manifest["pages"])), (1000, 10))
            self.assertEqual(read_evidence(path), evidence)
            first = path.parent / "job-evidence-pages" / (manifest["pages"][0] + ".json")
            wallet.write_json(first, jobs[100:200], replace=True)
            with self.assertRaisesRegex(ValueError, "does not match the exact archived range"):
                read_evidence(path)
