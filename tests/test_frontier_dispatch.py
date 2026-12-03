"""Verify downstream scheduling independently of the retained accelerator."""

from copy import deepcopy
from itertools import product
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import loads
from qualification import frontier_capture_productive as parent, frontier_dispatch as dispatch


class FrontierDispatchTests(TestCase):
    def setUp(self):
        self.policy = loads(parent._read_pin(parent.INPUT / 'dispatch-policy.json', dispatch.POLICY_SHA256))
        self.queue = {key: self.policy[key] for key in ('import_limit_watts', 'jobs')}

    def test_both_optimizers_match_brute_force_with_missing_minutes(self):
        queue = {'import_limit_watts': 2, 'jobs': [
            {'id': 'long', 'ready': 0, 'deadline': 5, 'duration': 3, 'load_watts': 2},
            {'id': 'early', 'ready': 0, 'deadline': 3, 'duration': 1, 'load_watts': 1},
            {'id': 'late', 'ready': 2, 'deadline': 5, 'duration': 2, 'load_watts': 1}]}
        for five in product((None, 0, 1), repeat=5):
            samples = (*five, None)
            candidates = [(0, 0)]
            for job in queue['jobs']:
                candidates += [(count + 1, start + job['duration']) for count, end in candidates
                               for start in range(max(end, job['ready']), job['deadline'] - job['duration'] + 1)
                               if all(w is not None and w + job['load_watts'] <= 2
                                      for w in samples[start:start + job['duration']])]
            expected = min(candidates, key=lambda pair: (-pair[0], pair[1]))
            self.assertEqual(dispatch.raw_optimum(samples, queue), expected)
            masks = parent._bitmap_profiles(samples, (0, 1))
            schedule = dispatch.plan(queue, dispatch.bitmap_route(masks, queue))
            self.assertEqual(schedule, dispatch.plan(queue, dispatch.conventional_route(samples, queue)))
            dispatch.verify_schedule(samples, queue, schedule)

    def test_queue_shape_and_assignment_refusals(self):
        for field, value in [('ready', True), ('deadline', 1441), ('duration', 0), ('load_watts', 0), ('id', 'a/b')]:
            queue = deepcopy(self.queue)
            queue['jobs'][0][field] = value
            with self.assertRaises(ValueError):
                dispatch.validate_queue(queue)
        for jobs in ([], self.queue['jobs'] * 8, self.queue['jobs'][:1] * 2):
            with self.assertRaises(ValueError):
                dispatch.validate_queue(self.queue | {'jobs': jobs})
        with self.assertRaisesRegex(ValueError, 'outside the authenticated index'):
            dispatch.bitmap_route({}, self.queue)
        job = {'id': 'first', 'ready': 1, 'deadline': 4, 'duration': 2, 'load_watts': 1}
        queue = {'import_limit_watts': 5, 'jobs': [job]}
        for schedule in [(('first', 0, 2),), (('other', 2, 4),), (('first', 1, 3),), (), (('first', 2, 4),) * 2]:
            with self.assertRaises(ValueError):
                dispatch.verify_schedule([0, None, 4, 4], queue, schedule)

    def test_reconstruct_and_consume_published_index_from_cli(self):
        dates = parent._policy()['transfer_dates']
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'transfer-index.json'
            cli = [sys.executable, '-m', 'qualification.frontier_dispatch', str(path)]
            first = loads(run([*cli, '--rebuild-index'], capture_output=True, check=True, timeout=60).stdout)
            again = loads(run(cli, capture_output=True, check=True, timeout=60).stdout)
            self.assertEqual(first['decision_sha256'], again['decision_sha256'])
            self.assertEqual(first['index_sha256'], dispatch.INDEX_SHA256)
            self.assertEqual([len(first['days'][d]['schedule']) for d in dates], [4, 5, 3])
            self.assertEqual([first['days'][d]['modeled_workload_minutes'] for d in dates], [207, 338, 132])
            self.assertEqual([first['days'][d]['schedule'][-1]['end'] for d in dates], [1010, 1200, 1010])
            _, pins = dispatch.sources()
            samples = parent.readings(parent._raw_date(dates[0], pins)[0], dates[0])
            alternate = (('morning-batch', 330, 382), ('daytime-batch', 483, 613),
                         ('afternoon-check', 742, 817), ('evening-check', 975, 1010))
            dispatch.verify_schedule(samples, self.queue, alternate)
            self.assertEqual(sum(end - start for _, start, end in alternate), 292)
            with self.assertRaisesRegex(ValueError, 'distinct transfer dates'):
                dispatch.dispatch(path, self.queue, dates[:1] * 2)
            path.write_bytes(path.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'pinned input differs'):
                dispatch.dispatch(path, self.queue, dates)
