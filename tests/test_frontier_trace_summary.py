"""Synthetic shifts only. No qualifying data enters these checks."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import sha256
from qualification.frontier_trace import audit, summary


def sample_rows():
    rows = []
    actual = {'a': [3600, 1000, 1, 2], 'b': [3600, 1000, 1, 4]}
    jobs = [dict(id='a', start=480, end=540), dict(id='b', start=540, end=600)]
    for d in range(28, 154):
        for method in summary.METHODS:
            candidate = method == 'frontier'
            stop = 600 if candidate else 720
            plan = dict(stop=stop, jobs=jobs if candidate else jobs[:1])
            m = audit.score(plan, actual, [100] * 144, 2500)
            rows.append(dict(d=d, site='belgium' if d < 112 else 'homeh',
                             method=method, offered=2, stop=stop, metrics=m,
                             wall_ns=100 + d, cpu_ns=75, net=audit.money(m, 15, 50, 100, 20)))
    return rows


class TraceSummaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = sample_rows()

    def test_exact_effect_prices_energy_timings_and_units(self):
        result = summary.summarize(self.rows[::-1])
        self.assertEqual(loads(canonical(result)), result)
        self.assertTrue(result['gate'])
        for site, days in [('belgium', 84), ('homeh', 42)]:
            c = result['cohorts'][site]
            self.assertEqual(c['days'], days)
            m = c['methods']['frontier']
            self.assertEqual(m['offered'], 2 * days)
            self.assertEqual(m['clean_ppm'], 1_000_000)
            self.assertEqual(m['active_margin_w'], 1400)
            self.assertEqual(m['core_hours_milli'], 6000 * days)
            self.assertEqual(m['job_kwh_milli'], 2000 * days)
            self.assertEqual(m['core_hours_per_job_kwh_milli'], 3000)
            self.assertEqual(m['core_hours_per_capacity_kwh_milli'], 300)
            self.assertEqual(m['net'], 120 * days * 3_600_000)
            self.assertEqual(m['after_compute'], 120 * days * 36_000_000_000 - m['wall_ns']['total'])
            w = c['comparisons']['locked']['weeks']
            self.assertEqual(w['deltas'], [7 * 85 * 3_600_000] * (days // 7))
            self.assertEqual((w['tail_numerator'], w['tail_denominator']), (1, 2 ** (days // 7)))
            grid = c['price_grid']
            self.assertEqual(len({(r['value'], r['tariff'], r['kw']) for r in grid}), 27)
            self.assertEqual(grid[13]['after_compute']['frontier'], m['after_compute'])
            self.assertEqual(grid[0]['after_compute']['frontier'],
                             days * 40 * 36_000_000_000 - m['wall_ns']['total'])
        wall = result['cohorts']['belgium']['methods']['frontier']['wall_ns']
        self.assertEqual(wall, dict(median=170, max=211, total=sum(range(128, 212))))

    def test_zero_weeks_and_timing_noise(self):
        for row in self.rows:
            row.update(offered=0, metrics=audit.score(dict(stop=720, jobs=[]), {}, [0] * 144, 2500),
                       net=0, wall_ns=1 if row['method'] == 'frontier' else 2)
        result = summary.summarize(self.rows)
        self.assertFalse(result['gate'])
        c = result['cohorts']['homeh']
        m = c['methods']['frontier']
        self.assertIsNone(m['core_hours_per_job_kwh_milli'])
        self.assertIsNone(m['clean_ppm'])
        self.assertIsNone(m['active_margin_w'])
        self.assertTrue(c['checks']['positive_net'])
        w = c['comparisons']['locked']['weeks']
        self.assertEqual((w['wins'], w['ties'], w['losses']), (0, 6, 0))
        self.assertEqual((w['tail_numerator'], w['tail_denominator']), (1, 1))

    def test_drop_ties_and_reject_one_bad_week(self):
        by_key = {(r['d'], r['method']): r for r in self.rows}
        for d in range(112, 119):
            a, b = by_key[d, 'locked'], by_key[d, 'frontier']
            b.update(metrics=a['metrics'], net=a['net'])
        result = summary.summarize(self.rows)
        self.assertTrue(result['gate'])  # Five wins, one tie. Tail 1/32.
        for d in range(112, 119):
            source = by_key[119, 'frontier']
            by_key[d, 'locked'].update(metrics=source['metrics'], net=source['net'])
        result = summary.summarize(self.rows)
        self.assertFalse(result['gate'])
        w = result['cohorts']['homeh']['comparisons']['locked']['weeks']
        self.assertEqual((w['tail_numerator'], w['tail_denominator']), (7, 64))

    def test_locked_overload_gate(self):
        row = self.rows[-1]
        row['metrics'].update(excess_s=1, added_over_s=1, active_peak=2501, peak=2501, clean=1)
        row['net'] = audit.money(row['metrics'], 15, 50, 100, 20)
        c = summary.summarize(self.rows)['cohorts']['homeh']
        self.assertTrue(c['checks']['positive_net'])
        self.assertTrue(c['checks']['weekly_sign_tail'])
        self.assertFalse(c['gate'])

    def test_reject_unmatched_or_incomplete_rows(self):
        for rows in (self.rows[:-1], self.rows[1:] + self.rows[-1:]):
            with self.assertRaises(ValueError):
                summary.summarize(rows)
        for change in (dict(net=0), dict(site='homeh'), dict(offered=5),
                       dict(wall_ns=True), dict(method='other')):
            with self.assertRaises(ValueError):
                summary.summarize([dict(self.rows[0], **change), *self.rows[1:]])

    def test_cli_checks_digest_and_summary(self):
        raw = json.dumps(self.rows).encode('ascii')
        result = summary.summarize(self.rows)
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            rows = Path(folder) / 'rows.json'
            published = Path(folder) / 'summary.json'
            rows.write_bytes(raw)
            published.write_bytes(canonical(result))
            args = ['summary', str(rows), '--verify', str(published), '--sha256', sha256(raw)]
            with patch('sys.argv', args):
                summary.main()
                self.assertEqual(loads(out.getvalue()), result)
                published.write_bytes(b'{}')
                with self.assertRaises(SystemExit):
                    summary.main()
                args[-1] = '0' * 64
                published.write_bytes(canonical(result))
                with self.assertRaises(SystemExit):
                    summary.main()
