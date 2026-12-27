from unittest import TestCase
from unittest.mock import patch
import test_fresh_h45_timer_handoff as fixture
from fresh_h45_review import split_jobs,bound_controls,digest,Review
from test_fresh_h45_transport import fixture as transport
from fresh_h45_decisions import Decisions
from fresh_h45_link import fingerprint

class Controls(TestCase):
    def setUp(self):
        f=fixture.Handoff()
        f.setUp()
        self.spec=f.c.s['controls']
        self.spec['cleanup'].pop()
        f.jobs.pop('rule3')
        self.backup=f.backup
        self.rows=[f.s.get_schedule(Name=n,GroupName='trial') for n in f.jobs]

    def run_review(self,initial):
        rows=split_jobs(self.spec,self.backup,self.rows,initial)
        return bound_controls(rows,self.spec,digest(self.spec),900)

    def test_two_states(self):
        before=self.run_review(True)
        self.assertRaises(ValueError,self.run_review,False)
        self.rows.pop()
        self.assertEqual(before,self.run_review(False))
        self.assertRaises(ValueError,self.run_review,True)

    def test_extra_rule(self):
        self.rows.append(dict(self.rows[0],Name='extra'))
        self.assertRaises(ValueError,self.run_review,True)

    def test_changed_fallback(self):
        self.rows[-1]['Target']['Input']='{}'
        self.assertRaises(ValueError,self.run_review,True)

    def test_changed_stop(self):
        self.rows[0]['State']='DISABLED'
        self.assertRaises(ValueError,self.run_review,True)

    def test_expired(self):
        self.assertRaises(ValueError,bound_controls,self.rows[:-1],self.spec,digest(self.spec),1000)

class ReviewContract(TestCase):
    def setUp(self):
        f=self.f=transport()
        self.t=f['transport']
        self.pins=dict(scope=digest({}),backups=digest([]),transport=digest(self.t),
           client='1'*64,server='2'*64,known=fingerprint(f['known_hosts']))
    def reviewer(self):
        return Review(provider=None,scope={},transport=self.t,known=self.f['known_hosts'],
            clock=lambda:100,pins=self.pins,backups=[],client='1'*64,server='2'*64)

    def test_transport_changed(self):
        self.t['identity']='/tmp/replaced'
        self.assertRaises(ValueError,self.reviewer)

    def test_record_contract(self):
        review=self.reviewer()
        with patch('fresh_h45_review.live') as check:
            record=review._record(self.f['plan'],True)
            check.assert_called_once()
        gate=Decisions(self.t,self.f['known_hosts'],lambda *_:record,lambda:100)
        self.assertEqual(gate(self.f['plan']),(self.f['decision'],self.f['decision_sha']))

    def test_read_failure(self):
        with patch('fresh_h45_review.live',side_effect=TimeoutError):
            self.assertRaises(TimeoutError,self.reviewer()._record,self.f['plan'],True)
