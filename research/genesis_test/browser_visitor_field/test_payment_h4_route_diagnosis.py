"""Disposable route diagnostic results; never probes a real gateway."""
import ssl
from unittest import TestCase
from unittest.mock import patch
from payment_h4_tls_probe import qualify_private_probe,compare_private_probes

class TestRouteDiagnostic(TestCase):
    args=("8.8.8.8","guest-loopback","a"*64,b"label",100,190)
    def packet(self,status=200,body=b"label",pin="c"*64):
        return dict(stage="http",status=status,body=body,peer_sha256=pin)

    @patch("payment_h4_tls_probe._challenge_request")
    def test_match_positive_and_denial_without_leaking_credential(self, request):
        request.side_effect=[self.packet(),self.packet(403,b"")]
        r=qualify_private_probe(*self.args)
        self.assertTrue(r["qualified"])
        self.assertEqual(request.call_args_list[0].args[:3],("8.8.8.8","127.0.0.1","a"*64))
        self.assertEqual(request.call_args_list[1].args[:3],("8.8.8.8","127.0.0.1",None))
        self.assertNotIn("label",str(r))
        external=dict(r,vantage="external-exact-ip")
        self.assertTrue(compare_private_probes(r,external)["qualified"])
        self.assertEqual(compare_private_probes(r,dict(external,peer_sha256="b"*64))["stage"],"certificate-changed")

    @patch("payment_h4_tls_probe._challenge_request")
    def test_loopback_and_external_failure_remain_distinguishable(self, request):
        request.return_value={"stage":"tcp-timeout"}
        loop=qualify_private_probe(*self.args)
        ext=qualify_private_probe(self.args[0],"external-exact-ip",*self.args[2:])
        self.assertEqual(request.call_args.args[:2],("8.8.8.8","8.8.8.8"))
        self.assertEqual(compare_private_probes(loop,ext)["boundary"],"listener-or-local-tls")
        good=dict(loop,qualified=True,peer_sha256="b"*64)
        self.assertEqual(compare_private_probes(good,ext)["boundary"],"external-reachability")

    @patch("payment_h4_tls_probe._challenge_request")
    def test_http_denial_must_be_403_empty_with_same_certificate(self,request):
        for reply,expected in ((self.packet(302,b""),"http-unexpected"),
                               (self.packet(403,b"unexpected"),"http-unexpected"),
                               (self.packet(403,b"","f"*64),"certificate-changed")):
            with self.subTest(reply=reply):
                request.side_effect=[self.packet(),reply]
                v=qualify_private_probe(*self.args)
                self.assertFalse(v["qualified"])
                self.assertEqual(v["stage"],expected)

    @patch("payment_h4_tls_probe.time.time",return_value=120)
    @patch("payment_h4_tls_probe.socket.create_connection")
    @patch("payment_h4_tls_probe.ssl.create_default_context")
    def test_actual_branch_keeps_exact_ip_hostname_when_using_loopback(self,context,socket,clock):
        ctx=context.return_value
        ctx.verify_mode=ssl.CERT_REQUIRED
        ctx.check_hostname=True
        ctx.wrap_socket.side_effect=ssl.SSLCertVerificationError("test")
        out=qualify_private_probe(*self.args)
        self.assertEqual(out["stage"],"certificate-trust")
        socket.assert_called_once_with(("127.0.0.1",443),timeout=8)
        self.assertEqual(ctx.wrap_socket.call_args.kwargs,{"server_hostname":"8.8.8.8"})

    @patch("payment_h4_tls_probe._challenge_request")
    def test_wrong_ip_vantage_or_token_never_starts_socket(self,request):
        for i,v in ((0,"127.0.0.1"),(1,"other"),(2,"not an opaque challenge")):
            a=list(self.args);a[i]=v
            with self.assertRaises(ValueError):qualify_private_probe(*a)
        request.assert_not_called()
