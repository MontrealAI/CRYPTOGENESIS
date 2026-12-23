"""Boundary checks on the private attended window. No live actions."""
from unittest import TestCase
from unittest.mock import patch
import test_fresh_h45_live_plan as fixture
from fresh_h45_live_plan import compose, digest
from fresh_h45_schedule import request
from fresh_h45_attestation import descriptor, binding


class Hour(TestCase):
    def plan(self, duration):
        f = fixture.Plan()
        f.setUp()
        kw = f.kw
        stop = kw['approved_from'] + duration
        spec, cfg, snap = kw['spec'], kw['cfg'], kw['snapshot']
        jobs = [spec['stop'], *spec['cleanup']]
        for job in jobs:
            job['at'] = stop
        rows = [dict(request(spec, job), Arn=old['Arn'])
                for job, old in zip(jobs, snap['schedules'])]
        backup = dict(request(spec, jobs[1]), Name=kw['backups'][0]['Name'])
        snap.update(schedules=rows+[backup], free_until=stop+1000)
        cfg['expires'] = stop + 500
        snap['configuration'] = digest(dict(cfg, schedules=[x['Name'] for x in snap['schedules']]))
        kw.update(spec_pin=digest(spec), cfg_pin=digest(cfg), backups=[backup],
                  backup_pin=digest([backup]))
        with patch('fresh_h45_live_plan.sponsor', return_value={}):
            return compose(**kw)[0]

    def test_one_hour(self):
        plan = self.plan(3600)
        self.assertEqual(plan['stop']['at'], plan['approved_from'] + 3600)
        self.assertFalse(plan['action']['public_opening'])
        self.assertRaises(ValueError, self.plan, 3601)

    def test_owner_descriptor(self):
        plan = self.plan(3600)
        start = plan['approved_from']
        self.assertEqual(plan['owner_channel'], binding(plan['run'], 'a'*64, 'b'*64, start+3600))
        args = plan, '1'*64, '2'*64, '1.1.1.1', 'a'*64, 'b'*64, 1
        self.assertTrue(descriptor(*args, start))
        self.assertRaises(ValueError, descriptor, *args, start+3600)
