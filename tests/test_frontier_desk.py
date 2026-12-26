"""Offline controls on bounded synthetic scenarios, without held-out reads."""

from copy import deepcopy
from random import Random
from unittest import TestCase

from qualification.frontier_resilience.desk.controls import field, solve, verify


def rows(values):
    return ('date,time,watts\n' + ''.join(
        f'2024-02-29,{field.clock(i)},{"" if w is None else w}\n'
        for i, w in enumerate(values))).encode('ascii')


def request(jobs, points, power, reserve):
    return dict(date='2024-02-29', window={'ready': 100, 'deadline': 140}, proposed_start=119,
                minutes=3, points=points, queue=dict(import_limit_watts=power, jobs=jobs),
                reserve_watts=reserve)


def job(name, load=1):
    return dict(id=name, ready=119, deadline=122, duration=3, load_watts=load)


class ControlsTests(TestCase):
    def compare(self, raw, req):
        saved = deepcopy(req)
        result = solve(raw, req, 'sparse')
        for method in ('dense', 'packed'):
            self.assertEqual(result, solve(raw, req, method))
        self.assertEqual(saved, req)
        verify(raw, req, result)
        return result

    def test_nearest_then_earliest_and_stable_admission_order(self):
        raw = rows([0] * 1440)
        req = request([job('first'), job('second')], [100, 100], 1, 0)
        result = self.compare(raw, req)
        self.assertEqual(len(result['sensitivity']), 1)
        self.assertEqual(result['recommended']['start'], 116)
        self.assertEqual(result['recommended']['jobs'], [{'id': 'first', 'start': 119, 'end': 122}])
        self.assertIsNone(result['proposed']['peak_watts'])
        self.assertIsNone(result['without_maintenance']['start'])
        self.assertIsNone(result['without_maintenance']['end'])
        self.assertEqual(len(result['scores_by_start_from_ready']), 38)
        for field_name in ('jobs', 'initial_jobs'):
            wrong = deepcopy(result)
            wrong['recommended'][field_name][0]['id'] = 'second'
            with self.assertRaises(ValueError):
                verify(raw, req, wrong)

    def test_full_day_missing_and_high_readings(self):
        samples = [1_000_000_000] * 1440
        samples[119:122] = [0, 0, 0]
        req = request([job('full-load', 100000)], [50], 100000, 0)
        req.update(window={'ready': 0, 'deadline': 1440}, proposed_start=0, minutes=1440)
        result = self.compare(rows(samples), req)
        self.assertEqual(result['scores_by_start_from_ready'], [0])
        self.assertEqual(result['without_maintenance']['peak_watts'], 100000)
        samples[120] = None
        self.assertEqual(self.compare(rows(samples), req)['without_maintenance']['score'], 0)

    def test_reserve_sweep_and_output_refusals(self):
        raw = rows([0] * 1440)
        req = request([job('j', 80)], [42], 101, 21)
        result = self.compare(raw, req)
        self.assertEqual([r['reserve_watts'] for r in result['sensitivity']], [0, 21, 32])
        self.assertEqual([r['score'] for r in result['sensitivity']], [42, 42, 0])
        wrong = deepcopy(result)
        wrong['sensitivity'][-1]['score'] = False
        with self.assertRaises(ValueError):
            verify(raw, req, wrong)
        for reserve in (-1, 101, True, 1.5, None):
            with self.assertRaises(ValueError):
                solve(raw, req | {'reserve_watts': reserve}, 'dense')
        with self.assertRaises(ValueError):
            solve(rows([1_000_000_001] * 1440), req, 'packed')

    def test_fragmented_windows_and_unsorted_deadlines(self):
        rng = Random(103)
        for _ in range(10):
            raw = rows([rng.choice([None, 0, 1, 1, 2, 3]) for _ in range(1440)])
            jobs = []
            for i in range(6):
                a = rng.randrange(90, 133)
                jobs.append(dict(id=str(i), ready=a, deadline=a + rng.randint(8, 35),
                                 duration=rng.randint(1, 7), load_watts=rng.randint(1, 4)))
            req = request(jobs, [rng.randint(1, 3) for _ in jobs], 5, rng.randint(0, 4))
            self.compare(raw, req)
