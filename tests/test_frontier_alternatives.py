"""Synthetic checks of all score kernels against literal enumeration."""

from random import Random
from unittest import TestCase

from qualification.frontier_resilience.alternatives import assisted, conventional
from qualification.frontier_resilience.solver import solve


def enumerate_plans(profiles, queue, points, minutes):
    """Keep every plan on tiny calendars and rule out overlaps explicitly."""
    plans = [(0, 0, 0)]
    for job, reward in zip(queue['jobs'], points, strict=True):
        mask = profiles[queue['import_limit_watts'] - job['load_watts']]
        length = job['duration']
        for end, score, used in plans.copy():
            for start in range(max(end, job['ready']), job['deadline'] - length + 1):
                span = ((1 << length) - 1) << start
                if span & mask == span:
                    plans.append((start + length, score + reward, used | span))
    optimum = max(score for _, score, _ in plans)
    if not minutes:
        return optimum, ()
    curve = []
    for t in range(1441 - minutes):
        outage = ((1 << minutes) - 1) << t
        curve.append(max(score for _, score, used in plans if not used & outage))
    return optimum, tuple(curve)


class ComparatorTests(TestCase):
    def check(self, profiles, queue, points, minutes):
        args = (profiles, queue, points, minutes)
        expected = enumerate_plans(*args)
        for method in (conventional, assisted, solve):
            self.assertEqual(method(*args), expected, method.__name__)

    def test_fragmented_calendars_and_packed_lane_boundaries(self):
        random = Random(731)
        for case in range(36):
            offset = (0, 106, 1430)[case % 3]
            mask = random.getrandbits(10) << offset
            profiles = {0: mask, 1: mask | (random.getrandbits(10) << offset)}
            jobs = []
            for i in range(4):
                ready = offset + random.randrange(9)
                deadline = random.randint(ready + 1, offset + 10)
                jobs.append(dict(id=str(i), ready=ready, deadline=deadline,
                                 duration=random.randint(1, deadline - ready),
                                 load_watts=random.randint(1, 2)))
            points = (1, 2, 4, (1, 120, 121, 32760, 32761, 65535)[case // 6])
            queue = dict(import_limit_watts=2, jobs=jobs)
            self.check(profiles, queue, points, 0)
            self.check(profiles, queue, points, random.randint(1, 9))

    def test_full_day_outage_and_disjoint_endpoints(self):
        jobs = [dict(id=str(i), ready=i, deadline=i + 1, duration=1, load_watts=1)
                for i in (0, 1439)]
        for mask in (0, (1 << 1440) - 1):
            for minutes in (1, 1438, 1439, 1440):
                self.check({0: mask}, dict(import_limit_watts=1, jobs=jobs), (100, 80), minutes)
