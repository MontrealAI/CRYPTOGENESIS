"""Differential verification of the shared maintenance cover on synthetic rows."""

from random import Random
from unittest import TestCase

from qualification.frontier_resilience import durations, oracle, solver


class DurationTests(TestCase):
    def check(self, readings, jobs, points, lengths):
        profiles = {limit: sum(1 << i for i, watts in enumerate(readings)
                               if watts is not None and watts <= limit) for limit in (0, 1)}
        queue = {'import_limit_watts': 2, 'jobs': jobs}
        actual = durations.solve_many(profiles, queue, points, lengths)
        self.assertEqual(len(actual), len(lengths))
        for result, minutes in zip(actual, lengths, strict=True):
            expected = oracle.optimum(readings, queue, points, minutes)
            self.assertEqual(result, expected)
            self.assertEqual(result, solver.solve(profiles, queue, points, minutes))

    def test_empty_and_saturated_day(self):
        jobs = [dict(id=str(i), ready=i, deadline=i + 1, duration=1, load_watts=1)
                for i in (0, 30, 600, 1439)]
        for reading in (0, None):
            self.check([reading] * 1440, jobs, [1, 5, 5, 2], [1, 1439, 1440, 2, 90, 1])

    def test_ordered_jobs_with_tied_points_and_fragmented_capacity(self):
        random = Random(9507)
        for k in range(10):
            readings = [random.choice([None, 0, 0, 0, 1]) for _ in range(1440)]
            jobs = []
            for i in range(9):
                # The queue need not be sorted by release or completion time.
                ready = random.randint(650, 745)
                jobs.append(dict(id=str(i), ready=ready, deadline=ready + random.randint(8, 60),
                                 duration=random.randint(1, 8), load_watts=random.randint(1, 2)))
            lengths = (15, 30, 45, 60, 90, 120) if k % 2 else (120, 1, 1440, 42)
            self.check(readings, jobs, [random.randint(1, 4) for _ in jobs], lengths)

    def test_bad_duration_sets(self):
        for bad in ([], [True], [0], [1441], [1] * 7):
            with self.assertRaises(ValueError):
                durations.solve_many({}, {}, (), bad)
