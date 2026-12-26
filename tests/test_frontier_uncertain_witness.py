"""Synthetic one-second occupations and matched nominal cost checks."""

from copy import deepcopy
from itertools import product
import unittest

from qualification.frontier_uncertain import witness


class Accounting(unittest.TestCase):
    def test_second_boundary_overrun_and_overlapping_breaches(self):
        base = [50] * 144
        base[48] = 110
        appointments = dict(stop=600, jobs=[dict(id='a', start=489, end=490),
                                           dict(id='b', start=490, end=491)])
        work = {'a': [61, 51, 1, 2], 'b': [59, 50, 1, 4]}
        result = witness.score(appointments, work, base, 100)
        self.assertEqual(result, dict(accepted=2, finished=2, failed=0, interrupted=0, late=0,
                                      delayed_s=1, core_s=358, job_ws=6061, base_ws=1_476_000,
                                      base_peak=110, peak=161, active_peak=161, excess_s=61,
                                      base_over_s=600, added_over_s=1, clean=1))
        self.assertEqual(witness.net(result, 600), 75 * 3_600_000 - 6061 * 15 - 51 * 180_000)
        self.assertEqual(witness.net(result, 600, move=0), witness.net(result, 720))

    def test_no_retries_or_missing_energy(self):
        slots = [718, 719, 780, 781, 959]
        plan = dict(stop=720, jobs=[dict(id=str(t), start=t, end=t+1) for t in slots])
        jobs = {'718': [121, 100, 0, 3], '719': [10, 200, 1, 3], '780': [60, 50, 1, 2],
                '781': [0, 500, 1, 2], '959': [80, 25, 1, 5]}
        m = witness.score(plan, jobs, [0] * 144, 100)
        self.assertEqual((m['interrupted'], m['late'], m['failed'], m['delayed_s']), (2, 1, 2, 60))
        self.assertEqual((m['clean'], m['finished'], m['core_s']), (1, 1, 120))
        self.assertEqual((m['job_ws'], m['peak'], m['excess_s']), (16_500, 100, 0))
        for field, value in [('start', 720), ('end', 722), ('id', '718')]:
            bad = deepcopy(plan)
            bad['jobs'][1][field] = value
            with self.assertRaises(ValueError):
                witness.score(bad, jobs, [0] * 144, 100)

    def test_ordered_ties_signs_and_idle_costs(self):
        empty = witness.score(witness.IDLE, {}, [0] * 144, 100)
        rows = {(d, k): dict(net=0, metrics=empty, wall_ns=0, stop=720)
                for d in range(70, 154) for k in witness.METHODS}
        days = witness.SHIFTS['A']
        tie = witness._comparison(rows, days)
        self.assertEqual(tie['best'], 'shortest')
        self.assertEqual((tie['weeks']['ties'], tie['weeks']['tail_denominator']), (6, 1))
        for d in days:
            for k in witness.METHODS[:-1]:
                rows[d, k]['wall_ns'] = 100
            rows[d, 'guard']['net'] = 0 if d < 77 else 3_600_000
        result = witness._comparison(rows, days)
        self.assertEqual(result['best'], 'idle')
        self.assertEqual(result['delta']['after_compute'], 35 * 36_000_000_000_000 - 4200 * 1015)
        self.assertEqual((result['weeks']['wins'], result['weeks']['tail_denominator']), (5, 32))
        self.assertTrue(result['gate'])
        rows[70, 'guard']['net'] = -1
        self.assertFalse(witness._comparison(rows, days)['gate'])

    def test_all_prices_and_changed_tariff_cost(self):
        empty = witness.score(witness.IDLE, {}, [0] * 144, 100)
        rows = {(d, k): dict(net=0, metrics=empty, wall_ns=0 if k == 'idle' else 10, stop=720)
                for d in range(70, 154) for k in witness.METHODS}
        groups = {k: witness._comparison(rows, days) for k, days in witness.SHIFTS.items()}
        prices = []
        for v, t, p, m in [*product([25, 100, 300], [5, 15, 40], [0, 50, 200], [5]), (100, 15, 50, 0)]:
            cost = -420 * (1000 + t)
            totals = {k: cost if k != 'idle' else 0 for k in witness.METHODS}
            prices.append(dict(value=v, tariff=t, peak=p, move=m, best='idle', delta=cost, after_compute=totals))
        saved = dict(cohorts={k: g | dict(prices=prices) for k, g in groups.items()})
        self.assertEqual(witness._check_summary(saved, rows, groups), 56)
        prices[-1]['after_compute']['guard'] -= 1
        with self.assertRaisesRegex(ValueError, 'price differs'):
            witness._check_summary(saved, rows, groups)
