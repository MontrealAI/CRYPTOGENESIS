import json
import unittest
from unittest.mock import patch

from payment_h4_controller import h
from payment_h4_handoff import require_ready_payment_handoff
from payment_provider_gate import digest
import test_payment_h4_handoff_join as fixture


class TestHandoff(unittest.TestCase):
    def setUp(self):
        baseline=fixture.TestJoin()
        baseline.setUp()
        self.c=baseline.c
        self.proposal=baseline.proposal
        self.proof=h(b'synthetic independent route proof')
        # Real proposal derivation is exercised in TestJoin. This opaque input
        # represents the separately verified same-window Mac receipt pin.
        self.proposal['private_mac_route_proof']=self.proof
        self.decision=self.c.auth['decision']

    def bind(self, *, change=None, proof=None, decision=None, now=108, auth=None, badpin=False):
        p=dict(self.proposal,**(change or {}))
        raw=json.dumps(p,sort_keys=True,separators=(',',':')).encode()
        return require_ready_payment_handoff(raw,h(b'wrong') if badpin else h(raw),
            proof or self.proof,self.c.auth if auth is None else auth,
            decision or self.decision,now=now)

    def test_exact_handoff_composes_into_coordinator(self):
        self.c.plan,self.c.auth=self.bind()
        with patch('payment_h4_coordinator.finish_current_payment',side_effect=self.c.native_runner):
            out=self.c.call()
        self.assertEqual(out['payment_id'],self.c.txid)
        self.assertEqual(out['cleanup'],'five-stopped-and-baseline')

    def test_refuses_bad_pin_route_and_authority(self):
        bad=[dict(badpin=True),dict(proof=h(b'wrong')),dict(decision=self.proposal['placement']),
             dict(auth=self.proposal),dict(now=300),dict(change={'can_activate':True}),
             dict(change={'origin':'https://fixture.invalid'}),
             dict(change={'plan_sha':h(b'other plan')}),
             dict(change={'plan':dict(self.c.plan,gateway_build=h(b'other build'))}),
             dict(auth=dict(self.c.auth,scope_pin=h(b'wrong scope')))]
        for args in bad:
            with self.subTest(args=args),self.assertRaises(ValueError):
                self.bind(**args)
        self.assertEqual(self.c.seq,[])


if __name__=='__main__':
    unittest.main()
