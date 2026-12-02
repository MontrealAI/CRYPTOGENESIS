from itertools import product
import unittest

from cryptogenesis.continuity_program import conventional_program, validate_program
from cryptogenesis.continuity_research import TASK_SCHEMA, Task, Worlds
from qualification.continuity_selection import RECIPES, construct, influence_masks


def task(routes, budget):
    return Task.read({
        "schema": TASK_SCHEMA, "id": "review-evidence",
        "checks": [{"id": name, "units": units} for name, units in (("pin", 1), ("witness", 2), ("review", 3), ("alternate", 1))],
        "requirements": [{"id": "independent-evidence", "routes": routes}], "budget": budget,
    })


class ContinuitySelectionTests(unittest.TestCase):
    def test_influence_mask_recognizes_irrelevant_boolean_dimensions(self):
        model = Worlds(task([["pin"]], 5))
        result = influence_masks(model)
        self.assertEqual(result["pin"], model.universe)
        self.assertTrue(all(result[name] == 0 for name in ("witness", "review", "alternate")))

    def test_pruning_and_cost_bound_preserve_exact_specialist_score(self):
        probes = (
            [["pin"]], [["witness", "pin"], ["alternate", "!review"]],
            [["!pin", "review"], ["!witness", "review"], ["alternate"]],
            [["!pin", "review"], ["review", "pin"]],
        )
        for routes, budget in product(probes, range(8)):
            specification = task(routes, budget)
            expected, _ = conventional_program(specification)
            reference = validate_program(specification, expected)
            for recipe in RECIPES.values():
                generated, _ = construct(specification, recipe)
                observed = validate_program(specification, generated)
                self.assertEqual(
                    (observed["resolved"], observed["evidence_units"]),
                    (reference["resolved"], reference["evidence_units"]),
                )

    def test_proof_filters_reduce_work_without_hiding_expensive_controls(self):
        specification = task([["pin"]], 6)
        _, ablated = construct(specification, ("direct", False, False))
        _, pruned = construct(specification, RECIPES["bound-direct"])
        self.assertGreater(pruned["irrelevant_pruned"], 0)
        self.assertLess(pruned["states"], ablated["states"])
