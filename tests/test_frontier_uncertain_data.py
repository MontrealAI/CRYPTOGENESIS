"""Verify the date cut, eligibility, isolation and source pins without scoring."""

import csv
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from qualification.frontier_uncertain import data


def swf(i, day, *, cores=1, limit=180, wait=0, seconds=1, watts=300, status=1):
    fields = [i, day * 86400, wait, seconds, 4, -1, -1, cores, limit, -1,
              status, 2, 3, -1, -1, 4, -1, -1, watts]
    return ' '.join(map(str, fields)).encode('ascii')


class SamplingTests(TestCase):
    def test_training_cutoff_inclusive_gap_day_and_invalid_history(self):
        rows = [swf(1, 0), swf(2, 0, watts=0), swf(3, 1, watts=100001),
                swf(4, 5, seconds=0), swf(5, 68, wait=172799, status=5),
                swf(6, 68, wait=172800), swf(7, 69)]
        train, offers, counts = data._select(rows, {'j1'})
        self.assertEqual([row[0] for row in train], [5])
        self.assertEqual(offers, [])
        self.assertEqual(counts, dict(eligible=5, unfinished=1, usable=1, selected=1,
                                      nonpositive_seconds=1, nonpositive_watts=1, watts_above_100000=1))

    def test_offers_depend_only_on_order_requests_and_prior_exclusions(self):
        rows = [swf(1, 70), swf(2, 70, cores=65), swf(3, 70, limit=181),
                swf(4, 70, cores=0), swf(5, 70, limit=0),
                swf(6, 70, cores=64, limit=1, seconds=0, watts=0, status=5),
                swf(7, 70, watts=100001, status=0)]
        rows.extend(swf(i, 70) for i in range(8, 56))
        rows.extend([swf(56, 153), swf(57, 154)])
        _, offers, _ = data._select(rows, {'j1'})
        self.assertEqual([r[0] for r in offers], [*range(6, 54), 56])
        with self.assertRaises(ValueError):
            data._select([swf(1, 71), swf(2, 70)], set())

    def test_even_sampling_spans_the_full_history(self):
        self.assertEqual(data._spread([1, 2]), [1, 2])
        ranks = data._spread(range(22807))
        self.assertEqual((len(set(ranks)), ranks[0], ranks[-1]), (3600, 0, 22806))
        self.assertEqual({b - a for a, b in zip(ranks, ranks[1:])}, {6, 7})


class SourceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = data.load()

    def test_training_and_offers_are_disjoint_from_all_prior_ids(self):
        seen = data._excluded()
        self.assertEqual(len(seen), 3304)
        groups = {}
        for name in ('history.csv', 'offers.csv'):
            with (data.DATA / name).open(encoding='ascii', newline='') as stream:
                rows = csv.DictReader(stream)
                fields = ['id', 'submitted', 'cores', 'limit', 'tag']
                if name == 'history.csv':
                    fields += ['wait', 'seconds', 'watts', 'status', 'allocated']
                self.assertEqual(rows.fieldnames, fields)
                previous = -1
                for row in rows:
                    self.assertNotIn(row['id'], seen)
                    seen.add(row['id'])
                    self.assertEqual(row['tag'], groups.setdefault(row['tag'], f't{len(groups) + 1}'))
                    t = int(row['submitted'])
                    self.assertGreaterEqual(t, previous)
                    previous = t
                    self.assertTrue(1 <= int(row['cores']) <= 64 and 1 <= int(row['limit']) <= 180)
                    if name == 'history.csv':
                        self.assertLess(t, 69 * 86400)
                        self.assertLessEqual(t + int(row['wait']) + int(row['seconds']), 70 * 86400)
                        self.assertTrue(0 < int(row['watts']) <= 100000 and int(row['seconds']) > 0)
                    else:
                        self.assertIn(t // 86400, range(70, 154))
        self.assertEqual(len(seen), 3304 + 3600 + 2967)

    def test_complete_cohorts_frozen_history_and_only_current_tags(self):
        source = self.source
        ids = {row['id'] for row in csv.DictReader(source.history.splitlines())}
        self.assertEqual(len(ids), 3600)
        self.assertEqual(list(source.offers), list(range(70, 154)))
        self.assertEqual([d for d, batch in source.offers.items() if not batch], [88, 89, 90, 95, 96])
        keys = []
        for d in data.DAYS:
            q = data.request(source, d)
            self.assertEqual(q['history'], source.history)
            self.assertEqual(q['cap'], 2500 if d < 112 else 2200)
            self.assertEqual([q[k] for k in ('proposed', 'value', 'penalty', 'tariff', 'kW')], [720, 100, 20, 15, 50])
            jobs = list(csv.DictReader(q['jobs'].splitlines()))
            self.assertLessEqual(len(jobs), 48)
            self.assertTrue(all(set(r) == {'id', 'cores', 'limit'} for r in jobs))
            batch = [row['id'] for row in jobs]
            self.assertEqual(set(q['tags']), ids | set(batch))
            self.assertEqual([q['tags'][k] for k in batch], [r[3] for r in source.offers[d]])
            keys.extend(batch)
        self.assertEqual(keys, list(source.outcomes))
        for d in (69, 154, 70.0):
            with self.assertRaises(ValueError):
                data.request(source, d)

    def test_forward_measurements_and_outcomes_are_unavailable_to_planning(self):
        s = self.source
        self.assertEqual(len(s.meter), 91 * 144)
        for i, line in enumerate(s.meter):
            day = date(2016, 8, 5) + timedelta(days=i // 144)
            self.assertTrue(line.startswith(f'{day},{i // 6 % 24:02}:{i % 6}0,'))
        for d, expected in [(70, '2016-08-12'), (111, '2016-09-22'), (112, '2016-09-23'), (153, '2016-11-03')]:
            end = (d - 63) * 144
            blinded = s._replace(outcomes=None, meter=s.meter[:end])
            q = data.request(blinded, d)
            self.assertEqual(q, data.request(s, d))
            self.assertEqual(q['date'], expected)
            self.assertEqual(q['meter'].splitlines()[1:], s.meter[end - 1008:end])

    def test_score_join_on_synthetic_labels_and_readings(self):
        s = self.source
        actual = {r[0]: [i, 100 + i, 5, 8] for i, r in enumerate(s.offers[70])}
        mocked = s._replace(outcomes={k: ','.join(map(str, v)) for k, v in actual.items()},
                            meter=['unused'] * 1008 + [f'date,time,{i}' for i in range(144)])
        self.assertEqual(data.outcome(mocked, 70), (actual, list(range(144))))
        with self.assertRaises(ValueError):
            data.outcome(mocked._replace(meter=mocked.meter[:-1]), 70)

    def test_changed_bytes_do_not_pass_source_pin(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'provenance.json'
            raw = (data.DATA / path.name).read_bytes()
            path.write_bytes(raw + b' ')
            with self.assertRaises(ValueError):
                data._pinned(path, data.MANIFEST)
