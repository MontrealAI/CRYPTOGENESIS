"""Test the bounded priority planner and its maintenance successor."""

from unittest import TestCase

from qualification.frontier_resilience import solver


class PriorityTests(TestCase):
    def setUp(self):
        self.queue = {'import_limit_watts': 2, 'jobs': [
            dict(id=str(i), ready=start, deadline=end, duration=size, load_watts=1)
            for i, (start, end, size) in enumerate(((0, 2, 2), (0, 4, 4), (2, 4, 2)))]}
        self.profiles = {1: 15}
        self.points = (3, 9, 3)

    def test_weighted_and_replanned(self):
        base, curve = solver.solve(self.profiles, self.queue, self.points, 1)
        self.assertEqual((base, curve[:5]), (9, (3, 3, 3, 3, 9)))
        for i in range(5):
            plan = solver.schedule(self.profiles, self.queue, self.points, i, 1)
            solver.verify([1] * 4, self.queue, self.points, plan, curve[i], i, 1)
        self.assertEqual(plan, [{'id': '1', 'start': 0, 'end': 4}])
        for samples, t in [([1] * 4, 3), ([1, None, 1, 1], 4), ([1, 2, 1, 1], 4)]:
            with self.assertRaises(ValueError):
                solver.verify(samples, self.queue, self.points, plan, base, t, 1)

    def test_only_bounded_quantities_and_supported_headroom(self):
        for points, minutes in [((1, 1), 1), ((1, True, 1), 1), ((1, 101, 1), 1),
                                (self.points, True), (self.points, 1441), (self.points, -1)]:
            with self.assertRaises(ValueError):
                solver.validate(self.profiles, self.queue, points, minutes)
        with self.assertRaises(ValueError):
            solver.validate({}, self.queue, self.points, 1)

    def test_earliest_minimax_then_total(self):
        self.assertEqual(solver.recurring([(10, (10, 7, 7, 7)), (10, (6, 8, 10, 10))]), (3, 3, 2))
