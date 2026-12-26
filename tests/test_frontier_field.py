"""Regression coverage for the local single-day import and offline decisions."""

from bisect import bisect_left
from decimal import Decimal
from itertools import product
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical, loads
from qualification import productive_frontier
from qualification.frontier_resilience import audit, field, solver


def brute_example(request):
    """Independently parse public watts and evaluate all 64 ordered job subsets."""
    _, body = productive_frontier.raw_day('peak')
    samples = [int(Decimal(line.split(';')[-1]) * 1000) for line in body.decode('ascii').splitlines()[1:]]
    queue = request['queue']
    jobs = queue['jobs']
    possibilities = []
    for job, points in zip(jobs, request['points'], strict=True):
        size = job['duration']
        starts = [t for t in range(job['ready'], job['deadline'] - size + 1)
                  if max(samples[t:t + size]) + job['load_watts'] <= queue['import_limit_watts']]
        possibilities.append((size, points, starts))
    subsets = [[j for j, bit in zip(possibilities, bits, strict=True) if bit]
               for bits in product((False, True), repeat=len(jobs))]

    def best(start, end):
        top = 0
        for subset in subsets:
            free = score = 0
            for size, points, starts in subset:
                index = bisect_left(starts, free)
                if index < len(starts) and starts[index] < end and starts[index] + size > start:
                    index = bisect_left(starts, end)
                if index == len(starts):
                    break
                free = starts[index] + size
                score += points
            else:
                top = max(top, score)
        return top

    return best(0, 0), [best(t, t + 60) for t in range(510, 991)]


class FieldTests(TestCase):
    def test_public_day_against_all_job_subsets(self):
        raw, request = field.example()
        result = field.plan(raw, request)
        self.assertEqual(canonical(result) + b'\n', (audit.ROOT / 'field-example.json').read_bytes())
        base, curve = brute_example(request)
        self.assertEqual((base, result['without_maintenance']['score']), (82, 82))
        self.assertEqual(result['scores_by_start_from_ready'], curve)
        self.assertEqual((result['proposed']['score'], result['points_recovered']), (48, 34))
        self.assertEqual((result['recommended']['start'], result['recommended']['end']), (775, 835))
        self.assertEqual(result['recommended']['declined'], ['backup'])
        self.assertEqual(result['observed_minutes_over_limit'], 105)
        self.assertIn('12:55-13:55', field.report(result))
        self.assertTrue(all(j['min_margin_watts'] >= 0 for j in result['recommended']['jobs']))

    def test_templates_round_trip_through_local_cli(self):
        command = [sys.executable, '-B', '-m', 'qualification.frontier_resilience.field']
        with TemporaryDirectory() as temp:
            files = [Path(temp) / name for name in ('meter.csv', 'request.json')]
            for name, path in zip(('csv', 'request'), files, strict=True):
                path.write_bytes(run([*command, '--template', name], capture_output=True, check=True).stdout)
            supplied = run([*command, *files, '--json'], capture_output=True, check=True)
            self.assertEqual(loads(supplied.stdout), field.plan(*field.example()))
            self.assertEqual(set(Path(temp).iterdir()), set(files))

    def test_custom_cap_unknown_and_tie_breaks(self):
        raw = 'date,time,watts\r\n' + ''.join(
            f'2024-02-29,{field.clock(t)},{v}\r\n' for t, v in enumerate(['', 1377, 1376] + [1377] * 1437))
        raw = raw.encode('utf-8-sig')
        job = dict(id='batch', ready=0, deadline=4, duration=1, load_watts=476)
        request = dict(date='2024-02-29', minutes=1, proposed_start=2, window=dict(ready=1, deadline=4),
                       queue=dict(import_limit_watts=1852, jobs=[job]), points=[1])
        first = field.plan(raw, request, solve=lambda *args: solver.solve(*args))
        self.assertEqual(first['scores_by_start_from_ready'], [1, 0, 1])
        self.assertEqual(first['unknown_minutes'], 1)
        self.assertEqual(first['recommended']['start'], 1)
        self.assertEqual(first['recommended']['jobs'][0]['min_margin_watts'], 0)
        tied = field.plan(raw, request | {'proposed_start': 3})
        self.assertEqual(tied['recommended']['start'], 3)
        self.assertNotEqual(first['request_sha256'], tied['request_sha256'])
        self.assertEqual(first['index_sha256'], tied['index_sha256'])
        with self.assertRaisesRegex(ValueError, 'field solver'):
            field.plan(raw, request, solve=lambda *args: (True, ()))

    def test_reject_malformed_meter_days(self):
        raw, request = field.example()
        first = b'2010-10-02,00:00,316'
        for wrong in (b'2010-10-02,00:00,-1', b'2010-10-02,00:00,1.2', b'2010-10-02,00:00,1e2',
                      b'2010-10-02,00:01,316', b'2010-10-01,00:00,316', b'2010-10-02,00:00,316,extra'):
            with self.assertRaises(ValueError):
                field.plan(raw.replace(first, wrong), request)
        blank = b'\n'.join(row.rsplit(b',', 1)[0] + b',' for row in raw.splitlines()[1:])
        for invalid in (b'', b'x' * (field.CSV_LIMIT + 1), raw.replace(b'watts', b'kWh'), raw + first,
                        raw.replace(first + b'\n', b''), b'date,time,watts\n' + blank):
            with self.assertRaises(ValueError):
                field.plan(invalid, request)

    def test_invalid_proposals_and_corrupt_index(self):
        raw, request = field.example()
        for change in ({'minutes': True}, {'proposed_start': 1000}, {'minutes': 0}, {'date': '2010-02-30'},
                       {'window': {'ready': 0, 'deadline': 1441}}, {'points': [False] * 6}, {'extra': 0}):
            with self.assertRaises(ValueError):
                field.plan(raw, request | change)
        with patch.object(field.dispatch.parent, '_bitmap_profiles', return_value={}):
            with self.assertRaisesRegex(ValueError, 'headroom index'):
                field.plan(raw, loads(canonical(request)))
