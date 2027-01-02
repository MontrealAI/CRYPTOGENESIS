"""Retaining the same work, with independent exhaustive checks of peak power."""

from random import Random
from unittest import TestCase
from unittest.mock import patch

from qualification.frontier_resilience import field, margin, margin_ref


def enumerate_peaks(samples, jobs, start, minutes, free=0, peak=0):
    if not jobs:
        yield peak
        return
    job, *tail = jobs
    for a in range(max(free, job['ready']), job['deadline'] - job['duration'] + 1):
        b = a + job['duration']
        if None in samples[a:b] or (a < start + minutes and start < b):
            continue
        high = max(peak, max(samples[a:b]) + job['load_watts'])
        yield from enumerate_peaks(samples, tail, start, minutes, b, high)


class MarginTests(TestCase):
    def test_all_placements(self):
        rng = Random(127)
        for i in range(500):
            samples = [rng.choice([None, 0, 1, 3, 7]) for _ in range(12)]
            jobs = []
            for _ in range(1 + i % 4):
                a = rng.randrange(7)
                jobs.append(dict(ready=a, deadline=rng.randint(a + 3, 12),
                                 duration=rng.randint(1, 3), load_watts=rng.randint(1, 4)))
            args = samples, jobs, rng.randrange(10), rng.randint(1, 3)
            correct = min(enumerate_peaks(*args), default=None)
            for fn in (margin.minimum, margin_ref.minimum):
                if correct is None:
                    with self.assertRaises(ValueError):
                        fn(*args)
                else:
                    self.assertEqual(correct, fn(*args))

    def test_public_job_set_and_one_watt_boundary(self):
        result = margin.analyze(*field.example())
        before = result['parent']
        self.assertEqual((before['score'], before['start'], before['end']), (82, 775, 835))
        self.assertEqual([j['id'] for j in before['jobs']], [j['id'] for j in result['schedule']])
        self.assertEqual((result['before_watts'], result['after_watts'], result['gain_watts']), (16, 378, 362))
        self.assertEqual(result['job_peak_watts'], 2722)
        self.assertLess(result['retained_points_at_one_watt_less'], 82)
        self.assertIn('378 W', margin.report(result))

    def test_refuse_disagreement_or_silent_loss(self):
        raw, case = field.example()
        with patch.object(margin_ref, 'minimum', return_value=3000), self.assertRaises(ValueError):
            margin.analyze(raw, case)
        with patch.object(margin_ref, 'minimum', return_value=2800), \
                patch.object(margin, 'minimum', return_value=2800), self.assertRaises(ValueError):
            margin.analyze(raw, case)

    def test_no_work_has_no_margin(self):
        raw, case = field.example()
        result = margin.analyze(raw, case | {'minutes': 1440, 'proposed_start': 0,
                                            'window': {'ready': 0, 'deadline': 1440}})
        self.assertEqual(result['schedule'], [])
        self.assertIsNone(result['gain_watts'])


class EvidenceTests(TestCase):
    def test_power_boundary_and_retained_example(self):
        from qualification.frontier_resilience import audit, reproduce_margin as replay

        raw, request = field.example()
        example = margin.analyze(raw, request)
        replay.same(example, audit.load(audit.ROOT / 'margin' / 'example.json'))
        watts = field.readings(raw, request['date'])
        replay.review(watts, request, example)
        selected = example['parent']
        options = list(replay.placements(watts, selected['jobs'], selected['start'], selected['end']))
        self.assertEqual(replay.count(options, 2722), 41400)
        self.assertEqual(replay.count(options, 2721), 0)
        with self.assertRaises(ValueError):
            replay.review(watts, request, example | {'after_watts': 379})

    def test_two_complete_cohorts_and_timing_records(self):
        from pathlib import Path
        from statistics import median
        from qualification.frontier_resilience import audit, reproduce_margin as replay

        root = audit.ROOT / 'margin'
        cohorts = audit.load(root / 'manifest.json')
        report = audit.load(root / 'report.json')
        reproduction = audit.load(root / 'reproduction.json')
        self.assertEqual(replay.sha256(Path(replay.__file__).read_bytes()), reproduction['checker_sha256'])
        self.assertEqual(replay.digest(cohorts), reproduction['manifest_sha256'])
        self.assertEqual(report['results'], reproduction['manifest_sha256'])
        self.assertEqual(report['freeze'], replay.FREEZE)
        self.assertEqual(len(cohorts), 2)
        for cohort, offset in zip(cohorts, (0, 8), strict=True):
            seed = int(replay.FREEZE[offset:offset + 8], 16)
            packet = audit.load(root / f'{seed}.json')
            self.assertEqual(cohort['seed'], seed)
            self.assertEqual(packet['seed'], seed)
            rows = packet['observations_ns']
            self.assertEqual(len(rows), 18)
            for cost, decision in zip(rows, cohort['decisions'], strict=True):
                self.assertEqual(set(cost), {'dp', 'search'} if decision['admitted'] else set())
                for pairs in cost.values():
                    self.assertEqual(len(pairs), 9)
                    for pair in pairs:
                        self.assertEqual(len(pair), 2)
                        self.assertTrue(all(type(n) is int and n > 0 for n in pair))
            for method in ('dp', 'search'):
                totals = [sum(median(p[i] for p in row[method]) for row in rows if row) for i in range(2)]
                self.assertEqual(totals, packet['sum_medians_ns'][method])
