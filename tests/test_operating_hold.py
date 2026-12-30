"""Small state tests only. They neither enroll authorities nor create certificates."""
from types import SimpleNamespace
import shutil
import unittest

from research.operational_sovereignty.engine import model as m


class ReviewEffects(unittest.TestCase):
    def setUp(self):
        self.case='a'*64
        self.ref='invoice:1'
        self.detail=dict(case=self.case,evidence='b'*64)
        self.state=dict(first=None,retired=25,clock=0,distributionCases={},
            seats={},revision=0,grants={'fixture':{}},claims={
            'invoice':dict(payer='treasury',order=dict(id='fixture',claim='invoice',recipient='provider'),
                reservation='c'*64,plan=[[100,9]],settled=[],status='due',principalDue=100,feeRoom=9)})
        self.record('casefile',claim='invoice',effect=self.ref,reservation='c'*64,received=0)

    def record(self,action,h=30,time=0,**kwargs):
        m.distribution_case(self.state,dict(utc=time,action=action,data={**self.detail,**kwargs}),h)

    def test_filing_is_not_authority_and_exhausted_plan_cannot_protect(self):
        self.assertFalse(m.effect_held(self.state,self.ref))
        with self.assertRaisesRegex(m.L.LedgerError,'COVERAGE_EXPIRED'):
            self.record('casehold',h=m.TERMS['continuityThrough']+1)
        self.assertFalse(m.effect_held(self.state,self.ref))

    def test_scope_and_unrelated_effect(self):
        self.record('casehold')
        self.assertTrue(m.effect_held(self.state,self.ref))
        self.assertFalse(m.effect_held(self.state,'other:1'))
        self.assertEqual(m.restrictions(self.state,'other:1'),[])
        alert,=m.distribution_alerts(self.state)
        self.assertTrue(alert['blocked'])
        self.assertEqual(alert['reasons'],['EFFECT_UNDER_REVIEW'])
        self.assertEqual(alert['reserved'],109)
        self.assertEqual(self.state['claims']['invoice']['settled'],[])

    @unittest.skipUnless(shutil.which('node'), 'cross-runtime check requires the Node.js rule engine')
    def test_payment_proposals_use_the_bound_rule_engine(self):
        self.record('casehold')
        view=SimpleNamespace(height=31,_state={'operating':self.state})
        order=dict(claim='invoice',effect=self.ref,recipient='provider',amount=100,fee=9)
        for action in ('settle','discharge'):
            with self.assertRaisesRegex(m.L.LedgerError,'EFFECT_UNDER_REVIEW'):
                m.OperatingLedger.proposal(view,action,order,0)

    def test_late_ruling_does_not_release(self):
        self.record('casehold')
        self.record('caseassign')
        now=31*86400
        m.check_case_clocks(self.state,now)
        with self.assertRaisesRegex(m.L.LedgerError,'REFER_TO_APPEAL'):
            self.record('casehearing',time=now,result='lift')
        self.assertTrue(m.effect_held(self.state,self.ref))
        self.record('caseappeal',time=now,result='lift')
        self.assertFalse(m.effect_held(self.state,self.ref))
        self.assertEqual(self.state['claims']['invoice']['settled'],[])
