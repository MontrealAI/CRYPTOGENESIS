import unittest
from test_fresh_h45_transport import fixture
from fresh_h45_decisions import Decisions,digest
from cryptogenesis.codec import canonical
from fresh_h45_relay import parse
from fresh_h45_link import fingerprint

class Decision(unittest.TestCase):
    def setUp(self):
        f=fixture()
        self.plan=f['plan']
        self.new=dict(self.plan,gateway_build='e'*64)
        self.orig=f['decision']
        self.nxt=canonical(dict(parse(self.orig),plan=digest(self.new)))
        self.time=100
        def read(phase,run,end):
            b=self.orig if phase=='initial' else self.nxt
            return b,fingerprint(b)
        self.gate=Decisions(f['transport'],f['known_hosts'],read,lambda:self.time)

    def test_only_one_rebuild(self):
        self.gate(self.plan)
        self.gate(self.new)
        self.assertRaises(ValueError,self.gate,self.new)

    def test_no_replay(self):
        self.gate(self.plan)
        self.nxt=self.orig
        self.assertRaises(ValueError,self.gate,self.new)

    def test_no_target_change(self):
        self.gate(self.plan)
        self.new['owner_channel']='7'*64
        self.assertRaises(ValueError,self.gate,self.new)

    def test_expiry(self):
        self.time=self.plan['stop']['at']
        self.assertRaises(ValueError,self.gate,self.plan)
        self.assertFalse(self.gate.receipts)
