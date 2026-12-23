import unittest
from unittest.mock import patch
from fresh_h45_attestation import Controller,STEPS,fingerprint,binding


class Console(unittest.TestCase):
    def setUp(self):
        self.run='a'*64
        self.now=100
        self.calls=[]
        self.values=dict(zip(STEPS,['1'*64,'2'*64,'3'*64,'4'*64,'5'*64,
                                    '4'*64,'6'*64,'7'*64,'6'*64]))
        def read(kind,run,stop,challenge):
            self.calls.append(kind)
            return self.values[kind]
        plan=dict(run=self.run,approved_from=90,stop={'at':300},
                  owner_channel=binding(self.run,'b'*64,'c'*64,300))
        self.c=Controller(plan,'1.1.1.1','b'*64,'c'*64,1,lambda:self.now,
                          lambda raw,p:self.assertEqual(fingerprint(raw),p),read,read)
        with patch('fresh_h45_provider.inspect'):
            self.c.announce(self.run,'d'*64,'e'*64,300)

    def step(self,i):
        k=STEPS[i]
        if k.startswith('https') or i<2:
            return self.c.independent(k,self.run,300)
        r=self.c.observe(k,str(i)*64,300)
        self.assertEqual(r['decision'],'2'*64)
        return r['id']

    def test_order(self):
        for i,k in enumerate(STEPS):self.assertEqual(self.step(i),self.values[k])
        self.assertEqual(self.calls,list(STEPS))
        self.assertRaises(ValueError,self.step,0)

    def test_wrong_receipt(self):
        for i in range(8):self.step(i)
        self.values[STEPS[8]]='8'*64
        self.assertRaises(ValueError,self.step,8)
        self.assertRaises(ValueError,self.step,8)

    def test_deadline(self):
        self.now=300
        self.assertRaises(ValueError,self.step,0)
        self.assertEqual(self.calls,[])

    def test_order_violation(self):
        self.assertRaises(ValueError,self.step,1)
        self.assertRaises(ValueError,self.step,0)

    def test_repeated_challenge_stops_run(self):
        for i in range(5):self.step(i)
        self.assertRaises(ValueError,self.c.observe,'registration-verified','3'*64,300)
        self.assertRaises(ValueError,self.step,5)
