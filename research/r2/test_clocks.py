import unittest
from clocks import Opportunity, full_days_after


class Clock(unittest.TestCase):
    def start(self,**kw):
        return Opportunity.ruling(10,14,30,2,60,upheld=True,timely=True,**kw)

    def test_two_notices(self):
        self.assertEqual(full_days_after(0),15*86400)
        self.assertEqual(full_days_after(86399,86400),16*86400)

    def test_closing_height_included(self):
        for times in ([1,2,3,4,60],[100,101,102,103]):
            s=self.start()
            for h,t in enumerate(times,31):
                self.assertIn(s.status,('WAIT','OPEN'))
                s=s.observe(h,t,legal_expired=False)
            self.assertEqual(s.status,'LAST')
            self.assertEqual(s.observe(h+1,t,legal_expired=False).status,'EXPIRED')

    def test_hold_at_last_eligible_height(self):
        s=Opportunity.ruling(10,10,30,2,1,upheld=True,timely=True)
        self.assertEqual(s.minimum_height,32)

    def test_positive_floor_dominates(self):
        s=Opportunity.ruling(10,11,30,5,1,upheld=True,timely=True)
        self.assertEqual(s.minimum_height,35)

    def test_adverse_clocks(self):
        s=self.start().observe(31,30,legal_expired=False)
        for h,t,v in [(33,60,False),(32,None,False),(32,29,False),(32,60,None)]:
            held=s.observe(h,t,legal_expired=v)
            self.assertEqual(held.status,'HOLD')
            self.assertEqual(held.observe(33,80,legal_expired=False).status,'HOLD')
        x=s.observe(32,None,legal_expired=True)
        self.assertEqual(x.observe(33,90,legal_expired=False).status,'EXPIRED')

    def test_denied_and_late(self):
        for decision in (False,True):
            s=Opportunity.ruling(10,12,30,1,1,upheld=decision,timely=not decision)
            self.assertEqual(s.status,'NO_EXTENSION')

    def test_invalid(self):
        for n in [0,True,-1,1.1]:
            with self.assertRaises(ValueError):
                Opportunity.ruling(10,12,30,n,1,upheld=True,timely=True)
