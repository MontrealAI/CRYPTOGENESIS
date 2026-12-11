from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import socket
import ssl
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.peer_tls import Endpoint, _deadline, read_topology
from qualification.distributed_peer import _Handler, get_peer_value
from qualification.peer_tls_fixture import OBSERVER, lab_transport, transport_checks


class PeerTLSTests(unittest.TestCase):
    def test_endpoint_rejects_ambiguous_or_unpinned_configuration(self):
        for address, port, name, pin in (
            ("127.0.0.1\r\n", 443, "peer.test", "1" * 64),
            ("127.0.0.1", True, "peer.test", "1" * 64),
            ("127.0.0.1", 443, "peer.test.", "1" * 64),
            ("127.0.0.1", 443, "peer.test", "1" * 63),
        ):
            with self.subTest(address=address, port=port, name=name, pin=pin), self.assertRaises(ValueError):
                Endpoint(address, port, name, pin)

    def test_mutual_leaf_authentication_and_protocol_floor(self):
        with TemporaryDirectory() as folder, socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            fixture = lab_transport(Path(folder) / "certificates", {"peer": reservation.getsockname()[1]})
            server = fixture.server("peer", reservation, _Handler)
            server.wire = b'[{"identity":"peer"}]'
            server.sealed = {"/certified/1": b'{"height":1}'}
            thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                endpoint = fixture.endpoints["peer"]
                client = fixture.client(OBSERVER)
                self.assertEqual(client.fetch(endpoint, "/messages"), [{"identity": "peer"}])
                self.assertEqual(client.fetch(endpoint, "/certified/1"), {"height": 1})
                self.assertTrue(all(transport_checks(fixture, "peer", get_peer_value).values()))
                self.assertIsNone(client.fetch(endpoint, "/certified/2"))
                with self.assertRaises(ValueError):
                    client.fetch(endpoint, "/messages?ignored=true")

                old = fixture.client(OBSERVER)
                old.context.minimum_version = ssl.TLSVersion.TLSv1_2
                old.context.maximum_version = ssl.TLSVersion.TLSv1_2
                self.assertIsNone(old.fetch(endpoint, "/messages"))

                unauthenticated = fixture.client(OBSERVER)
                unauthenticated.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                unauthenticated.context.load_verify_locations(cafile=fixture.credentials[OBSERVER].ca)
                self.assertIsNone(unauthenticated.fetch(endpoint, "/messages"))
                self.assertEqual(client.fetch(endpoint, "/certified/1"), {"height": 1})
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_tls_client_requires_a_private_leaf_key(self):
        with TemporaryDirectory() as folder:
            fixture = lab_transport(Path(folder) / "certificates", {"peer": 445})
            credentials = fixture.credentials[OBSERVER]
            credentials.key.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "regular private file"):
                credentials.context(server=False)
            with self.assertRaisesRegex(ValueError, "regular private file"):
                replace(credentials, key=credentials.ca).context(server=False)

    def test_topology_is_independently_pinned_to_the_chain_and_separates_roles(self):
        chain = "a" * 96 + ":" + "b" * 96
        entry = {"address": "127.0.0.1", "port": 445, "name": "peer.test", "pin": "1" * 64}
        document = {"format": "cryptogenesis.peer-topology.v1", "chain_id": chain,
                    "peers": {"peer": entry}, "observer_pins": ["2" * 64]}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "topology.json"

            def write():
                source = canonical(document)
                path.write_bytes(source)
                return sha256(source).hexdigest()

            pin = write()
            topology = read_topology(path, pin, chain)
            self.assertEqual(topology.endpoints["peer"], Endpoint(**entry))
            self.assertEqual(topology.allowed_clients(), ("1" * 64, "2" * 64))
            with self.assertRaisesRegex(ValueError, "independent SHA-256"):
                read_topology(path, "0" * 64, chain)
            with self.assertRaisesRegex(ValueError, "trusted chain"):
                read_topology(path, pin, "0" * 96 + ":" + "0" * 96)
            document["peers"]["other"] = {**entry, "port": 446}
            with self.assertRaisesRegex(ValueError, "distinct leaves"):
                read_topology(path, write(), chain)

    def test_deadline_shuts_down_transport_before_protocol_cleanup(self):
        class ManagedSocket(socket.socket):
            protocol_cleared = False

            def shutdown(self, how):
                self.protocol_cleared = True
                super().shutdown(how)

        first, second = socket.socketpair()
        with first, second, ManagedSocket(fileno=first.detach()) as connection:
            with patch("cryptogenesis.peer_tls.Timer") as timer:
                _deadline(connection, 1.0)
                delay, interrupt = timer.call_args.args
                self.assertEqual(delay, 1.0)
                interrupt()
            self.assertFalse(connection.protocol_cleared)
            second.settimeout(1.0)
            self.assertEqual(second.recv(1), b"")

    def test_deadline_covers_the_complete_response(self):
        class DelayedResponse(_Handler):
            def do_GET(self):
                Event().wait(0.18)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", "2")
                self.end_headers()
                Event().wait(0.18)
                self.wfile.write(b"[]")

        with patch("cryptogenesis.peer_tls.CONNECTION_BUDGET", 0.30), TemporaryDirectory() as folder, socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            fixture = lab_transport(Path(folder) / "certificates", {"peer": reserved.getsockname()[1]})
            server = fixture.server("peer", reserved, DelayedResponse)
            thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                self.assertIsNone(fixture.client(OBSERVER).fetch(fixture.endpoints["peer"], "/messages"))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
