from unittest import TestCase

from qualification.validation_transcendence import quorum_model
from qualification.validator_bounds import bounds


class ValidatorBoundsTests(TestCase):
    def test_matches_exhaustive_small_quorum_intersection(self):
        for size in (4, 7, 13):
            exact = quorum_model(size)
            projected = bounds(size)
            self.assertEqual(projected["quorum"], exact["quorum"])
            self.assertEqual(projected["minimum_quorum_overlap"], exact["minimum_overlap"])
            self.assertEqual(projected["byzantine_fault_budget"], exact["fault_budget"])

    def test_one_and_one_trillion_have_exact_arithmetic(self):
        single = bounds(1)
        self.assertEqual((single["quorum"], single["byzantine_fault_budget"]), (1, 0))
        self.assertFalse(single["native_genesis_seat_count_supported"])
        population = 10**12
        large = bounds(population)
        self.assertEqual(large["quorum"], 666_666_666_667)
        self.assertEqual(large["directed_full_mesh_exchanges_per_phase"], population * (population - 1))
        self.assertFalse(large["within_bounded_test_roster_limit"])
        with self.assertRaises(ValueError):
            bounds(True)
