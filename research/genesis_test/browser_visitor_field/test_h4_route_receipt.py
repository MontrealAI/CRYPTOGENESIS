"""Offline wire compatibility, with synthetic addresses and mocked HTTPS."""
from unittest import TestCase
from unittest.mock import patch

from h4_route_receipt import H, compact, mac_accept, mac_packet
from payment_h4_mac_route import check_mac_route, require_same_window_mac_verdict


class RouteReceiptTest(TestCase):
    def test_archived_contract(self):
        hosts={i:dict(State=dict(Name='stopped')) for i in 'abcd'}
        hosts['g']=dict(State=dict(Name='running'),PublicIpAddress='1.1.1.1')
        args=['run','g',list('12345'),'1.1.1.1','8.8.8.8',10,200,30,'c'*64,'e'*64,b'run',dict(IsEgress=False,IpProtocol='tcp',FromPort=443,ToPort=443,CidrIpv4='8.8.8.8/32'),hosts,'abcd',True]
        p=mac_packet(*args)
        a,b=[compact(p[k]).encode() for k in ['placement','readback']]
        with patch('payment_h4_mac_route.observe_mac_egress',return_value='8.8.8.8'),patch('payment_h4_mac_route.qualify_private_probe',return_value=dict(p['readback']['loopback'],vantage='external-exact-ip')):
         res=check_mac_route(a,H(a),b,H(b),p['challenge'],b'run',30,31)
        v=dict(schema='community-00001-private-mac-route-verdict/1',observed_at=31,placement=H(a),readback=H(b),result=res)
        raw=compact(v).encode()
        mac_accept(p,raw.decode(),32)
        self.assertFalse(require_same_window_mac_verdict(raw,H(raw),a,H(a),b,H(b),expected_run=H(b'run'),expected_ipv4='1.1.1.1',expected_certificate='c'*64,earliest=30,now=32)['can_activate'])
        for k,z in [(14,False),(2,[]),(4,'1.1.1.0'),(3,'1.0.0.1'),(7,201),(13,'aabc')]:
         q=args.copy();q[k]=z
         try:mac_packet(*q)
         except ValueError:continue
         raise AssertionError(k)
        for d in [dict(observed_at=29),dict(readback='x'),dict(result=dict(res,qualified=False)),dict(placement='x'),dict(observed_at=90),dict(schema='private-b4-mac-verdict/1')]:
         try:mac_accept(p,compact(dict(v,**d)),32)
         except ValueError:continue
         raise AssertionError(d)
