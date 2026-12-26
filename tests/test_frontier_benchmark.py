"""Enforce the frozen per-seed timing rule and exact outcomes for every call."""

import tracemalloc
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical
from qualification.frontier_resilience import benchmark


def cohort():
    def record(value):
        return {'ns': [[value, value] for _ in range(9)], 'peak_bytes': 256}

    return [{stage: {'retained': record(90), 'conventional': record(100), 'assisted': record(100)}
             for stage in ('g1', 'g2')} for _ in range(18)]


class BenchmarkTests(TestCase):
    def setUp(self):
        job = dict(id='a', ready=0, deadline=1, duration=1, load_watts=1)
        self.case = ({1: 1}, dict(import_limit_watts=2, jobs=[job]), (7,), 1440, (7, (0,)))

    def test_timings_rotate_and_allocation_run_is_separate(self):
        order = []
        for module, name in ((benchmark.solver, 'solve'), (benchmark.alternatives, 'conventional'),
                             (benchmark.alternatives, 'assisted')):
            def run(*args, fn=getattr(module, name), label=name):
                order.append((label, args[-1], tracemalloc.is_tracing()))
                return fn(*args)

            self.enterContext(patch.object(module, name, run))
        result = benchmark.measure(*self.case)
        canonical(result)
        cycle = ['solve', 'conventional', 'assisted']
        expected = []
        for stage, minutes in (('g1', 0), ('g2', 1440)):
            for _ in range(3):
                for offset in range(3):
                    expected.extend((name, minutes, False) for name in cycle[offset:] + cycle[:offset])
            expected.extend((name, minutes, True) for name in cycle)
            for record in result[stage].values():
                self.assertEqual(len(record['ns']), 9)
                self.assertGreater(record['peak_bytes'], 0)
        self.assertEqual(order, expected)

    def test_reject_a_single_disagreement_even_if_untimed(self):
        def bad_result(*args):
            if args[-1] and tracemalloc.is_tracing():
                return 7, (False,)  # Python equality alone would accept this as zero.
            return (7, (0,)) if args[-1] else (7, ())

        with patch.object(benchmark.alternatives, 'assisted', bad_result):
            with self.assertRaisesRegex(ValueError, 'g2 assisted allocation run'):
                benchmark.measure(*self.case)
        self.assertFalse(tracemalloc.is_tracing())
        with self.assertRaisesRegex(ValueError, 'g2 retained repetition 1'):
            benchmark.measure(*self.case[:-1], (7, (1,)))
        with self.assertRaises(ValueError):
            benchmark.measure(*self.case, repetitions=8)

    def test_threshold_is_inclusive_both_resources_and_both_alternatives(self):
        cases = cohort()
        cases[0]['g1']['retained']['ns'][0] = [10_000, 10_000]  # Excluded by the median.
        cases[0]['g1']['retained']['peak_bytes'] = 999
        result = benchmark.summary(cases)
        canonical(result)
        self.assertTrue(result['g1']['speed_pass'])
        self.assertEqual(result['g1']['sum_of_medians_ns']['retained'], [1620, 1620])
        self.assertEqual(result['g1']['max_peak_bytes']['retained'], 999)
        for name in ('conventional', 'assisted'):
            for k in (0, 1):
                cases = cohort()
                for pair in cases[4]['g2'][name]['ns']:
                    pair[k] = 99
                result = benchmark.summary(cases)
                self.assertTrue(result['g1']['speed_pass'])
                self.assertFalse(result['g2']['speed_pass'])

    def test_disclose_losing_tasks_and_refuse_incomplete_samples(self):
        cases = cohort()
        cases[5]['g1']['assisted']['ns'] = [[89, 120] for _ in range(9)]
        losses = benchmark.summary(cases)['g1']['per_task_losses']
        self.assertEqual(losses['assisted'], {'wall': [5], 'cpu': []})
        with self.assertRaises(ValueError):
            benchmark.summary(cases[1:])
        cases[7]['g2']['retained']['ns'].pop()
        with self.assertRaises(ValueError):
            benchmark.summary(cases)
