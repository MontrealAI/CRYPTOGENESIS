"""Public-proof context tests using pseudodata and no account or vault."""
from types import SimpleNamespace
import json,unittest
from unittest.mock import Mock
import pending_mac_native as m
from pending_eice_operator import ACTION,Hold,digest,SEATS
from pending_two_phase import H

p=lambda i:f"{i:064x}"
def sample():
    plan=dict(run=p(1),pending=p(2),parent=("a"*96+":"+"b"*96),runtime=p(4),not_before=1,latest_stop=99,
              seats={n:dict(volume=p(10+i),binding=p(20+i),journal=p(30+i)) for i,n in enumerate(SEATS)})
    scope=dict(run=plan["run"],id=plan["pending"],h2_tip=plan["parent"])
    return plan,scope

class Cases(unittest.TestCase):
    def test_independent_Founder_raw_pin_and_scope(self):
        plan,_=sample()
        a=dict(plan_sha=digest(plan),approval=ACTION,not_before=1,expires=99,decision=p(10))
        raw=json.dumps(a).encode()
        self.assertEqual(m.pinned_authority(m.h(raw),plan)(raw),a)
        with self.assertRaises(Hold):m.pinned_authority(m.h(raw),plan)(raw+b"\n")
        a["plan_sha"]=p(99);raw=json.dumps(a).encode()
        with self.assertRaises(Hold):m.pinned_authority(m.h(raw),plan)(raw)
    def test_full_current_RO_reports_must_equal_prior_independent_readbacks(self):
        plan,scope=sample()
        reports={"scope":H(scope),"seats":{n:dict(device=s["volume"],report={
            "schema":"community-00001-pending-round-preflight/1","seat":n,"id":plan["pending"],
            "parent":plan["parent"],"binding":s["binding"],"queue":"one-exact-id",
            "journal":"existing-bound-predecision","commitment":s["journal"],"resubmit_authorized":False})
                 for n,s in plan["seats"].items()}}
        self.assertEqual(m.exact_current_report_pin(plan,scope,reports),H(reports))
        reports["seats"]["seat-d"]["report"]["commitment"]=p(100)
        with self.assertRaises(Hold):m.exact_current_report_pin(plan,scope,reports)
    def test_current_H2_scope_deadline_uses_native_and_existing_AWS_boundary(self):
        plan,scope=sample()
        native=m.NativeContext.__new__(m.NativeContext)
        native._plan=Mock()
        native._renewal=Mock(return_value=({"statement":{"valid_until":84}},{"height":2}))
        native.clock=lambda:5
        native.guest_stop=95
        native.reference={"bindings":{n:plan["seats"][n]["binding"] for n in SEATS}}
        native.retained={};native.controller="fixture";native.h2=SimpleNamespace()
        native.h2seal={};native.policy={};native.wp=p(90);native.backend=None;native.roster={}
        result=native.validated_context(plan,b"pseudo-only")
        self.assertEqual(result["scope"]["stop"],83)
        self.assertEqual(result["scope_pin"],H(result["scope"]))
        self.assertEqual(native.fresh_anchor,{"height":2})
        native.clock=lambda:84
        with self.assertRaises(Hold):native.validated_context(plan,b"pseudo-only")
if __name__=="__main__":unittest.main()
