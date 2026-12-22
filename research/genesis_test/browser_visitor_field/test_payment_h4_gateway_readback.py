"""Disposable join of trusted provider and gateway-loopback observations."""
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from payment_h4_gateway_readback import bind_gateway_observation
from payment_h4_mac_route import check_mac_route

def raw(x):return json.dumps(x,separators=(",",":"),sort_keys=True).encode()
def pin(x):return hashlib.sha256(x).hexdigest()

class TestHandoff(TestCase):
    def setUp(self):
        base={"run":"a"*64,"gateway":"b"*64,"challenge":"c"*64,"guards":"d"*64}
        self.a=dict(base,schema="community-00001-gateway-mac-probe-placement/1",
           purpose="private-readiness-only",not_before=100,stop=180,egress="8.8.8.8")
        self.b=dict(base,schema="community-00001-gateway-probe-provider-observation/1",
           ipv4="1.1.1.1",observed_at=124,state="running",
           rule={"source":"8.8.8.8/32","port":443,"protocol":"tcp","only_route":True},
           acme_removed=True,validator_count=4,validators_stopped=4)
        self.l={k:self.b[k] for k in ("run","challenge","ipv4")}
        self.l.update(schema="community-00001-gateway-probe-loopback/1",observed_at=123,
                      result={"vantage":"guest-loopback","qualified":True,"stage":"passed","peer_sha256":"e"*64})

    def bind(self, **overrides):
        a,b,l=raw(self.a),raw(self.b),raw(self.l)
        return bind_gateway_observation(a,pin(a),b,pin(b),l,pin(l),
                                        earliest=overrides.get("earliest",121),now=overrides.get("now",125))

    @patch("payment_h4_mac_route.observe_mac_egress",return_value="8.8.8.8")
    @patch("payment_h4_mac_route.qualify_private_probe")
    def test_current_exact_mac_probe_consumes_handoff(self,probe,ip):
        got=self.bind()
        probe.return_value=dict(self.l["result"],vantage="external-exact-ip")
        a=raw(self.a)
        v=check_mac_route(a,pin(a),got,pin(got),"f"*64,b"fixture",121,125)
        self.assertTrue(v["qualified"])
        self.assertNotIn(b"token",got)

    def test_diff_host_ongoing_challenge_old_ip_expired_missing_stopped_or_failed_listener(self):
        for target,key,value in ((self.b,"gateway","1"*64),(self.b,"acme_removed",False),
                 (self.l,"ipv4","1.0.0.1"),(self.l,"observed_at",120),
                 (self.b,"state","stopped"),(self.b,"validators_stopped",3),
                 (self.l,"result",dict(self.l["result"],qualified=False))):
            before=target[key]
            with self.subTest(key=key),self.assertRaises(ValueError):
                target[key]=value; self.bind()
            target[key]=before
        with self.assertRaises(ValueError):self.bind(now=180)
