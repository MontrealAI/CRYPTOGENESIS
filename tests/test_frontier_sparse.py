"""Check the sparse cut bounds independently on synthetic minute readings."""

from random import Random
from unittest import TestCase

from qualification.frontier_resilience import oracle, solver, sparse


class SparseTests(TestCase):
    def check(self, readings, jobs, points, lengths):
        profiles = {limit: sum(1 << t for t, w in enumerate(readings) if w is not None and w <= limit)
                    for limit in (0, 1)}
        queue = {'import_limit_watts': 2, 'jobs': jobs}
        solver.validate(profiles, queue, points, 0)
        args = profiles, queue, points
        self.assertEqual(sparse.solve(*args, 0), oracle.optimum(readings, queue, points, 0))
        results = sparse.solve_many(*args, lengths)
        for curve, minutes in zip(results, lengths, strict=True):
            raw = oracle.optimum(readings, queue, points, minutes)
            self.assertEqual(curve, raw)
            self.assertEqual(sparse.solve(*args, minutes), raw)

    def test_empty_and_full_masks_with_out_of_order_jobs(self):
        jobs = [dict(id=str(i), ready=a, deadline=b, duration=d, load_watts=2)
                for i, (a, b, d) in enumerate(((1, 10, 9), (0, 1, 1), (5, 45, 6),
                                              (0, 1440, 87), (1439, 1440, 1)))]
        for value in (None, 0):
            self.check([value] * 1440, jobs, (3, 3, 1, 2, 1), [1440, 1439, 1, 60, 1])

    def test_fragmented_capacity_and_tied_choices(self):
        random = Random(1163)
        for case in range(20):
            readings = [random.choice([None, 0, 0, 0, 1]) for _ in range(1440)]
            jobs = []
            for i in range(9):
                start = random.randint(500, 600)
                jobs.append(dict(id=str(i), ready=start, deadline=start + random.randint(8, 70),
                                 duration=random.randint(1, 8), load_watts=random.randint(1, 2)))
            lengths = (15, 30, 45, 60, 90, 120) if case % 2 else (2, 13, 54, 999, 1440)
            self.check(readings, jobs, [random.randint(1, 4) for _ in jobs], lengths)
