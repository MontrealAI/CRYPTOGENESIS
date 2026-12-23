from unittest import TestCase
from base64 import b64encode
from fresh_h45_observer import bound_controls,request,digest,hosts
from test_payment_provider_stop_readback import fixture


class Evidence(TestCase):
    def test_readback(self):
        spec,rows=fixture()
        for r,s in zip(rows,[spec['stop'],*spec['cleanup']]):
            r.update(request(spec,s))
        def read():
            return bound_controls(rows,spec,digest(spec),1799999990)
        self.assertEqual(len(read()['stop']['targets']),5)
        rows[-1]['Target']['RetryPolicy']['MaximumRetryAttempts']=1
        self.assertRaises(ValueError,read)
        rows.pop()
        self.assertRaises(ValueError,read)

    def test_fingerprints(self):
        ids=fixture()[0]['hosts']
        keys={v:b64encode(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'+bytes([i])*32)
              for i,v in enumerate(ids)}
        observed={v:dict(state='stopped',devices={}) for v in ids}
        self.assertEqual(len(hosts(observed,keys)),5)
        keys[ids[1]]=keys[ids[0]]
        self.assertRaises(ValueError,hosts,observed,keys)
