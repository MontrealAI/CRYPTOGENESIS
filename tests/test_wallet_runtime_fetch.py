"""Regression for a temporary HTTP 503 during the Windows wallet build."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import shlex
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/wallet-windows.yml"


class RuntimeInputs(unittest.TestCase):
    def options(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        calls = [s.strip() for s in text.splitlines() if s.strip().startswith("curl.exe ")]
        self.assertEqual(len(calls), 1)
        fetch = calls[0]
        self.assertIn("--output $file $($part.Value[0])", fetch)
        self.assertLess(text.index(fetch), text.index("Get-FileHash $file -Algorithm SHA256"))
        self.assertIn("-ne $part.Value[1]", text)
        self.assertIn("throw 'A runtime input differs from the source lock'", text)
        return shlex.split(fetch)[1:-3]

    def test_runtime_stays_https_and_digest_pinned(self):
        options = self.options()
        for name in ("--proto", "--proto-redir"):
            self.assertEqual(options[options.index(name) + 1], "=https")
        self.assertIn("--fail", options)
        self.assertNotIn("--insecure", options)

    @unittest.skipUnless(os.name == "posix" and shutil.which("curl") and shutil.which("openssl"),
                         "Linux curl and OpenSSL fixture")
    def test_retry_transient_status_without_appending_error_body(self):
        options = self.options()
        requests = []
        payload = b"pinned fixture bytes"

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                status = 404 if self.path == "/missing" else 503 if len(requests) == 1 else 200
                self.send_response(status)
                self.send_header("Content-Length", str(len(payload if status == 200 else b"temporary failure")))
                self.end_headers()
                self.wfile.write(payload if status == 200 else b"temporary failure")

            def log_message(self, *args):
                pass

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cert, key, artifact = (folder / name for name in ("cert", "key", "runtime"))
            subprocess.run(["openssl", "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                            "-x509", "-nodes", "-days", "1", "-subj", "/CN=localhost",
                            "-addext", "subjectAltName=IP:127.0.0.1", "-keyout", key, "-out", cert],
                           capture_output=True, check=True)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            with HTTPServer(("127.0.0.1", 0), Handler) as server:
                server.socket = context.wrap_socket(server.socket, server_side=True)
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    cmd = ["curl", *options, "--noproxy", "127.0.0.1", "--cacert", cert, "--output", artifact]
                    origin = f"https://127.0.0.1:{server.server_port}"
                    run = subprocess.run(cmd + [origin + "/runtime"], capture_output=True)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(artifact.read_bytes(), payload)
                    missing = subprocess.run(cmd + [origin + "/missing"], capture_output=True)
                    self.assertNotEqual(missing.returncode, 0)
                    self.assertEqual(requests, ["/runtime", "/runtime", "/missing"])
                finally:
                    server.shutdown()
                    thread.join()
