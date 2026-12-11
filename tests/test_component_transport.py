"""Exercise the component transport with actual pinned TLS connections."""

from base64 import b64encode
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from socket import socket
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.research_storage import sha256
from qualification import proof_components as proofs
from qualification.component_topology import read_component_topology
from qualification.component_transport import (POLL_HEADER, ComponentHandler, ComponentPull, PageCache,
                                               decode_inventory, decode_poll, encode_inventory, encode_poll, tag_for)
from qualification.peer_tls_fixture import OBSERVER, UNLISTED, lab_transport
from qualification.remote_component_consensus import (
    DISCOVERY_PER_POLL, RemoteComponentNetwork, RemoteComponentNode, discovery_window,
)


class ComponentTransportTests(TestCase):
    def test_inventory_carries_only_the_three_bounded_content_identities(self):
        raw = encode_inventory((b"seal", b"", b"progress"))
        self.assertEqual(decode_inventory(raw, 9),
                         {"/proof-seal/9": tag_for(b"seal"), "/proof-progress": tag_for(b"progress")})
        for invalid in (raw[:-1], raw + b"!", b"\x00" + raw[1:], b"\xff" + raw[1:]):
            with self.subTest(invalid=invalid), self.assertRaises(LedgerError):
                decode_inventory(invalid, 9)

    def test_idle_backoff_keeps_active_and_catching_up_peers_responsive(self):
        peer = SimpleNamespace(adaptive_poll=True, peer=None, advanced_in_poll=False, idle_poll=0.64)
        interval = RemoteComponentNode.wait_interval
        self.assertEqual(interval(peer), 0.64)
        peer.advanced_in_poll = True
        self.assertEqual(interval(peer), 0.04)
        peer.advanced_in_poll = False
        peer.peer = object()
        self.assertEqual(interval(peer), 0.04)
        peer.peer = None
        peer.adaptive_poll = False
        self.assertEqual(interval(peer), 0.04)

    def test_certificate_discovery_visits_a_bounded_window_and_reuses_its_cursor(self):
        routes = {f"v{number}": number for number in range(100)}
        peer = SimpleNamespace(inbound=SimpleNamespace(seen={}, discovery=lambda *args, **kwargs: (None, None),
                                                       packet=lambda *args, **kwargs: None),
                               ledger=SimpleNamespace(_state={}), peer=None, active=False,
                               _proof_scope=lambda: {"height": 5}, remote_endpoints=routes,
                               _inbound_context=None, discovery_offsets={}, initial_discovery_offset=2,
                               coalesced_poll=False, inventory_poll=False, requests=SimpleNamespace(map=map))
        peer.committee_transport = None
        peer._discovery_roles = lambda identities, route: RemoteComponentNode._discovery_roles(peer, identities, route)
        visits = []

        def read_batch(reader, group):
            visits.extend(group)
            return map(reader, group)

        peer.requests.map = read_batch
        for height in (5, 6):
            peer._proof_scope = lambda: {"height": height}
            self.assertEqual(list(RemoteComponentNode._fetch_peers(peer, tuple(routes), f"/certified/{height}")), [])
        self.assertEqual(visits, list(range(2, 2 + 2 * DISCOVERY_PER_POLL)))
        self.assertEqual(set(peer.discovery_offsets), {"/certified"})

    def test_certificate_discovery_prioritizes_committee_and_continues_to_replicas(self):
        endpoints = {f"v{number:02}": number for number in range(100)}
        roster = {f"v{number:02}": {} for number in range(90, 96)}
        peer = SimpleNamespace(committee_transport=object(), ledger=SimpleNamespace(_state={"validators": roster}),
                               identity="v90", remote_endpoints=endpoints, discovery_offsets={},
                               initial_discovery_offset=0)
        discover = RemoteComponentNode._discovery_roles
        first = discover(peer, tuple(endpoints), "/certified")
        second = discover(peer, tuple(endpoints), "/certified")
        self.assertEqual(first, ("v91", "v92", "v93", "v94", "v00", "v01", "v02", "v03"))
        self.assertIn("v95", second)
        self.assertEqual(second[-4:], ("v04", "v05", "v06", "v07"))

    def test_poll_frame_must_cover_exactly_three_bounded_parts(self):
        expected = {"/proof-seal/9": b"seal", "/proof-progress": b"progress"}
        raw = encode_poll((b"seal", b"", b"progress"))
        self.assertEqual(decode_poll(raw, 9), expected)
        for altered in (raw[:3], raw[:-1], raw + b"!", POLL_HEADER.pack(MAX_BYTES + 1, 0, 0)):
            with self.subTest(altered=altered), self.assertRaises(LedgerError):
                decode_poll(altered, 9)

    def test_peer_that_never_handshakes_expires_as_unavailable(self):
        with TemporaryDirectory() as folder, socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            root = Path(folder)
            fixture = lab_transport(root / "tls", {"silent": listener.getsockname()[1]})
            client = ComponentPull(fixture.client(OBSERVER), PageCache(root / "pages"))
            with patch("qualification.component_transport.CONNECTION_BUDGET", 0.05):
                self.assertIsNone(client.packet(fixture.endpoints["silent"], {"height": 1}, "seal"))

    def test_discovery_window_covers_a_49_role_roster(self):
        endpoints, cursor, visited = tuple(range(49)), 19, set()
        for _ in range(7):
            peers, cursor = discovery_window(endpoints, cursor)
            self.assertEqual(len(peers), DISCOVERY_PER_POLL)
            self.assertEqual(len(set(peers)), len(peers))
            visited.update(peers)
        self.assertEqual(visited, set(endpoints))
        self.assertEqual(discovery_window((), cursor), ((), cursor))
        self.assertEqual(set(discovery_window(endpoints[:3], cursor)[0]), {0, 1, 2})

    def test_restart_fallback_and_authentication(self):
        scope = {"chain_id": "exact-test", "height": 9, "parent": "p", "epoch": 0, "roster": "r"}
        values = {"votes": [
            {name: b64encode(bytes([index]) * size).decode()
             for name, size in zip(proofs.SUITES, proofs.WIDTHS, strict=True)}
            for index in range(18)
        ]}
        packet = proofs.prepare(values, "seal", scope)
        first, missing = packet.pages
        primary_page_ready = False
        with TemporaryDirectory() as folder, ExitStack() as resources:
            root = Path(folder)
            listeners = {}
            for name in ("primary", "replica"):
                listener = resources.enter_context(socket())
                listener.bind(("127.0.0.1", 0))
                listeners[name] = listener
            fixture = lab_transport(root / "tls", {name: listener.getsockname()[1]
                                                   for name, listener in listeners.items()})

            def serve(name, listener):
                server = fixture.server(name, listener, ComponentHandler)
                resources.callback(server.server_close)

                def read(path, page, seal):
                    if path == "/transfer-intake":
                        return b"[]"
                    if seal is not None and int(seal[1]) == scope["height"]:
                        return canonical(packet.manifest)
                    if page is not None:
                        identity = page[1]
                        raw = packet.pages.get(identity)
                        if identity == missing and name == "primary" and not primary_page_ready:
                            return b"\0" * len(raw)
                        return raw
                    return None

                server.component_read = read
                server.component_poll = True
                server.component_inventory = True
                worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": .05})
                worker.start()
                resources.callback(worker.join, 3)
                resources.callback(server.shutdown)
                return server

            primary = serve("primary", listeners["primary"])
            serve("replica", listeners["replica"])
            endpoint, replica = (fixture.endpoints[name] for name in ("primary", "replica"))
            legitimate = fixture.client(OBSERVER)
            cache = root / "downloaded"
            first_read = ComponentPull(legitimate, PageCache(cache))
            with self.assertRaisesRegex(LedgerError, "incomplete"):
                first_read.packet(endpoint, scope, "seal")
            self.assertTrue((cache / (first + ".bin")).is_file())
            self.assertFalse((cache / (missing + ".bin")).exists())
            self.assertEqual(first_read.metrics["requests"], 3)

            resumed = ComponentPull(legitimate, PageCache(cache))
            self.assertEqual(resumed.packet(endpoint, scope, "seal", alternate=replica), values)
            self.assertEqual(resumed.metrics["requests"], 3)
            self.assertEqual(resumed.metrics["cache_hits"], 1)
            with self.assertRaisesRegex(LedgerError, "different profile"):
                resumed.packet(endpoint, {**scope, "chain_id": "other"}, "seal")
            unlisted = ComponentPull(fixture.client(UNLISTED), PageCache(root / "unlisted"))
            self.assertIsNone(unlisted.packet(endpoint, scope, "seal"))
            self.assertIsNone(resumed.packet(replace(replica, pin="0" * 64), scope, "seal"))
            view_reader = ComponentPull(legitimate, PageCache(cache))
            path = "/proof-seal/9"
            view = view_reader.poll_view(endpoint, scope["height"])
            self.assertEqual(view, {path: canonical(packet.manifest), "/transfer-intake": b"[]"})
            reading = view_reader.view_reading(endpoint, path, view)
            self.assertEqual(view_reader.packet(endpoint, scope, "seal", reading=reading), values)
            self.assertEqual(view_reader.metrics["requests"], 1)
            self.assertEqual(view_reader.queue(endpoint, view_reader.view_reading(endpoint, "/transfer-intake", view)), [])
            self.assertEqual(view_reader.poll_view(endpoint, scope["height"]), {path: canonical(packet.manifest)})
            inbox = ComponentPull(legitimate, PageCache(root / "inventory-cache"))
            view = inbox.inventory(endpoint, scope["height"])
            self.assertEqual(view, {path: tag_for(canonical(packet.manifest)), "/transfer-intake": tag_for(b"[]")})
            self.assertIsNone(unlisted.inventory(endpoint, scope["height"]))
            self.assertEqual(inbox.read_announced(endpoint, "/transfer-intake", tag_for(b"[0]")), (None, None))
            read = inbox.read_announced(endpoint, "/transfer-intake", view["/transfer-intake"])
            self.assertEqual(inbox.queue(endpoint, read), [])
            inbox.remember_announced("/transfer-intake", read[1])
            self.assertEqual(inbox.read_announced(replica, "/transfer-intake", read[1]), (None, None))
            self.assertEqual(inbox.metrics["inventory_duplicates"], 1)
            self.assertIsNone(unlisted.poll_view(endpoint, scope["height"]))
            self.assertIsNone(view_reader.poll_view(replace(endpoint, pin="0" * 64), scope["height"]))
            primary.component_poll = False
            self.assertIsNone(view_reader.poll_view(endpoint, scope["height"]))

            with ThreadPoolExecutor(max_workers=2) as requests, patch.object(proofs, "anchor", return_value=scope):
                mixed = SimpleNamespace(inbound=ComponentPull(legitimate, PageCache(root / "mixed")),
                                        ledger=SimpleNamespace(_state={}), peer=None, active=True,
                                        _proof_scope=lambda: scope,
                                        remote_endpoints=fixture.endpoints, _inbound_context=None,
                                        discovery_offsets={}, initial_discovery_offset=0, coalesced_poll=True,
                                        poll_views={}, requests=requests, committee_transport=None, inventory_poll=False)
                mixed._discovery_roles = lambda identities, route: RemoteComponentNode._discovery_roles(
                    mixed, identities, route)
                fetch = RemoteComponentNode._fetch_peers
                self.assertEqual(list(fetch(mixed, ("primary", "replica"), "/transfer-intake")), [[], []])
                self.assertEqual(mixed.inbound.metrics["bundled_polls"], 2)
                self.assertEqual(mixed.inbound.metrics["requests"], 3)
                self.assertEqual(list(fetch(mixed, ("primary", "replica"), "/transfer-intake")), [])
                self.assertEqual(mixed.inbound.metrics["bundled_polls"], 2)
                self.assertEqual(mixed.inbound.metrics["requests"], 4)
                mixed.active = False
                self.assertEqual(list(fetch(mixed, ("primary", "replica"), "/transfer-intake")), [])
                self.assertEqual(mixed.inbound.metrics["bundled_polls"], 2)

            observer_packet = proofs.prepare({"seal": values}, "seal", scope)
            self.assertEqual(observer_packet.pages, packet.pages)
            packet = observer_packet
            network = SimpleNamespace(transport=fixture, ledger=None, observer_incomplete_proofs=0,
                                      observer=ComponentPull(legitimate, PageCache(root / "observer")))
            with patch.object(proofs, "anchor", return_value=scope):
                self.assertIsNone(RemoteComponentNetwork.fetch(network, "primary", "/certified/9"))
                self.assertEqual(network.observer_incomplete_proofs, 1)
                primary_page_ready = True
                self.assertEqual(RemoteComponentNetwork.fetch(network, "primary", "/certified/9"), values)
                self.assertEqual(network.observer.metrics["cache_hits"], 1)
            with patch.object(proofs, "anchor", return_value={**scope, "chain_id": "other"}):
                with self.assertRaisesRegex(LedgerError, "different profile"):
                    RemoteComponentNetwork.fetch(network, "primary", "/certified/9")

            primary.shutdown()
            primary.server_close()
            packet = proofs.prepare(values, "seal", scope)
            repeated = ComponentPull(legitimate, PageCache(cache))
            self.assertEqual(repeated.packet(replica, scope, "seal"), values)
            self.assertEqual(repeated.metrics["requests"], 1)
            self.assertEqual(repeated.metrics["cache_hits"], 2)
            self.assertEqual(repeated.metrics["body_bytes"], len(canonical(packet.manifest)))

    def test_49_role_topology_uses_separate_version_and_exact_genesis(self):
        chain = "a" * 96 + ":" + "b" * 96
        peers = {f"seat-{n:02}": {"address": "127.0.0.1", "port": 7000 + n,
                                 "name": f"seat-{n:02}.test", "pin": f"{n + 1:064x}"}
                 for n in range(49)}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "topology"
            raw = canonical({"format": "cryptogenesis.component-test-topology.v1",
                             "chain_id": chain, "peers": peers, "observer_pins": ["f" * 64]})
            path.write_bytes(raw)
            self.assertEqual(len(read_component_topology(path, sha256(raw), chain).endpoints), 49)
            with self.assertRaisesRegex(ValueError, "trusted chain"):
                read_topology(path, sha256(raw), chain)
            with self.assertRaisesRegex(ValueError, "independent SHA-256"):
                read_component_topology(path, "0" * 64, chain)
