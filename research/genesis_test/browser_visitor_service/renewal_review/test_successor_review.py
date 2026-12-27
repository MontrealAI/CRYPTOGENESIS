import unittest
from unittest.mock import patch
import successor_review as v


class Watch:
    def __init__(self):
        self.keys = {"ml-dsa-65":"a", "slh-dsa-sha2-128f":"b"}
        self.bound = dict(plan="plan",run="run",stop=v.STOP)
        self.updates = 0

    def update(self):
        self.updates += 1

    def __call__(self, run, stop):
        return self.updates == 1 and run == "run" and stop == v.STOP


class Transition(unittest.TestCase):
    def setUp(self):
        self.w = Watch()
        root = v.pin(dict(bound=self.w.bound, keys=self.w.keys))
        self.old = dict(plan="plan", run="run", stop=v.STOP, protection_pin="old",
                        identities=["A","B","C","D"], endpoint="original")
        self.scope = {"test":True}
        self.period = dict(index=8,signing=False)
        approval = v.pin(dict(plans=v.remaining(root,8),scope=self.scope))
        self.new = dict(previous=v.pin(self.old),retained=v.LAST,first_index=8,
                        deployment=dict(self.old,protection_pin=root,approval=approval))
        self.now = v.START + 8*3200 + 300

    def verify(self):
        with patch.object(v,"DEPLOYMENT",v.pin(self.old)), patch.object(v,"SCOPE",v.pin(self.scope)):
            return v.verify_transition(self.old,self.new,v.pin(self.new),self.scope,
                                       self.period,self.w,lambda:self.now)

    def test_valid_stays_locked(self):
        self.assertEqual(self.verify(),dict(first_index=8,remaining=100,stop=v.STOP,signing=False))

    def test_unchanged_parameters(self):
        for key in ("identities","stop","endpoint","approval","plan","run"):
            with self.subTest(key=key),patch.dict(self.new["deployment"],{key:"changed"}):
                self.assertRaises(ValueError,self.verify)

    def test_missed_period(self):
        self.new["first_index"]=6
        self.assertRaises(ValueError,self.verify)

    def test_changed_watch(self):
        self.w.keys["ml-dsa-65"]="different"
        self.assertRaises(ValueError,self.verify)

    def test_rollover_during_refresh(self):
        self.w.update=lambda:setattr(self,"now",v.START+9*3200)
        self.w.updates=1
        self.assertRaises(ValueError,self.verify)

    def test_overlap(self):
        self.now=v.START+8*3200+1
        self.assertRaises(ValueError,self.verify)
