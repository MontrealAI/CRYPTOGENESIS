"""Offline, no deploy or AWS. Compare separately authenticated probe boundaries."""
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from payment_h4_mac_route import check_mac_route,require_same_window_mac_verdict

def raw(d):
    return json.dumps(d,sort_keys=True,separators=(",",":")).encode()

def pin(b):
    return hashlib.sha256(b).hexdigest()

class TestMacRoute(TestCase):
    def setUp(self):
        self.a={"schema":"community-00001-gateway-mac-probe-placement/1","purpose":"private-readiness-only",
                "run":"a"*64,"gateway":"b"*64,"not_before":100,"stop":180,"egress":"8.8.8.8",
                "challenge":"c"*64,"guards":"d"*64}
        self.local={"vantage":"guest-loopback","qualified":True,"stage":"passed","peer_sha256":"e"*64}
        self.o={"schema":"community-00001-gateway-mac-probe-readback/1",
                **{k:self.a[k] for k in ("run","gateway","challenge","guards")},
                "ipv4":"1.1.1.1","observed_at":125,
                "rule":{"source":"8.8.8.8/32","port":443,"protocol":"tcp","only_route":True},
                "loopback":self.local,"acme_removed":True,"four_stopped":True}

    def check(self, own_pin=None, observer_pin=None, now=131):
        a,b=raw(self.a),raw(self.o)
        return check_mac_route(a,own_pin or pin(a),b,observer_pin or pin(b),"f"*64,b"challenge",120,now)

    @patch("payment_h4_mac_route.qualify_private_probe")
    @patch("payment_h4_mac_route.observe_mac_egress",return_value="8.8.8.8")
    def test_same_certificate_from_exact_mac_ingress(self,ip,probe):
        probe.return_value=dict(self.local,vantage="external-exact-ip")
        self.assertTrue(self.check()["qualified"])
        probe.assert_called_once_with("1.1.1.1","external-exact-ip","f"*64,b"challenge",131,180)
        probe.return_value=dict(probe.return_value,peer_sha256="9"*64)
        self.assertEqual(self.check()["stage"],"certificate-changed")

    @patch("payment_h4_mac_route.qualify_private_probe")
    @patch("payment_h4_mac_route.observe_mac_egress",return_value="9.9.9.9")
    def test_changed_source_stops_instead_of_broadening_ingress(self,ip,probe):
        self.assertEqual(self.check()["stage"],"mac-egress-changed")
        probe.assert_not_called()

    @patch("payment_h4_mac_route.qualify_private_probe")
    @patch("payment_h4_mac_route.observe_mac_egress")
    def test_no_contact_before_readback_fences(self,ip,probe):
        for key,value in (("acme_removed",False),("four_stopped",False),
                          ("observed_at",119),("challenge","0"*64),("ipv4","127.0.0.1"),
                          ("loopback",dict(self.local,qualified=False))):
            old=self.o[key]
            self.o[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.check()
            self.o[key]=old
        self.o["rule"]["source"]="0.0.0.0/0"
        with self.assertRaises(ValueError):self.check()
        self.o["rule"]["source"]="8.8.8.8/32"
        with self.assertRaises(ValueError):self.check(now=180)
        with self.assertRaises(ValueError):self.check(own_pin="7"*64)
        with self.assertRaises(ValueError):self.check(observer_pin="8"*64)
        ip.assert_not_called()
        probe.assert_not_called()


    def test_same_window_only(self):
        aa,bb=raw(self.a),raw(self.o)
        result={"qualified":True,"boundary":"matching-private-readiness","stage":"passed"}
        obj={"schema":"community-00001-private-mac-route-verdict/1","placement":pin(aa),
             "readback":pin(bb),"observed_at":131,"result":result}
        def bind(v=obj,**changes):
            cc=raw(v)
            case=dict(expected_run=self.a["run"],expected_ipv4=self.o["ipv4"],
                      expected_certificate=self.local["peer_sha256"],earliest=122,now=132)
            case.update(changes)
            return require_same_window_mac_verdict(cc,pin(cc),aa,pin(aa),bb,pin(bb),**case)
        self.assertFalse(bind()["can_activate"])
        with self.assertRaises(ValueError):bind(expected_ipv4="1.0.0.1")
        with self.assertRaises(ValueError):bind(expected_certificate="f"*64)
        with self.assertRaises(ValueError):bind(now=180)
        with self.assertRaises(ValueError):bind(expected_run="0"*64)
        with self.assertRaises(ValueError):bind(dict(obj,readback="0"*64))
        with self.assertRaises(ValueError):bind(dict(obj,result=dict(result,qualified=False)))
