"""Local TLS tests. No sockets opened and no production credentials."""
from hashlib import sha256
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import community_https as edge


class Handoff(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        d = Path(work.name)
        self.cert = d/"leaf.pem"
        self.key = d/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1",
                        "-nodes","-days","1","-subj","/CN=fixture","-addext","subjectAltName=IP:192.0.2.10",
                        "-keyout", self.key, "-out", self.cert], check=True, stderr=subprocess.PIPE)
        self.pin = sha256(ssl.PEM_cert_to_DER_cert(self.cert.read_text())).hexdigest()
        # Ephemeral trust anchor only inside this fixture. Keep CERT_REQUIRED
        # and real IP SAN, ALPN, chain and leaf verification for the handshake.
        env = patch.dict(os.environ, {"SSL_CERT_FILE":str(self.cert)})
        env.start()
        self.addCleanup(env.stop)
        self.origin = "https://192.0.2.10"
        self.app = SimpleNamespace(origin=self.origin, host="192.0.2.10", admission=Mock())
        self.listener = Mock()
        self.stop = int(time.time()) + 60
        self.protected = Mock(return_value=True)
        self.serve = self.enterContext(patch.object(edge, "serve"))

    def run_edge(self):
        edge.serve_pinned_ipv4(self.listener, self.app, self.protected, self.stop,
                               chain=self.cert, key=self.key, expected_origin=self.origin,
                               expected_leaf_sha256=self.pin)

    def test_verified_context_itself_is_handed_off(self):
        seen = []
        real = edge._verify_pair

        def capture(ctx, *args):
            real(ctx, *args)
            seen.append(ctx)

        with patch.object(edge, "_verify_pair", side_effect=capture):
            self.run_edge()
        self.assertEqual(len(seen), 1)
        self.serve.assert_called_once()
        listener, ctx, app, ready, stop = self.serve.call_args.args
        self.assertIs(listener, self.listener)
        self.assertIs(ctx, seen[0])
        self.assertIs(app, self.app)
        self.assertEqual(stop, self.stop)
        self.assertTrue(ready())
        self.protected.return_value = False
        self.assertFalse(ready())
        self.listener.close.assert_called()

    def rejected(self):
        with self.assertRaises((ValueError, ssl.SSLError)):
            self.run_edge()
        self.serve.assert_not_called()
        self.listener.close.assert_called()

    def test_wrong_ip_certificate(self):
        self.app.host = "192.0.2.11"
        self.app.origin = self.origin = "https://" + self.app.host
        self.rejected()

    def test_swapped_origin(self):
        self.origin = "https://192.0.2.11"
        self.rejected()

    def test_wrong_leaf(self):
        self.pin = "0"*64
        self.rejected()

    def test_alpn_required(self):
        original = edge.context

        def different(*args):
            ctx = original(*args)
            ctx.set_alpn_protocols(["h2"])
            return ctx

        with patch.object(edge, "context", side_effect=different):
            self.rejected()

    def test_lease_lost_during_handshake(self):
        self.app.admission.check_window.side_effect = [None, ValueError("window")]
        self.rejected()
        self.assertEqual(self.app.admission.check_window.call_count, 2)

    def test_stop_during_handshake(self):
        self.protected.side_effect = [True, False]
        self.rejected()

    def test_expired(self):
        self.stop = int(time.time())
        self.rejected()


if __name__ == "__main__":
    unittest.main()
