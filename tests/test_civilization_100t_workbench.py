"""Installed workbench serves only its declared files on loopback."""

import hashlib
from functools import partial
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread
import unittest

from qualification.civilization_100t_workbench.__main__ import WorkbenchHandler, local_assets


class WorkbenchTests(unittest.TestCase):
    def test_declared_static_files_and_model_identity(self):
        assets = local_assets()
        with HTTPServer(("127.0.0.1", 0), partial(WorkbenchHandler, assets=assets)) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            self.addCleanup(thread.join, 5)
            client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                client.request("GET", "/?lang=fr")
                home = client.getresponse()
                self.assertEqual(home.status, 200)
                self.assertIn("default-src 'none'", home.getheader("Content-Security-Policy"))
                self.assertIn(b'Civilization 100T Workbench', home.read())
                self.assertEqual(assets["/identity.mjs"][0],
                                 f'export const modelSha256 = "{hashlib.sha256(assets["/model.mjs"][0]).hexdigest()}";\n'.encode())
                client.request("GET", "/model.mjs", headers={"Host": "external.example"})
                denied = client.getresponse()
                self.assertEqual(denied.status, 403)
                denied.read()
                client.request("GET", "/../pyproject.toml")
                absent = client.getresponse()
                self.assertEqual(absent.status, 404)
                absent.read()
            finally:
                client.close()
                server.shutdown()
