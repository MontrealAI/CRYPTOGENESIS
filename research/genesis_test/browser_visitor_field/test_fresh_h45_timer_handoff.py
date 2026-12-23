from unittest import TestCase
from unittest.mock import Mock
from copy import deepcopy
import test_fresh_h45_firewall as fixture
from fresh_h45_timer_handoff import Timers,digest


class Handoff(TestCase):
    def setUp(self):
        f=fixture.Rules()
        f.setUp()
        spec=f.spec
        spec.update(hosts=['i-'+format(i,'017x') for i in range(5)],group='trial',
                    role='arn:aws:iam::000000000001:role/test',stop=dict(name='stop',at=1000))
        for i,r in enumerate(spec['cleanup']):r.update(name='rule'+str(i),at=1060)
        c=self.c=Mock()
        c.s=dict(controls=spec,controls_pin=digest(spec),gateway=f.g,endpoint=f.e,
                 baseline=[],baseline_pin=digest([]),addresses=f.addresses)
        c.inspect.return_value=({},f.rows)
        s=self.s=Mock()
        s.meta.region_name='us-east-2'
        self.t=Timers(c,s,lambda:900)
        self.backup=[dict(deepcopy(self.t.jobs['rule0']),Name='backup')]
        self.jobs=deepcopy(self.t.jobs)
        self.jobs['backup']=deepcopy(self.backup[0])
        s.list_schedules.side_effect=lambda **kw:dict(Schedules=list(self.jobs.values()))
        s.get_schedule.side_effect=lambda Name,GroupName:dict(self.jobs[Name],
            Arn='arn:aws:scheduler:us-east-2:000000000001:schedule/trial/'+Name)
        s.delete_schedule.side_effect=lambda Name,GroupName:self.jobs.pop(Name)

    def test_armed_then_closed(self):
        self.assertTrue(self.t.handoff(self.backup,digest(self.backup))['stop']['armed'])
        self.assertEqual(len(self.jobs),5)
        self.t.stop_and_reconcile('run')
        self.assertFalse(self.jobs)
        self.assertEqual(self.s.delete_schedule.call_args.kwargs['Name'],'stop')

    def test_drift_leaves_backups(self):
        self.jobs['rule1']['Target']['Input']='{}'
        self.assertRaises(ValueError,self.t.handoff,self.backup,digest(self.backup))
        self.s.delete_schedule.assert_not_called()

    def test_closure_required(self):
        self.t.handoff(self.backup,digest(self.backup))
        self.c.ensure_closed.side_effect=ValueError
        self.assertRaises(ValueError,self.t.stop_and_reconcile,'run')
        self.assertEqual(len(self.jobs),5)
