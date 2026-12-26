"""Check the independent verifier against literal placement enumeration."""

from itertools import product
from unittest import TestCase

from qualification import frontier_dispatch
from qualification.frontier_resilience import oracle


def enumerate_all(samples, queue, points, outage):
    schedules = [(0, 0)]
    for job, priority in zip(queue['jobs'], points, strict=True):
        duration = job['duration']
        taken = []
        for free, value in schedules:
            for start in range(max(free, job['ready']), job['deadline'] - duration + 1):
                if all(t not in outage and samples[t] is not None
                       and samples[t] + job['load_watts'] <= queue['import_limit_watts']
                       for t in range(start, start + duration)):
                    taken.append((start + duration, value + priority))
        schedules.extend(taken)
    return max(value for _, value in schedules)


class FrontierOracleTests(TestCase):
    def test_exhaustive_all_readings_and_outages(self):
        queue = {'import_limit_watts': 2, 'jobs': [
            {'id': 'wide', 'ready': 0, 'deadline': 5, 'duration': 3, 'load_watts': 1},
            {'id': 'early', 'ready': 0, 'deadline': 3, 'duration': 1, 'load_watts': 2},
            {'id': 'exact', 'ready': 3, 'deadline': 5, 'duration': 2, 'load_watts': 1}]}
        for samples in product((None, 0, 1), repeat=5):
            for points in ((9, 4, 4), (2, 3, 5)):
                base = enumerate_all(samples, queue, points, ())
                self.assertEqual(oracle.optimum(samples, queue, points, 0), (base, ()))
                for minutes in range(1, 6):
                    expected = tuple(enumerate_all(samples, queue, points, range(s, s + minutes))
                                     for s in range(6 - minutes))
                    self.assertEqual(oracle.optimum(samples, queue, points, minutes), (base, expected))

    def test_generator_design_on_development_seed(self):
        generated = list(oracle.cases(0))
        self.assertEqual(generated, list(oracle.cases(0)))
        self.assertNotEqual(generated, list(oracle.cases(1)))
        self.assertEqual(len(generated), 18)
        self.assertEqual({(date, len(points)) for date, _, points, _ in generated},
                         set(product(oracle.DATES, (8, 12, 18, 24, 36, 48))))
        for _, queue, points, minutes in generated:
            frontier_dispatch.validate_queue(queue)
            self.assertEqual(len(points), len(queue['jobs']))
            self.assertTrue(all(1 <= p <= 100 for p in points))
            self.assertIn(queue['import_limit_watts'], (1600, 2600, 4200))
            self.assertTrue(all(job['load_watts'] in (250, 500, 900) for job in queue['jobs']))
            self.assertIn(minutes, (15, 30, 45, 60, 90, 120))

    def test_reject_invalid_quantities(self):
        queue = {'import_limit_watts': 1, 'jobs': [
            {'id': 'x', 'ready': 0, 'deadline': 1, 'duration': 1, 'load_watts': 1}]}
        for points, minutes in [((1,), True), ((1,), -1), ((1,), 2), ((), 0), ((True,), 0), ((0,), 0)]:
            with self.assertRaises(ValueError):
                oracle.optimum((0,), queue, points, minutes)
