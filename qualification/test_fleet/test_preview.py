import http.client
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import fleet
import operator_service as op


class LockedPreview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        fleet.initialize(self.root)
        self.light = self.root / "runtime" / op.LIGHT
        self.other = self.root / "runtime" / op.CONSTITUTIONAL

    def test_volume_binding(self):
        state = self.root / "state"
        state.mkdir()
        original = op.bind_volume(state, op.LIGHT, "1" * 64)
        self.assertEqual(op.bind_volume(state, op.LIGHT, "1" * 64), original)
        for name, token_hash in ((op.CONSTITUTIONAL, "1" * 64), (op.LIGHT, "2" * 64)):
            with self.assertRaises(ValueError):
                op.bind_volume(state, name, token_hash)
        (state / "console.json").unlink()
        (state / "intent").write_bytes(b"STOP")
        with self.assertRaises(ValueError):
            op.bind_volume(state, op.LIGHT, "1" * 64)

    def test_stop_and_volume_readback(self):
        rows = {op.LIGHT: dict(stop=False, volume="1" * 64),
                op.CONSTITUTIONAL: dict(stop=False, volume="2" * 64)}
        with patch.object(fleet, "inspect", side_effect=rows.__getitem__):
            fleet.readback(self.root)
            rows[op.LIGHT]["stop"] = True
            fleet.readback(self.root)
            rows[op.LIGHT]["stop"] = False
            with self.assertRaisesRegex(ValueError, "STOP lost"):
                fleet.readback(self.root)
            rows[op.LIGHT]["volume"] = "3" * 64
            with self.assertRaisesRegex(ValueError, "volume changed"):
                fleet.readback(self.root)
            (self.root / ".console-volumes").unlink()
            with self.assertRaisesRegex(ValueError, "missing host record"):
                fleet.readback(self.root)

    def test_control_pair(self):
        first = (self.light / "operator").read_bytes()
        self.assertNotEqual(first, (self.other / "operator").read_bytes())
        fleet.initialize(self.root)
        self.assertEqual(first, (self.light / "operator").read_bytes())
        (self.light / "operator").unlink()
        with self.assertRaises(FileNotFoundError):
            fleet.initialize(self.root)
        self.assertFalse((self.light / "operator").exists())

    def test_control_review(self):
        for name in ("operator", "operator.sha256"):
            (self.other / name).unlink()
            shutil.copy(self.light / name, self.other / name)
        with self.assertRaisesRegex(ValueError, "invalid operator pair"):
            fleet.initialize(self.root)

    def test_locked_intent(self):
        old = "a" * 64
        (self.root / "intent").write_text(old)
        s = op.Supervisor(op.LIGHT, self.root, self.root, old, preview=True)
        with patch.object(op.subprocess, "Popen") as process:
            s.tick()
            for command in ("launch", "recover"):
                with self.assertRaises(ValueError):
                    s.command(command)
        process.assert_not_called()
        self.assertEqual((self.root / "intent").read_text(), old)
        self.assertEqual(s.status(), "LOCKED")
        s.command("stop")
        self.assertTrue(s.stop_requested())
        self.assertTrue(op.Supervisor(op.LIGHT, self.root, self.root, old, preview=True).stop_requested())

    def console(self):
        s = op.Supervisor(op.LIGHT, self.root, self.root, "", preview=True)
        token_hash = (self.light / "operator.sha256").read_text().strip()
        server = op.make_server(s, op.LIGHT, token_hash, "http://127.0.0.1:8781",
                                Path(__file__).parent, ("127.0.0.1", 0))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def test_http_readback(self):
        server = self.console()
        for action, token_source, expected in [
            ("/?lang=fr", None, 200), ("/status", None, 200), ("/launch", self.light, 409),
            ("/recover", self.light, 409), ("/stop", self.other, 403),
            ("/stop", self.light, 200), ("/status", None, 200),
        ]:
            conn = http.client.HTTPConnection(*server.server_address, timeout=3)
            try:
                headers = {"Host": "127.0.0.1:8781", "Origin": "http://127.0.0.1:8781"}
                if token_source:
                    headers["Authorization"] = "Bearer " + (token_source / "operator").read_text().strip()
                conn.request("POST" if token_source else "GET", action, headers=headers)
                response = conn.getresponse()
                self.assertEqual(response.status, expected)
                data = response.read()
                if action == "/status":
                    self.assertEqual(json.loads(data), dict(network=op.LIGHT, status="LOCKED",
                                                            preview=True, stop_requested=(self.root / "intent").exists()))
            finally:
                conn.close()

    def test_compose_local(self):
        text = (Path(__file__).parent / "compose.yaml").read_text()
        self.assertNotIn("MANIFEST_SHA256", text)
        self.assertNotIn("/release", text)
        self.assertNotIn("${", text)
        for network, port in fleet.PORTS.items():
            self.assertIn(f'ports: ["127.0.0.1:{port}:8080"]', text)
            self.assertIn(f"./runtime/{network}/operator.sha256:/run/operator.sha256:ro", text)
        image = (Path(__file__).parent / "Dockerfile").read_text().splitlines()[0]
        self.assertRegex(image, r"^FROM docker.io/library/python@sha256:[a-f0-9]{64}$")
