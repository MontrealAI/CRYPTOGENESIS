"""The separate transfer screen cannot reverse the original study."""

from datetime import date, timedelta
from unittest import TestCase

from qualification.frontier_trace import release, summary, trial, week


class Transfer(TestCase):
    def test_new_week_stays_disjoint_and_future_inputs_stay_hidden(self):
        data = trial.read(week.FOLDER / 'input.json')
        seal = trial.read(week.FOLDER / 'seal.json')
        self.assertEqual(week.REGISTRATION, seal['registration'])
        self.assertEqual(seal['parent'], trial.pins())
        old = trial.inputs()
        warm = trial.request(old, 28)[2]['history']
        self.assertFalse(set(old[1]).intersection(data['actual']))
        seen = []
        for i, q in enumerate(week.requests(data)):
            d = date(2016, 7, 29) + timedelta(days=i)
            self.assertEqual(q['date'], d.isoformat())
            self.assertEqual(q['history'], warm)
            self.assertEqual(q['meter'].splitlines()[-1][:10], (d - timedelta(days=1)).isoformat())
            self.assertEqual(trial.digest(trial.encode(q)), seal['records'][i]['request_sha256'])
            masked = dict(offers=data['offers'], measured=data['measured'][:i*144] + ['unused']*((7-i)*144))
            self.assertEqual(list(week.requests(masked))[i], q)
            seen.extend(line.split(',')[0] for line in q['jobs'].splitlines()[1:])
        self.assertEqual(len(seen), 130)
        self.assertEqual(set(seen), set(data['actual']))

    def test_all_six_methods_priced_and_failed_result_preserved(self):
        result = trial.read(week.FOLDER / 'result.json')
        self.assertEqual((result['schedules'], result['appointments'], result['projections']), (42, 668, 588))
        rows = result['rows']
        for row in rows:
            summary._check(row)
        index = {(r['d'], r['method']): r for r in rows}
        self.assertEqual(len(index), 42)
        agg = summary._cohort(index, week.DAYS)
        self.assertEqual(agg['methods'], result['methods'])
        self.assertEqual(agg['price_grid'], result['price_grid'])
        self.assertEqual(len(agg['price_grid']), 27)
        a, b = (agg['methods'][m]['totals'] for m in ('locked', 'retained'))
        self.assertEqual((a['clean'], b['clean'], a['excess_s']-b['excess_s']), (50, 50, 6847))
        self.assertEqual(week.screen(agg['methods']), result['checks'])
        self.assertEqual([k for k, v in result['checks'].items() if v], ['no_fewer_clean'])
        self.assertIs(result['passed'], False)

    def test_archive_rejects_changed_negative_evidence(self):
        files = {release.OBS + name: (trial.ARCHIVE / name).read_bytes() for name in release.PINS}
        self.assertEqual({n: trial.digest(files[release.OBS + n]) for n in release.PINS}, release.PINS)
        files[release.OBS + 'transfer/result.json'] += b' '
        with self.assertRaises(ValueError):
            release.receipts(files)

    def test_duplicate_submission_rejected(self):
        data = trial.read(week.FOLDER / 'input.json')
        data['offers'][1][0] = data['offers'][0][0]
        with self.assertRaises(ValueError):
            list(week.requests(data))
