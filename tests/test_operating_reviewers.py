"""Pure reviewer rule checks. No signed evidence or real credentials."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from research.operational_sovereignty.engine import reviewers as rr
from research.operational_sovereignty.engine.reviewer_trial import proposal


class ReviewerRules(unittest.TestCase):
    def setUp(self):
        self.x=dict(edition='fixture',genesis={},roles={},terms={},build={},profile='valueless')
        self.x['reviewPlan']=rr.plan(self.x,{n:{} for n in rr.SPECIAL})
        self.pd=dict(roles={'founder':{'version':1}},first=None,retired=None,frozen=[],epoch=0,
                     grants={'sample':dict(active=True)},claims={'earned':65})
        rr.install(self.x,self.pd)
        self.r=self.pd['reviewRepair']
        self.queue,self.d=proposal(SimpleNamespace(pd=self.pd))
        self.prior=proposal(SimpleNamespace(pd=self.pd),True)[1]
        self.plan=dict(plan=self.r['plan'])

    def call(self,a,d,h=2,now=0,apply=False):
        facts={}
        rr.admission(self.pd,a,d,h,now,facts)
        if apply:
            rr.apply(self.pd,dict(action=a,data=d,utc=now),h)
        return facts

    def admit(self):
        self.call('reviewplan',self.plan,1,apply=True)

    def refuse(self,message,*args,**kwargs):
        original=deepcopy(self.pd)
        with self.assertRaisesRegex(rr.L.LedgerError,message):
            self.call(*args,**kwargs)
        self.assertEqual(original,self.pd)

    def test_no_plan_or_body(self):
        self.refuse('PLAN_NOT_ENROLLED','reviewnotice',self.d)
        self.pd.pop('reviewRepair')
        self.refuse('NO_REVIEWER_PLAN','reviewnotice',self.d)
        self.x['reviewPlan']['constituted']=False
        with self.assertRaisesRegex(rr.L.LedgerError,'REVIEWERS_NOT_CONSTITUTED'):
            rr.install(self.x,self.pd)

    def test_distinct_controllers_and_panels(self):
        source=self.x['reviewPlan']
        values=deepcopy(source)
        values['dependencies']['restorecert2']=values['dependencies']['restoreconfirm1']
        with self.assertRaisesRegex(rr.L.LedgerError,'SHARED_DEPENDENCY'):
            rr.install(dict(self.x,reviewPlan=values),{})
        with self.assertRaisesRegex(rr.L.LedgerError,'WRONG_RESTORATION_PANELS'):
            rr.install(dict(self.x,reviewPlan=dict(source,panels={'cert':['cert1']})),{})

    def test_no_new_body_or_vacancy_by_disagreement(self):
        self.admit()
        for condition in ('recusal','refusal','expired','silence','disagreement','temporary','suspended'):
            d=dict(self.d,losses=dict(self.d['losses'],review3=condition))
            self.refuse('NOT_PERMANENT','reviewnotice',d)
        self.refuse('NO_MINIMUM_REPAIR','reviewnotice',dict(self.d,losses={'review3':'death'}))
        self.refuse('ALTERNATES_REMAIN','reviewnotice',dict(self.d,exhausted=False))
        self.refuse('WRONG_RESTORATION_ORDER','reviewnotice',dict(self.d,candidate=rr.RESERVES[1]))

    def test_prior_assent_is_conditional(self):
        self.admit()
        self.refuse('UNQUALIFIED_FOUNDER_EVENT','reviewnotice',dict(self.prior,event='refusal'))
        self.refuse('CONFLICTING_CONSENT','reviewnotice',dict(self.prior,conflict=True))
        self.refuse('REVIEWER_PLAN_EXPIRED','reviewnotice',self.prior,h=91)
        self.call('reviewrevoke',self.plan,apply=True)
        self.refuse('PRIOR_ASSENT_UNAVAILABLE','reviewnotice',self.prior)
        self.assertEqual(self.call('reviewnotice',self.d)['thresholds'],dict(restorecert=3))

    def test_repair_crosses_termination_without_pending_business(self):
        self.admit()
        self.call('reviewnotice',self.d,now=42,apply=True)
        self.assertFalse(self.pd['grants']['sample']['active'])
        self.assertEqual(self.pd['claims'],{'earned':65})
        self.pd.update(retired=3,epoch=1)
        c=self.r['case']
        args={k:c[k] for k in ('id','notice','basis','candidate','outgoing')}
        for key in ('rights','custody'):
            args[key]=rr.receipt(key,c['notice'])
        self.refuse('FULL_REVIEW_NOTICE','reviewinstall',args,4,15*rr.DAY-1)
        vote=self.call('reviewinstall',args,4,15*rr.DAY,True)
        self.assertEqual(vote['thresholds'],{'restorecert':3,'restoreconfirm':3})
        self.assertIn('founder',vote['roles'])
        self.assertFalse(set(vote['roles']) & set(rr.ROSTER))
        self.assertEqual(self.pd['retired'],3)
        self.assertIsNone(self.r['pending'])
        self.assertEqual(self.r['reports'],{})
        self.assertEqual(len(self.r['vacant']),1)
        self.assertEqual(len(self.r['roster']),4)
        self.assertEqual(self.r['retired'],['review3'])
        self.refuse('NO_MATCHING_REVIEW','reviewinstall',args,5,15*rr.DAY)

    def test_disabled_holder_and_changed_authority(self):
        self.admit()
        self.call('reviewnotice',self.prior,apply=True)
        self.assertIn('founder',rr.unavailable(self.pd))
        self.pd['first']=3
        self.refuse('FIRST_QUORUM_REASSESS','reviewchallenge',{'id':self.prior['id']})

    def test_changed_disposition_cannot_transfer_authority(self):
        self.admit()
        self.call('reviewnotice',self.d,apply=True)
        c=self.r['case']
        self.call('reviewchallenge',dict(id=c['id'],grounds=rr.receipt('challenge',c['notice'])),3,2,True)
        self.refuse('WRONG_REVIEW_STAGE','reviewjudgment',dict(id=c['id'],stage='ruling'))
        args=dict(id=c['id'],stage='assign',evidence=rr.receipt('assign',c['notice']))
        self.refuse('ESCALATE_REVIEW','reviewjudgment',args,4,8*rr.DAY)
        args={k:c[k] for k in ('id','notice','basis','candidate','outgoing')}
        self.refuse('UNRESOLVED_CHALLENGE','reviewinstall',args,4,15*rr.DAY)

    def test_utc_zero_is_a_real_assignment(self):
        self.admit()
        self.call('reviewnotice',self.d,apply=True)
        c=self.r['case']
        self.call('reviewchallenge',dict(id=c['id'],grounds=rr.receipt('challenge',c['notice'])),3,0,True)
        def terms(stage):
            return dict(id=c['id'],stage=stage,evidence=rr.receipt(stage,c['notice']))
        self.call('reviewjudgment',terms('assign'),4,0,True)
        self.assertEqual(c['assignment'],0)
        self.refuse('WRONG_REVIEW_STAGE','reviewjudgment',terms('assign'),5,0)
        self.refuse('ESCALATE_REVIEW','reviewjudgment',terms('ruling'),5,7*rr.DAY+1)
        self.call('reviewjudgment',terms('ruling'),5,7*rr.DAY,True)
        self.assertIsNotNone(c['judgment'])

    def open_challenge(self):
        self.admit()
        self.call('reviewnotice',self.d,apply=True)
        c=self.r['case']
        self.call('reviewchallenge',dict(id=c['id'],grounds=rr.receipt('challenge',c['notice'])),3,0,True)
        return c

    def stage(self,c,stage):
        return dict(id=c['id'],stage=stage,evidence=rr.receipt(stage,c['notice']))

    def test_weekly_updates_do_not_restart_thirty_days(self):
        c=self.open_challenge()
        self.call('reviewjudgment',self.stage(c,'assign'),4,0,True)
        for i,day in enumerate((7,14,21,28),5):
            self.call('reviewjudgment',self.stage(c,'status'),i,day*rr.DAY,True)
        self.assertEqual(len(c['updates']),4)
        self.assertIsNone(rr.referral(c,30*rr.DAY))
        after=30*rr.DAY+1
        self.refuse('ESCALATE_REVIEW','reviewjudgment',self.stage(c,'ruling'),9,after)
        self.refuse('ESCALATE_REVIEW','reviewjudgment',self.stage(c,'status'),9,after)
        rr.advance_clock(self.pd,after)
        self.assertEqual(c['referredAt'],after)
        self.assertIsNotNone(c['referral'])
        self.assertIsNone(c['final'])
        self.assertEqual(c['received'],0)
        self.assertEqual(self.r['generation'],0)
        self.assertFalse(self.r['reports'])

    def test_missed_assignment_refers_directly_and_never_approves(self):
        c=self.open_challenge()
        self.assertIsNone(rr.referral(c,7*rr.DAY))
        now=8*rr.DAY
        ref=rr.referral(c,now)
        appeal=dict(id=c['id'],ruling='deny',evidence=rr.receipt('deny',ref))
        self.refuse('NO_REVIEW_DISPOSITION','reviewappeal',appeal,4,7*rr.DAY)
        self.assertEqual(self.call('reviewappeal',appeal,4,now)['roles'],['appeal'])
        rr.advance_clock(self.pd,now)
        rr.advance_clock(self.pd,38*rr.DAY)
        self.assertEqual(c['referredAt'],now)
        self.assertIsNone(c['final'])
        self.call('reviewappeal',appeal,5,38*rr.DAY,True)
        self.assertEqual(c['final'],'deny')
        self.assertEqual(self.r['generation'],0)
        self.assertIsNone(c['judgment'])

    def test_voluntary_referral_is_separate_from_appeal(self):
        c=self.open_challenge()
        self.call('reviewjudgment',self.stage(c,'assign'),4,0,True)
        result=self.call('reviewjudgment',self.stage(c,'escalate'),5,1,True)
        self.assertEqual(result['roles'],['hearing'])
        self.assertIsNone(c['final'])
        self.refuse('ESCALATE_REVIEW','reviewjudgment',self.stage(c,'ruling'),6,2)
        evidence=rr.receipt('uphold',c['referral'])
        result=self.call('reviewappeal',dict(id=c['id'],ruling='uphold',evidence=evidence),6,2,True)
        self.assertEqual(result['roles'],['appeal'])
        self.assertEqual(self.r['generation'],0)
        self.assertEqual(self.r['roster'],rr.ROSTER)
