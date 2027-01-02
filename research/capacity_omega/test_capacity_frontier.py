import unittest
from random import Random
from sovereign_capacity_policy import *
from capacity_frontier import SCHEMA, measured_frontier, select_policy, verify_maximum
from test_sovereign_capacity_policy import CapacityTests

class FrontierTests(unittest.TestCase):
    def example(self, mode=OSAKA, gas=EIP7825):
        p,e=CapacityTests().make(mode,gas=gas)
        record=dict(schema=SCHEMA,evidence=commitment(e),minimum_block_overhead=zeros(),joint_envelope_qualified=True)
        return p,e,record,commitment(record)
    def test_exact_maximum_and_arbitrary_underfill_refused(self):
        p,e,r,c=self.example()
        p=select_policy(p,e,r,c)
        self.assertEqual(p['tx']['gas'],EIP7825)
        self.assertEqual(verify_maximum(p,e,r,c),commitment(p))
        p2=dict(p,tx=dict(p['tx'],gas=2_000_000))
        with self.assertRaises(CapacityError): verify_maximum(p2,e,r,c)
        p2=dict(p,block=dict(p['block'],gas=p['block']['gas']-1))
        with self.assertRaises(CapacityError): verify_maximum(p2,e,r,c)
    def test_standard_only_where_applicable(self):
        p,e,r,c=self.example(OSAKA,gas=100_000_000)
        self.assertEqual(select_policy(p,e,r,c)['tx']['gas'],EIP7825)
        p,e,r,c=self.example(NATIVE,gas=100_000_000)
        self.assertEqual(select_policy(p,e,r,c)['tx']['gas'],100_000_000)
    def test_measured_overhead_subtracted(self):
        p,e,r,c=self.example(NATIVE,gas=100_000_000)
        r['minimum_block_overhead']['gas']=e['block_qualified']['gas']-70_000_000;c=commitment(r)
        self.assertEqual(select_policy(p,e,r,c)['tx']['gas'],70_000_000)
        with self.assertRaises(CapacityError): select_policy(p,e,r,'f'*64)
        r['minimum_block_overhead']['gas']=e['block_qualified']['gas']+1;c=commitment(r)
        with self.assertRaises(CapacityError): select_policy(p,e,r,c)
    def test_independent_axes_not_joint_proof(self):
        p,e,r,c=self.example();r['joint_envelope_qualified']=False;c=commitment(r)
        with self.assertRaises(CapacityError): select_policy(p,e,r,c)
    def test_1000_oracle_and_12000_overruns(self):
        rng=Random(888); fixture=CapacityTests()
        for n in range(1000):
            p,e=fixture.make(NATIVE,gas=rng.randint(1,100_000_000));p['rates']={k:rng.randrange(1,20) for k in DIMS};p['base_fee']=rng.randrange(1,1000);verify_policy(p,e)
            reserved={k:rng.randint(1,p['tx'][k]) for k in DIMS};actual={k:rng.randint(0,reserved[k]) for k in DIMS}
            result=settle(p,reservation=reserved,actual=actual,outcome='success',worker_gas_used=actual['gas'])
            self.assertEqual(result['charged_fee'],p['base_fee']+sum(p['rates'][k]*actual[k] for k in DIMS))
            self.assertEqual(result['reserved_fee'],p['base_fee']+sum(p['rates'][k]*reserved[k] for k in DIMS))
            self.assertEqual(result['reserved_fee'],result['charged_fee']+result['refund'])
            for k in DIMS:
                with self.assertRaises(CapacityError):settle(p,reservation=reserved,actual=dict(actual,**{k:reserved[k]+1}),outcome='success',worker_gas_used=actual['gas'])

if __name__=='__main__': unittest.main(verbosity=2)
