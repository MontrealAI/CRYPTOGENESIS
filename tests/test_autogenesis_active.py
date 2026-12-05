import unittest

from qualification.autogenesis_rsi import active_planner as planner, active_study as study


class ActiveAssuranceTests(unittest.TestCase):
    def test_complete_monotone_model_counts(self):
        self.assertEqual([len(planner.monotone_models(n)) for n in range(6)],
                         [2, 3, 6, 20, 168, 7581])

    def test_observation_planner_replays_in_an_independent_interpreter(self):
        cell = {"costs": [1, 3, 3, 3, 3]}
        train = [{"world": 1, "accept": True}, {"world": 30, "accept": False}]
        coverage, spent, tree = planner.compiler(tuple(cell["costs"]), *planner.bounds(
            planner.fit(planner.monotone_models(5), train)), 4)
        self.assertEqual((coverage, spent), (32, -32))
        for world in range(32):
            self.assertEqual(study.execute(tree, world, cell, 4, "G1", train), (bool(world & 1), 1))

    def test_unknown_and_contradictory_cases_have_no_authority(self):
        self.assertEqual(planner.compiler((1,) * 5, *planner.bounds(()), 4), (0, 0, {"label": None}))
        self.assertEqual(study.controls(), 5)

    def test_value_probe_can_prefer_a_budget_relevant_partition(self):
        models = (planner.FEATURES[0], planner.FEATURES[1], planner.FEATURES[0] | planner.FEATURES[1])
        choice = planner.useful_probe(models, (2, 1), (1, 4, 4, 4, 4), 1, 1, 1)
        self.assertEqual(choice, 2)
