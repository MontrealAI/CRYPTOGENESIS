"""Disposable returning-payment marker tests; remote is compiled only."""
import json
from types import SimpleNamespace
from unittest import TestCase
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from guarded_h2_round import SEATS
from payment_provider_stdio import digest
from payment_h4_controller import h
from payment_provider_gate import H3
from payment_h4_observed_sideband import candidate_marker, ROOT_PROGRAM

def pin(word):
    return h(word.encode())

class TestObservedSideband(TestCase):
    def setUp(self):
        self.head=SimpleNamespace(tip=H3,height=3,chain_id="fixture",round_envelope_budget=65536)
        self.funded={"head":self.head,"grant_account":"returning"}
        self.scope={"run":pin("run"),"decision":pin("decision"),"stop":180,
                    "h3_tip":H3,"devices":{s:pin(s) for s in SEATS}}
        self.scope_pin=digest(self.scope)
        self.body=dict(kind="transfer",actor="returning",chain_id="fixture",
                       nonce=0,payload={"to":"alice","amount":7,"fee":9})
        self.ch=pin("independent")
        self.tx={"body":self.body,"signatures":{}}

    def make(self, obs_changes=None, time=156, supplied=None):
        wire=canonical(self.tx)
        obs={"scope":self.scope_pin,"run":self.scope["run"],"challenge":self.ch,
             "observed_at":155,"payment_id":transaction_id(self.tx),"envelope":h(wire),
             "origin":"https://example.test"}
        obs.update(obs_changes or {})
        return candidate_marker(self.funded,self.scope,self.scope_pin,obs,
               wire if supplied is None else supplied,self.ch,154,time)

    def test_only_exact_observed_id_is_staged(self):
        self.assertEqual(json.loads(self.make()),{"run":self.scope["run"],"scope":self.scope_pin,
                                                   "payment_id":transaction_id(self.tx)})
        compile(ROOT_PROGRAM,"<unexecuted-root-sideband>","exec")

    def test_stale_wrong_challenge_payment_or_bytes(self):
        for fields in ({"scope":pin("other")},{"run":pin("other")},{"challenge":pin("other")},
                       {"observed_at":153},{"payment_id":pin("other")},{"envelope":pin("other")}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                self.make(fields)
        with self.assertRaises(ValueError): self.make(time=180)
        with self.assertRaises(ValueError): self.make(supplied=b"mismatch")

    def test_no_grant_different_actor_or_different_payment(self):
        initial=dict(self.body)
        for key,value in (("kind","grant"),("actor","other"),("chain_id","other"),("nonce",False),
                          ("payload",{"to":"alice","amount":7,"fee":8}),
                          ("payload",{"to":"alice","amount":7,"fee":9.0})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.tx["body"]=dict(initial,**{key:value})
                self.make()
