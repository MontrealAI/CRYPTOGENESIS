"""Synthetic checks only. No historical inputs or output files are opened."""

from datetime import datetime, timedelta
from fractions import Fraction
from itertools import product
from random import Random
from shutil import which
from unittest import TestCase, skipUnless

from qualification.frontier_uncertain import experiment, witness


def example(*, count=1, seconds=600, watts=300, status=1, morning=False, **settings):
    first = datetime(2026, 3, 1)
    meter = ['date,time,watts']
    for i in range(1008):
        clock = first + timedelta(minutes=10*i)
        demand = 2000 if morning and 48 <= i % 144 < 56 else 100
        meter.append(f'{clock:%Y-%m-%d,%H:%M},{demand}')
    history = 'id,cores,limit,seconds,watts,status,allocated\n' + ''.join(
        f'h{i},1,360,{seconds},{watts},{status},1\n' for i in range(18))
    jobs = 'id,cores,limit\n' + ''.join(f'q{i},1,360\n' for i in range(count))
    return dict(date='2026-03-08', tags={}, meter='\n'.join(meter)+'\n', history=history,
                jobs=jobs, cap=1000, proposed=720, value=100, tariff=15, kW=50, penalty=20) | settings


@skipUnless(which('node'), 'Node is required to run the offline planner')
class Decisions(TestCase):
    def setUp(self):
        self.replay = self.enterContext(experiment.worker('replay'))

    def decide(self, method='guard', **kw):
        return self.replay(dict(q=example(**kw), method=method))

    def test_economic_abstention_even_when_peak_fits(self):
        direct = self.decide('direct', kW=1000)
        self.assertEqual(direct['assess'][0]['action'], 'admit')
        self.assertLess(direct['estimatedCents'], 0)
        for options in [dict(kW=1000), dict(value=0), dict(status=0), dict(status=5), dict(count=0)]:
            with self.subTest(options=options):
                plan = self.decide(**options)
                self.assertEqual((plan['kind'], plan['jobs'], plan['stop']), ('idle', [], 720))
                self.assertEqual(plan['estimatedCents'], 0)
                self.assertTrue(all(a['action'] == 'decline' for a in plan['assess']))

    def test_reserve_equality_and_postponement(self):
        exact = self.decide(watts=750)
        self.assertEqual(exact['stop'], 720)
        self.assertEqual(exact['assess'][0]['margin'], 150)
        self.assertEqual(exact['jobs'], [dict(id='q0', start=480, end=490)])
        self.assertEqual(self.decide(watts=751)['jobs'], [])
        self.assertEqual(self.decide('direct', watts=751)['assess'][0]['reason'], 'risk')
        delayed = self.decide(morning=True)
        self.assertEqual(delayed['assess'][0]['action'], 'postpone')
        self.assertEqual(delayed['jobs'], [dict(id='q0', start=560, end=570)])
        self.assertEqual(delayed['stop'], 720)

    def test_maintenance_shift_unlocks_two_exact_fits(self):
        # Two 210-minute jobs require an 11:30 outage and occupy the entire lane.
        options = dict(count=2, seconds=12600)
        fixed = self.decide('direct', **options)
        self.assertEqual((fixed['stop'], len(fixed['jobs'])), (720, 1))
        plan = self.decide(**options)
        self.assertEqual((plan['kind'], plan['stop']), ('moved', 690))
        self.assertEqual(plan['jobs'], [dict(id='q0', start=480, end=690),
                                        dict(id='q1', start=750, end=960)])
        self.assertEqual(plan['estimatedCents'], 149)  # 200 - 31.5 energy - 15 peak - 5 move
        self.assertEqual(plan['stress'], dict(clean=2, late=0, interrupted=0, excess_s=0))
        self.assertEqual({p['stop'] for p in plan['alternatives']}, set(range(600, 841, 30)))

    def test_all_controls_including_empty_queue_rotate_before_scoring(self):
        q = example(count=0)
        with experiment.worker('plan') as run:
            for i in range(2):
                p = run(q)
                order = [r['method'] for r in p['results']]
                self.assertEqual(order, experiment.METHODS[i:] + experiment.METHODS[:i])
                self.assertEqual(p['jobs'], [])
                self.assertTrue(all(not r['jobs'] and r['wall_ns'] > 0 and r['cpu_ns'] >= 0
                                    for r in p['results']))
                self.assertEqual(len(p['meter']), 48)
                self.assertTrue(all(slot == [[100, 100]] * 4 for slot in p['meter']))

    def test_three_accountants_on_irregular_timing(self):
        rng = Random(437051)
        with experiment.worker('score') as score:
            for _ in range(24):
                stop = rng.randrange(600, 841)
                slots = [stop - 4, stop - 2, stop - 1, stop + 60, 958, 959]
                plan = dict(stop=stop, jobs=[dict(id=str(i), start=t, end=t+1)
                                             for i, t in enumerate(slots)])
                actual = {str(i): [rng.choice([0, 59, 60, 61, 181, 3600]), rng.randrange(601),
                                   rng.choice([0, 1, 1, 5]), rng.randrange(1, 9)] for i in range(6)}
                meter = [rng.randrange(1200) for _ in range(144)]
                metrics = witness.score(plan, actual, meter, 1000)
                expected = dict(metrics=metrics, net=witness.net(metrics, stop))
                self.assertEqual(experiment.account(plan, actual, meter, 1000), expected)
                self.assertEqual(score(dict(plans=[plan], actual=actual, meter=meter, cap=1000)), [expected])


class Qualification(TestCase):
    def test_exact_currency_all_prices_including_nonzero_decision_electricity(self):
        metrics = dict(accepted=4, clean=3, job_ws=3_600_001, peak=2751, base_peak=1500)
        ns = 1_234_567_891
        row = dict(metrics=metrics, stop=635, wall_ns=ns)
        for value, tariff, peak, move in product((25, 100, 300), (5, 15, 40), (0, 50, 200), (0, 5)):
            hours = Fraction(ns, 3_600_000_000_000)
            job_kwh = Fraction(metrics['job_ws'], 3_600_000)
            cents = (3 * value - 20 - move - tariff * (job_kwh + hours / 10)
                     - peak * Fraction(1251, 1000) - 100 * hours)
            units = experiment.price(row, value, tariff, peak, move)
            self.assertEqual(Fraction(units, experiment.CAD), cents / 100)

    def test_each_requirement_can_veto_an_economic_win(self):
        base = dict(after_compute=1, clean=4, excess_s=10, added_over_s=5, active_over_days=2, peak=3000)
        winner = dict(base, after_compute=2)
        signs = [1, 1, 1, 1, 1, 0]
        self.assertTrue(experiment.compare(winner, base, signs)['gate'])
        for k, v in dict(after_compute=1, clean=3, excess_s=11, added_over_s=6,
                         active_over_days=3, peak=3001).items():
            with self.subTest(metric=k):
                result = experiment.compare(winner | {k: v}, base, signs)
                self.assertFalse(result['gate'])
                self.assertEqual(list(result['checks'].values()).count(False), 1)
        for weeks in [[1, 1, 1, 1, 1, -1], [1, 1, 1, 1, 0, 0], [0] * 6]:
            self.assertFalse(experiment.compare(winner, base, weeks)['gate'])

    def test_best_competitor_can_change_when_prices_change(self):
        rows = []
        for day in range(42):
            for method in experiment.ALL:
                # Direct provides two completed jobs at 3 kWh, neighbor one at 0.1 kWh.
                clean, ws = {'direct': (2, 10_800_000), 'neighbor': (1, 360_000)}.get(method, (0, 0))
                m = dict(accepted=clean, clean=clean, job_ws=ws, peak=1000, active_peak=1000 if clean else 0,
                         base_peak=1000, excess_s=0, added_over_s=0)
                rows.append(dict(d=day, method=method, metrics=m, stop=720, offered=2, wall_ns=0, cpu_ns=0,
                                 net=witness.net(m, 720)))
        cohort = experiment.cohort(rows, 1500, [])
        self.assertEqual(cohort['best'], 'direct')
        self.assertFalse(cohort['gate'])
        self.assertEqual(len(cohort['prices']), 28)
        self.assertEqual({p['best'] for p in cohort['prices']}, {'direct', 'neighbor'})
        for p in cohort['prices']:
            self.assertEqual(p['delta'], -p['after_compute'][p['best']])

    def test_coverage_includes_equality_and_reports_miscalibration(self):
        metrics = experiment.metrics([(120, 100, 110), (110, 100, 110), (80, 90, 110)])
        self.assertEqual(metrics, dict(n=3, covered=2, absolute=40, pinball10=120, width=40))
        forecast = [100, 90, 750, 110, 120]
        packet = dict(jobs=[['a'] + [forecast] * 4, ['b'] + [forecast] * 4],
                      meter=[[[100, 120]] * 4] * 48)
        actual = {'a': [100, 100, 1, 1], 'b': [111, 121, 5, 1]}
        result = experiment.predictions([(packet, actual, [500] * 48 + [120] * 48 + [500] * 48)])
        for model in experiment.MODELS:
            self.assertEqual(result[model]['brier_millionths_sum'], 625_000)
            self.assertEqual(result[model]['runtime']['covered'], 1)
            self.assertEqual(result[model]['power']['covered'], 1)
            self.assertEqual(result[model]['demand']['covered'], 48)
