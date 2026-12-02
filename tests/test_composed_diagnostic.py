"""Regression checks for compound gap qualification and typed review."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import composed_review as reviewer
from cryptogenesis.continuity_program import serialize
from cryptogenesis.research_storage import retain
from qualification.composed_discovery import exact_plan, potential, witness
from qualification.defensive_discovery import FaultWorlds


ROOT = Path(__file__).resolve().parents[1]
INTAKE = ROOT / "qualification/ascension_intake.json"
INVENTORY = ROOT / "qualification/ascension_inventory.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class ComposedDiagnosticTest(unittest.TestCase):
    def setUp(self):
        cases = reviewer.read_intake(INTAKE, digest(INTAKE))
        self.case = next(case for case in cases if case.identity == "post-restore-witness-agreement")
        self.model = FaultWorlds(self.case)
        self.probes = reviewer.select_probes(self.case, ["restore-marker-observation", "witness-marker-observation"])

    def test_joint_probe_resolves_ambiguity_that_neither_observation_resolves(self):
        self.assertEqual([potential(self.model, (probe,)) for probe in self.probes], [0, 0])
        self.assertEqual(potential(self.model, self.probes), 32)
        program, states = exact_plan(self.model, self.probes)
        self.assertGreater(states, 0)
        metrics = reviewer.qualification_metrics(self.case, self.probes, program)
        self.assertEqual((metrics["resolved"], metrics["resolved_ambiguous_worlds"], metrics["max_path_units"]), (64, 32, 5))
        reviewer.check_witness(self.case, self.probes, witness(self.model, self.probes))

    def test_review_rejects_both_unrelated_witness_and_unsupported_conclusion(self):
        admissible = witness(self.model, self.probes)
        with self.assertRaisesRegex(ValueError, "previously indistinguishable"):
            reviewer.check_witness(self.case, self.probes, [admissible[0], admissible[0]])
        program = serialize(reviewer.observation_scope(self.case, self.probes), "supported")
        with self.assertRaisesRegex(ValueError, "unsupported verdict"):
            reviewer.qualification_metrics(self.case, self.probes, program)
        for requested in (["unspecified-probe"], ["restore-marker-observation"] * 2, ["witness-marker-observation", "restore-marker-observation"]):
            with self.assertRaisesRegex(ValueError, "distinct admitted probes"):
                reviewer.select_probes(self.case, requested)

    def test_public_inventory_cannot_supply_code_or_production_authority(self):
        cases = reviewer.read_intake(INTAKE, digest(INTAKE))
        with self.assertRaisesRegex(ValueError, "expected pin"):
            reviewer.read_inventory(INVENTORY, "0" * 64, cases)
        raw = json.loads(INVENTORY.read_bytes())
        raw["observations"][0]["production_authority"] = True
        with TemporaryDirectory() as folder:
            path = Path(folder) / "untrusted.json"
            path.write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError, "malformed observation"):
                reviewer.read_inventory(path, digest(path), cases)

    def test_executable_program_requires_matching_review_and_consistent_probes(self):
        program, _states = exact_plan(self.model, self.probes)
        examples = witness(self.model, self.probes)
        artifact = {"schema": reviewer.CANDIDATE, "intake_sha256": digest(INTAKE),
                    "inventory_sha256": digest(INVENTORY), "case": self.case.identity,
                    "added_probes": [probe.name for probe in self.probes],
                    "witness": examples, "program": program, **reviewer.NO_AUTHORITY}
        with TemporaryDirectory() as folder:
            state = Path(folder)
            candidate = retain(state / "composition-candidates", artifact)
            args = (state, INTAKE, digest(INTAKE), INVENTORY, digest(INVENTORY), candidate)
            checked = reviewer.review(*args)
            probes = (*self.case.installed, *self.probes)
            observations = {probe.name: reviewer.evaluate(probe.routes, examples[0]) for probe in probes}
            result = reviewer.run_diagnostic(*args, checked["review_receipt"], observations)
            self.assertEqual(result["verdict"], "supported")
            self.assertFalse(result["production_authority"])
            with self.assertRaisesRegex(ValueError, "use admitted Boolean diagnostics"):
                reviewer.run_diagnostic(*args, checked["review_receipt"], {**observations, "operator-command": True})
            failed = retain(state / "composition-candidates", {**artifact, "approval_authority": True})
            with self.assertRaisesRegex(ValueError, "changed independently pinned inputs or authority"):
                reviewer.review(*args[:-1], failed)


if __name__ == "__main__":
    unittest.main()
