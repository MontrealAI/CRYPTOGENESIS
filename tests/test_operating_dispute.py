"""State projections only. No credentials, actual notice, rights or network."""
import unittest
from research.operational_sovereignty.engine import model as m


class DisputeStates(unittest.TestCase):
    def setUp(self):
        self.origin='fixture'
        self.reservation='c'*64
        self.claim=dict(payer='treasury',order=dict(claim='invoice',recipient='provider'),
                        reservation=self.reservation,plan=[[40,4],[60,5]],settled=[],status='due',
                        principalDue=100,feeRoom=9)
        self.pd=dict(first=None,retired=None,distributionCases={},claims={'invoice':self.claim},
                     effects={},effectReceipts={})

    def step(self,action,key='a',height=2,now=0,**extra):
        data=dict(case=key*64,evidence='d'*64)
        data.update(extra)
        m.distribution_case(self.pd,dict(origin=self.origin,utc=now,action=action,data=data,
                                        parent='parent'),height)

    def file(self,key='a',effect='invoice:2',**options):
        self.step('casecontest' if options else 'casefile',key=key,claim='invoice',effect=effect,
                  reservation=self.reservation,received=0,**options)

    def test_only_scheduled_unpaid_parts_are_eligible(self):
        self.file(material=['priority'],prior=None)
        self.assertFalse(m.effect_held(self.pd,'invoice:2'))
        self.assertEqual(m.restrictions(self.pd,'invoice:1'),[])
        self.assertEqual(m.distribution_alerts(self.pd)[0]['reasons'],['MATERIAL_DISPUTE'])
        with self.assertRaisesRegex(m.L.LedgerError,'NO_OPEN_EFFECT'):
            self.file('b','invoice:3')
        self.claim['settled'].append('invoice:1')
        with self.assertRaisesRegex(m.L.LedgerError,'NO_OPEN_EFFECT'):
            self.file('b','invoice:1')

    def test_multiple_grounds_are_not_multiple_debts(self):
        self.file(material=['amount','priority'],prior=None)
        self.file('b')
        self.step('casehold','b')
        self.step('casewithhold')
        self.step('caseassign','b')
        self.step('casehearing','b',result='lift')
        self.assertTrue(all(x['blocked'] and not x['held'] for x in m.distribution_alerts(self.pd)))
        self.step('caseassign')
        with self.assertRaisesRegex(m.L.LedgerError,'NOTICE_REQUIRED'):
            self.step('casehearing',result='dismiss')
        self.step('casenotice',evidence=m.notice_id(m.notice_for(self.origin,self.pd,'a'*64)))
        self.step('casehearing',result='dismiss')
        self.assertEqual(m.distribution_alerts(self.pd)[0]['reasons'],['CUSTODY_CONSENT_WITHHELD'])
        self.step('caseconsent')
        self.assertFalse(any(x['blocked'] or x['permission'] for x in m.distribution_alerts(self.pd)))
        self.assertEqual(len(self.pd['claims']),1)
        self.assertEqual(self.claim['principalDue']+self.claim['feeRoom'],109)

    def test_earlier_result_and_review_window_are_separate(self):
        self.file('a','invoice:1',material=[],prior='invoice:1')
        self.step('caseassign',now=2*86400)
        self.assertEqual(self.pd['distributionCases']['a'*64]['reasonsDue'],30)
        m.check_case_clocks(self.pd,31*86400)
        self.assertTrue(m.distribution_alerts(self.pd)[0]['blocked'])
        with self.assertRaisesRegex(m.L.LedgerError,'ORIGINAL_RESULT_UNPROVEN'):
            self.step('casereconcile',height=9,original='invoice:1',outcomeHeight=7,outcomeHash='parent')
        self.step('casereconcile',height=9,original='invoice:1',outcomeHeight=8,outcomeHash='parent')
        position=m.distribution_alerts(self.pd)[0]
        self.assertEqual(position['escalated'],['reasons','status'])
        self.assertEqual(position['reserved'],109)
        self.assertFalse(position['permission'])
