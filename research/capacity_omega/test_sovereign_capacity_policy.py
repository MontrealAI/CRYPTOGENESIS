from sovereign_capacity_policy import *
import unittest

class CapacityTests(unittest.TestCase):
    def make(self, mode=OSAKA, gas=EIP7825, *, height=10):
        # AUTHORED TEST FIXTURE, never field evidence. Stated dimensions
        # exercise policy only; no actual worker benchmark is inferred.
        t = dict.fromkeys(DIMS, 1000)
        t.update(gas=gas,wire_bytes=300000,calldata_bytes=100000,
                 runtime_code_bytes=100000,storage_growth_bytes=100000)
        b = {k:2*v for k,v in t.items()}
        e = dict(schema="capacity-measurement-v1", mode=mode,source_commit="a"*40,
                 measurement_sha256="b"*64,tx_qualified=t.copy(),block_qualified=b.copy())
        p = dict(schema=PROFILE,mode=mode,source_commit="a"*40,predecessor="c"*64,
                 activation_height=height,evidence=commitment(e),tx=t,block=b,
                 rates=dict.fromkeys(DIMS,1),base_fee=3)
        return p,e

    def test_osaka_limits_and_native_separate(self):
        p,e=self.make()
        self.assertEqual(verify_policy(p,e),commitment(p))
        p2,e2=self.make(gas=EIP7825+1)
        with self.assertRaises(CapacityError): verify_policy(p2,e2)
        p2,e2=self.make(NATIVE,gas=100_000_000)
        self.assertEqual(verify_policy(p2,e2),commitment(p2))
        with self.assertRaises(CapacityError):
            admit_transition(p,dict(p2,predecessor=commitment(p),activation_height=11),e2,
                             next_height=11,outgoing_policy_commitment=commitment(p))
    def test_bound_prospective(self):
        p,e=self.make()
        p2,e2=self.make(gas=8_000_000,height=11)
        p2["predecessor"]=commitment(p)
        self.assertEqual(admit_transition(p,p2,e2,next_height=11,outgoing_policy_commitment=commitment(p)),commitment(p2))
        for h,old in ((10,commitment(p)),(11,"f"*64)):
            with self.assertRaises(CapacityError): admit_transition(p,p2,e2,next_height=h,outgoing_policy_commitment=old)
        with self.assertRaises(CapacityError): limits(p2,height=10,active_commitment=commitment(p2))
    def test_evidence_binding_and_numeric(self):
        p,e=self.make()
        with self.assertRaises(CapacityError): verify_policy(dict(p,evidence="f"*64),e)
        bad=dict(p,tx=dict(p["tx"],slot_reads=1001))
        with self.assertRaises(CapacityError): verify_policy(bad,e)
        bad=dict(p,tx=dict(p["tx"],gas=True))
        with self.assertRaises(CapacityError): verify_policy(bad,e)
        bad=dict(p,rates=dict(p["rates"],gas=MAX_INT))
        with self.assertRaises(CapacityError): verify_policy(bad,e)
        bad=dict(p,rates=dict(p["rates"],wire_bytes=0))
        with self.assertRaises(CapacityError): verify_policy(bad,e)
    def test_initcode_floor_wire_and_runtime(self):
        p,e=self.make(); c=commitment(p)
        data=b"\xff"*EIP3860
        r=dict(p["tx"])
        self.assertEqual(intrinsic_and_floor(data,creation=True),(842_504,1_987_080))
        left,i,f=validate_intent(p,active_commitment=c,height=10,action="evm_create",
                    calldata=data,envelope_bytes=100000,reservation=r)
        self.assertEqual(left+i,r["gas"])
        for data2,r2 in ((data+b"x",r),(data,dict(r,calldata_bytes=1)),(data,dict(r,wire_bytes=10)),
                          (data,dict(r,gas=f-1)),(data,dict(r,gas=EIP7825+1))):
            with self.assertRaises(CapacityError):
                validate_intent(p,active_commitment=c,height=10,action="evm_create",calldata=data2,
                                envelope_bytes=100000,reservation=r2)
        self.assertEqual(validate_creation_runtime(p,b"x"*EIP170,r),EIP170)
        with self.assertRaises(CapacityError): validate_creation_runtime(p,b"x"*(EIP170+1),r)
        with self.assertRaises(CapacityError): validate_creation_runtime(p,b"x",dict(r,runtime_code_bytes=0))
        self.assertEqual(intrinsic_and_floor(b"",creation=False),(21000,21000))
    def test_block_vector_and_fees(self):
        p,e=self.make(); c=commitment(p); t=p["tx"]
        self.assertEqual(reserve_block(p,height=10,active_commitment=c,overhead=zeros(),reservations=[t,t]),p["block"])
        with self.assertRaises(CapacityError): reserve_block(p,height=10,active_commitment=c,overhead=dict(zeros(),wire_bytes=1),reservations=[t,t])
        with self.assertRaises(CapacityError): reserve_block(p,height=10,active_commitment=c,overhead=zeros(),reservations=[dict(t,slot_writes=t["slot_writes"]+1)])
        actual=dict(zeros(),gas=31000,wire_bytes=100,calldata_bytes=10,storage_growth_bytes=32)
        a=settle(p,reservation=t,actual=actual,outcome="success",intrinsic=21000,floor=21000,worker_gas_used=10000)
        self.assertEqual(a["reserved_fee"],a["charged_fee"]+a["refund"]); self.assertTrue(a["commit_effects"])
        with self.assertRaises(CapacityError): settle(p,reservation=t,actual=actual,outcome="worker-unavailable")
        with self.assertRaises(CapacityError): settle(p,reservation=t,actual=actual,outcome="reverted",intrinsic=21000,floor=21000,worker_gas_used=10000)
        with self.assertRaises(CapacityError): settle(p,reservation=t,actual=actual,outcome="resource-exhausted")
        exhausted=settle(p,reservation=t,actual=dict(actual,slot_reads=t["slot_reads"]+1),outcome="resource-exhausted")
        self.assertEqual(exhausted["reserved_fee"],exhausted["charged_fee"]); self.assertFalse(exhausted["commit_effects"])
    def test_floor_and_binding(self):
        p,e=self.make(); t=p["tx"]
        actual=dict(zeros(),gas=25000)
        a=settle(p,reservation=t,actual=actual,outcome="success",intrinsic=22000,floor=25000,worker_gas_used=0)
        self.assertTrue(a["commit_effects"])
        for bad in (dict(actual,gas=22000),dict(actual,gas=MAX_INT)):
            with self.assertRaises(CapacityError): settle(p,reservation=t,actual=bad,outcome="success",intrinsic=22000,floor=25000,worker_gas_used=0)

if __name__ == "__main__": unittest.main(verbosity=2)
