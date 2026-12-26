"""Exercise the shared-pass controls independently of the batch candidate."""

from random import Random
from unittest import TestCase

from qualification.frontier_resilience import alternatives, batch_controls
from tests.test_frontier_alternatives import enumerate_plans


class BatchControlTests(TestCase):
    def check(self, profiles, queue, points, durations, reference):
        args = profiles, queue, points
        expected = tuple(reference(*args, m) for m in durations)
        for method in (batch_controls.conventional_many, batch_controls.assisted_many):
            self.assertEqual(method(*args, durations), expected, method.__name__)

    def test_unusable_middle_job_cannot_erase_both_neighbor_cuts(self):
        queue = {'import_limit_watts': 1, 'jobs': [
            dict(id=str(t), ready=t, deadline=t + 1, duration=1, load_watts=1)
            for t in (0, 30, 1439)]}
        for mask in (0, (1 << 1440) - 1):
            self.check({0: mask}, queue, (20, 100, 50), (0, 1, 30, 60, 1438, 1440, 1), enumerate_plans)

    def test_small_fragmented_and_unsorted_calendars(self):
        rng = Random(734)
        for i in range(18):
            offset = (0, 750, 1430)[i % 3]
            mask = rng.getrandbits(10) << offset
            profiles = {0: mask, 1: mask | (rng.getrandbits(10) << offset)}
            jobs = []
            for j in range(5):
                ready = offset + rng.randrange(10)
                deadline = rng.randint(ready + 1, offset + 10)
                jobs.append(dict(id=str(j), ready=ready, deadline=deadline, load_watts=rng.randint(1, 2),
                                 duration=rng.randint(1, deadline - ready)))
            points = (1, 2, 4, 8, (112, 113, 32752, 32753)[i % 4])
            self.check(profiles, dict(import_limit_watts=2, jobs=jobs), points, (9, 1, 5, 2), enumerate_plans)

    def test_six_lengths_match_separate_dense_controls(self):
        rng = Random(10)
        jobs = []
        for j in range(48):
            ready = rng.randrange(1300)
            jobs.append(dict(id=str(j), ready=ready, deadline=ready + 140,
                             duration=rng.randint(1, 40), load_watts=rng.randint(1, 2)))
        profiles = {0: rng.getrandbits(1440), 1: (1 << 1440) - 1}
        self.check(profiles, dict(import_limit_watts=2, jobs=jobs), tuple(range(1, 49)),
                   (15, 30, 45, 60, 90, 120), alternatives.conventional)
