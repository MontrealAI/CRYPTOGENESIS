import json
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import research


class ResearchTests(unittest.TestCase):
    def test_model_preserves_safety_boundary_and_expected_availability_loss(self):
        report = research.verify_policy(["ecc", "hash", "lattice"])
        self.assertTrue(all(check["passed"] for check in report["checks"]))
        self.assertEqual(len(report["genesis_capabilities"]), 8)
        self.assertEqual(len(report["retirement_custody"]), 24)
        self.assertEqual(len(report["validator_readiness"]), 16)
        self.assertEqual(report["quorum"]["enumerated_pairs_with_fault_sets"], 80)
        self.assertEqual(report["quorum"]["minimum_honest_intersection"], 1)
        self.assertEqual(
            report["genesis_capabilities"][1],
            {
                "controlled_families": ["ecc"],
                "single_family_baselines": {"ecc": True, "hash": False, "lattice": False},
                "genesis_authorizes": False,
            },
        )
        affected = next(row for row in report["retirement_custody"] if
                        row["retired_family"] == "ecc" and row["available_families"] == ["ecc", "hash"])
        self.assertEqual(affected["usable_families"], ["hash"])
        self.assertFalse(affected["post_retirement_authorizes"])
        healthy = next(row for row in report["retirement_custody"] if
                       row["retired_family"] == "ecc" and row["available_families"] == ["hash", "lattice"])
        self.assertTrue(healthy["retirement_gate_satisfied"])
        self.assertTrue(healthy["post_retirement_authorizes"])
        third_party_quorum = next(row for row in report["validator_readiness"]
                                 if row["ready_validators"] == [1, 2, 3])
        self.assertTrue(third_party_quorum["vote_quorum_available"])
        self.assertFalse(third_party_quorum["scheduled_retirement_ready"])

    def test_cycle_resumes_and_produces_identical_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            checkpoint = directory / "checkpoint.json"
            partial = research.run_cycle(checkpoint, steps=2)
            self.assertEqual([entry["stage"] for entry in partial["journal"]], ["anticipate", "invent"])
            resumed = research.run_cycle(checkpoint)
            replay = research.run_cycle(directory / "uninterrupted.json")
            self.assertEqual(resumed, replay)
            self.assertEqual(research.run_cycle(checkpoint), replay)
            self.assertEqual(checkpoint.read_bytes(), (directory / "uninterrupted.json").read_bytes())
            verification = resumed["journal"][2]
            proposal = resumed["journal"][3]["result"]
            self.assertEqual(proposal["model_evidence_sha256"], verification["sha256"])
            self.assertIn("No candidate", proposal["restoration"])
            retain = resumed["journal"][4]["result"]["retained_artifacts"]
            self.assertEqual(retain["evolve"], resumed["journal"][3]["sha256"])

    def test_cycle_rejects_changed_evidence_and_corrupt_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            state_path = directory / "state.json"
            evidence_path = directory / "evidence.json"
            raw_evidence = research.DEFAULT_EVIDENCE.read_bytes()
            evidence_path.write_bytes(raw_evidence)
            partial = research.run_cycle(state_path, evidence_path, steps=1)
            evidence_path.write_bytes(raw_evidence + b"\n")
            with self.assertRaisesRegex(ValueError, "evidence changed"):
                research.run_cycle(state_path, evidence_path)
            evidence_path.write_bytes(raw_evidence)
            partial["journal"][0]["result"]["question"] = "Corrupted"
            state_path.write_text(json.dumps(partial), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "journal digest"):
                research.run_cycle(state_path, evidence_path)


if __name__ == "__main__":
    unittest.main()
