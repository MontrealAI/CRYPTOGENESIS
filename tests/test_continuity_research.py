from copy import deepcopy
from itertools import product
import unittest

from cryptogenesis.continuity_research import TASK_SCHEMA, Task, Worlds, make_judgment, recommend, verify_judgment
from qualification.continuum_research import workload_identity


def question():
    return {
        "schema": TASK_SCHEMA,
        "id": "prepared-custody",
        "checks": [{"id": "long-route", "units": 3}, {"id": "checkpoint-anchor", "units": 1},
                   {"id": "custody-current", "units": 1}],
        "requirements": [
            {"id": "custody", "routes": [["custody-current"], ["long-route", "checkpoint-anchor"]]},
            {"id": "integrity", "routes": [["checkpoint-anchor"]]},
        ],
        "budget": 3,
    }


class ContinuityResearchTests(unittest.TestCase):
    def test_all_partial_assignments_agree_with_independent_enumeration(self):
        task = Task.read(question())
        model = Worlds(task)
        for values in product((None, False, True), repeat=len(task.checks)):
            observations = {
                name: value for (name, _cost), value in zip(task.checks, values) if value is not None
            }
            if sum(dict(task.checks)[name] for name in observations) > task.budget:
                continue
            certificate = make_judgment(task, model, observations)
            self.assertEqual(verify_judgment(task, certificate, observations.__getitem__), certificate["verdict"])

    def test_adaptive_probe_prioritizes_binding_checkpoint(self):
        task = Task.read(question())
        self.assertEqual(recommend(task, {})["next_check"], "checkpoint-anchor")
        refuted = recommend(task, {"checkpoint-anchor": False})
        self.assertEqual(refuted["judgment"]["verdict"], "refuted")
        self.assertIsNone(refuted["next_check"])

    def test_specialist_values_resolution_and_claims_a_tight_budget(self):
        task = Task.read(question())
        model = Worlds(task)
        self.assertEqual(model.inspect(model.universe, 3, "specialist")[0], "checkpoint-anchor")
        self.assertEqual(model.inspect(model.universe, 0, "specialist"), [])

    def test_unsupported_and_misstated_observations_fail_closed(self):
        task = Task.read(question())
        certificate = make_judgment(task, Worlds(task), {"checkpoint-anchor": True})
        with self.assertRaisesRegex(ValueError, "unsupported"):
            verify_judgment(task, certificate, lambda _probe: False)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            verify_judgment(task, {**certificate, "verdict": "supported"}, lambda _probe: True)
        with self.assertRaisesRegex(ValueError, "misstates"):
            verify_judgment(task, {**certificate, "units": 0}, lambda _probe: True)

    def test_old_judgment_cannot_be_reused_after_requirement_change(self):
        original = question()
        task = Task.read(original)
        certificate = make_judgment(task, Worlds(task), {"checkpoint-anchor": False})
        original["requirements"][-1]["routes"].append(["custody-current"])
        with self.assertRaisesRegex(ValueError, "scope"):
            verify_judgment(Task.read(original), certificate, lambda _probe: False)

    def test_syntactic_reordering_cannot_double_count_a_successor(self):
        first = question()
        second = deepcopy(first)
        second["id"] = "witness-assurance"
        second["checks"].reverse()
        second["requirements"].reverse()
        second["requirements"][-1]["routes"].reverse()
        self.assertEqual(workload_identity(Task.read(first)), workload_identity(Task.read(second)))
