"""Disposable integration of the exact coordinator callback order."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from payment_h4_controller import h
from payment_provider_gate import ACTION,GENESIS,H3,RUNTIME,SEATS,digest
from payment_h4_coordinator import run_payment_once


def p(x):
    return h(x.encode())


class TestCoordinator(unittest.TestCase):
    def setUp(self):
        self.seq=[]
        host=p("gateway")
        seats={n:{k:p(n+k) for k in ("host","volume","fingerprint","binding","approval")} for n in SEATS}
        self.plan=dict(schema="community-00001-private-h4-provider-plan/1",run=p("run"),runtime=RUNTIME,
         genesis=GENESIS,floor=H3,bundle=p("bundle"),bootstrap=p("boot"),gateway_build=p("build"),
         owner_source=p("owner"),seats=seats,gateway={"host":host,"fingerprint":p("gw")},
         stop={"control":p("stop"),"targets":[x["host"] for x in seats.values()]+[host],"at":120},
         cleanup={"control":p("cleanup"),"at":124},baseline=p("baseline"),
         approved_from=100,expires=130,action=ACTION)
        self.scope={"run":self.plan["run"],"stop":120,"h3_tip":H3,"decision":p("decision"),
                    "devices":{n:seats[n]["volume"] for n in SEATS}}
        self.auth={"run":self.scope["run"],"decision":self.scope["decision"],
                   "scope":self.scope,"scope_pin":digest(self.scope),"plan":digest(self.plan)}
        self.tx={"body":{"kind":"transfer","actor":"returning","chain_id":"fixture","nonce":0,
                         "payload":{"to":"alice","amount":7,"fee":9}},"signatures":{}}
        self.txid=transaction_id(self.tx)
        self.funded={"head":SimpleNamespace(tip=H3,height=3,chain_id="fixture",round_envelope_budget=20000),
                     "grant_account":"returning"}
        self.observed={"scope":self.auth["scope_pin"],"run":self.auth["run"],"challenge":p("observed"),
                      "observed_at":105,"payment_id":self.txid,"envelope":h(canonical(self.tx)),
                      "origin":"https://fixture.invalid"}
        self.incomplete=False
        self.bad_stop=False

    def authority(self,plan):
        self.seq.append("authority")
        return self.auth

    def receive(self):
        self.seq.append("Safari payment")
        return {"wire":canonical(self.tx),"observed":self.observed,"challenge":p("observed"),"earliest":103}

    def stage(self,response,marker,auth):
        self.seq.append("protected observation")
        return {n:"H4 OBSERVATION STAGED "+h(marker) for n in (SEATS[:-1] if self.incomplete else SEATS)}

    def close(self,plan,auth):
        self.seq.append("STOP/cleanup")
        hosts={row["host"]:dict(volume=row["volume"],fingerprint=row["fingerprint"],status="stopped")
               for row in plan["seats"].values()}
        gw=plan["gateway"]
        hosts[gw["host"]]={"volume":None,"fingerprint":gw["fingerprint"],"status":"running" if self.bad_stop else "stopped"}
        readback=dict(challenge=p("close"),plan_sha=digest(plan),observed_at=124,hosts=hosts,
            stop=dict(plan["stop"],armed=False),cleanup=dict(plan["cleanup"],armed=False),baseline=plan["baseline"],
            temporary_rules=False,budget_cad_cents=0,free_plan=True,phase="closed",gateway_private=False)
        return {"observation":readback,"challenge":p("close"),"earliest":122,"now":125}

    def confirm_window(self,*a):
        if getattr(self,"fail_window",False):
            self.seq.append("window failure")
            raise ValueError("provider window readback failure")

    def claim(self,*a):
        self.seq.append("claim")
        if getattr(self,"fail_claim",False):
            raise OSError("ambiguous durable claim write")

    def call(self):
        return run_payment_once(self.plan,self.funded,None,[],{},None,p("retained"),
            clock=lambda:108,confirm_window=self.confirm_window,confirm_authority=self.authority,
            durable_run_claim=self.claim,
            report_safari_ready=lambda *a:self.seq.append("Safari ready"),
            receive_edge=self.receive,stage_observed=self.stage,
            witness_once=lambda *a:self.seq.append("witness"),stop_then_readback=self.close)

    def native_runner(self,*a,**kw):
        kw["ready_for_safari"]()
        wire=kw["receive_payment_once"]()
        self.seq.append("native admit")
        kw["witness_h4_once"](transaction_id(json.loads(wire)),{},"h4")
        return (None,None,{"id":self.txid})

    def test_callback_order_and_confirmed_close(self):
        with patch("payment_h4_coordinator.finish_current_payment",side_effect=self.native_runner):
            x=self.call()
        self.assertEqual(x["payment_id"],self.txid)
        self.assertEqual(self.seq,["authority","claim","Safari ready","Safari payment","protected observation",
                                  "native admit","witness","STOP/cleanup"])

    def test_unconfirmed_sideband_has_no_native_admit_and_still_closes(self):
        self.incomplete=True
        with patch("payment_h4_coordinator.finish_current_payment",side_effect=self.native_runner),self.assertRaises(ValueError):
            self.call()
        self.assertNotIn("native admit",self.seq)
        self.assertEqual(self.seq[-1],"STOP/cleanup")

    def test_no_success_before_verified_five_host_stop(self):
        self.bad_stop=True
        with patch("payment_h4_coordinator.finish_current_payment",side_effect=self.native_runner),self.assertRaises(ValueError):
            self.call()
        self.assertIn("native admit",self.seq)
        self.assertEqual(self.seq.count("STOP/cleanup"),1)


    def test_initial_provider_readback_failure_still_closes(self):
        self.fail_window=True
        with patch("payment_h4_coordinator.finish_current_payment") as native:
            with self.assertRaisesRegex(ValueError,"provider window readback failure"):
                self.call()
            native.assert_not_called()
        self.assertEqual(self.seq,["authority","window failure","STOP/cleanup"])

    def test_ambiguous_durable_claim_write_still_closes_without_retry(self):
        self.fail_claim=True
        with patch("payment_h4_coordinator.finish_current_payment") as native:
            with self.assertRaisesRegex(OSError,"ambiguous durable claim write"):
                self.call()
            native.assert_not_called()
        self.assertEqual(self.seq,["authority","claim","STOP/cleanup"])

    def test_untrusted_scope_never_issues_stop(self):
        self.auth["scope_pin"]=p("wrong scope pin")
        with patch("payment_h4_coordinator.finish_current_payment") as native:
            with self.assertRaises(ValueError):
                self.call()
            native.assert_not_called()
        self.assertEqual(self.seq,["authority"])
