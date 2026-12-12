"""Bounded TEST polling, transport compatibility and unmodified dual-family verification."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from qualification.coalesced_live import (
    CoalescedLiveNetwork, CoalescedNode, COUNTERS, DecisionPeer, INTAKE, PollHandler, PROGRESS,
)
from qualification.distributed_peer import _Handler
from qualification.live_admission import LiveNode
from qualification.peer_tls_fixture import OBSERVER, UNLISTED, lab_transport
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


@contextmanager
def pair():
    with TemporaryDirectory() as scratch, socket.socket() as reservation, ThreadPoolExecutor(1) as executor:
        reservation.bind(("127.0.0.1", 0))
        transport = lab_transport(Path(scratch) / "tls", {"peer": reservation.getsockname()[1]})
        server = transport.server("peer", reservation, PollHandler)
        server.sealed = {INTAKE: b"[]", PROGRESS: b'{"number":1}'}
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.025}, daemon=True)
        thread.start()
        try:
            node = object.__new__(CoalescedNode)
            node.server = SimpleNamespace(sealed={INTAKE: b"[]"})
            node._counts = [0] * len(COUNTERS)
            node._views = {}
            node.ledger = SimpleNamespace(height=0)
            node.requests = executor
            node.wire_enrolled = False
            endpoint = transport.endpoints["peer"]
            client = transport.client(OBSERVER)
            node.fetch = lambda name, path: client.fetch(endpoint, path)
            yield node, server, transport
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


def read(node, path):
    return node._fetch_peers(("peer",), path)[0]


def totals(node):
    return dict(zip(COUNTERS, node._counts, strict=True))


class PollTransportTests(TestCase):
    def test_one_authenticated_request_per_view_and_poll_lifetime(self):
        with pair() as (node, server, transport):
            batch = [{"body": {"amount": 1}}]
            server.sealed[INTAKE] = canonical(batch)
            with patch.object(LiveNode, "poll", lambda n: read(n, "/certified/1")):
                node.poll()
            self.assertEqual(node._views, {})
            self.assertIsNone(read(node, "/certified/1"))
            self.assertEqual(read(node, INTAKE), batch)
            self.assertEqual(read(node, PROGRESS), {"number": 1})
            self.assertEqual(totals(node)["ordinary_gets"], 0)
            node.server.sealed[INTAKE] = canonical(batch)
            server.sealed[PROGRESS] = b'{"number":2}'
            with patch.object(LiveNode, "poll", side_effect=RuntimeError("interrupt")):
                with self.assertRaisesRegex(RuntimeError, "interrupt"):
                    node.poll()
            self.assertEqual(node._views, {})
            self.assertIsNone(read(node, "/certified/1"))
            self.assertEqual(read(node, INTAKE), [])
            self.assertEqual(read(node, PROGRESS), {"number": 2})
            self.assertEqual(totals(node)["unchanged_queues"], 1)
            endpoint = transport.endpoints["peer"]
            self.assertIsNone(transport.client(UNLISTED).fetch(endpoint, "/test-poll/1/" + "0" * 64))

    def test_real_legacy_and_oversized_views_use_separate_authenticated_reads(self):
        with pair() as (node, server, _):
            for handler, n in ((_Handler, 1), (PollHandler, 220_000)):
                with self.subTest(handler=handler):
                    server.RequestHandlerClass = handler
                    queue = ["a" * n] * 5
                    progress = {"messages": ["b" * n] * 5}
                    server.sealed = {INTAKE: canonical(queue), PROGRESS: canonical(progress)}
                    self.assertIsNone(read(node, "/certified/1"))
                    self.assertEqual(read(node, INTAKE), queue)
                    self.assertEqual(read(node, PROGRESS), progress)
                    self.assertEqual(node._views, {})
            self.assertEqual(totals(node)["ordinary_gets"], 6)

    def test_malformed_view_and_missing_provider_cannot_reuse_a_previous_poll(self):
        with pair() as (node, server, _):
            server.sealed[INTAKE] = b'[{"a":1}]'
            self.assertIsNone(read(node, "/certified/1"))
            self.assertEqual(read(node, INTAKE), [{"a": 1}])
            with patch.object(LiveNode, "poll", return_value=None):
                node.poll()
            server.sealed[INTAKE] = b'[{"b":2}]'
            original = node.fetch
            node.fetch = lambda name, path: ({"intake": True, "progress": {}} if path.startswith("/test-poll/")
                                             else original(name, path))
            self.assertIsNone(read(node, "/certified/1"))
            self.assertEqual(read(node, INTAKE), [{"b": 2}])
            node.fetch = lambda *_: None
            self.assertIsNone(read(node, "/certified/1"))
            self.assertIsNone(read(node, PROGRESS))
            self.assertIsNone(read(node, INTAKE))


class PollVerificationTests(TestCase):
    def test_decision_keeps_complete_proofs_and_the_application_votes_only(self):
        peer = object.__new__(DecisionPeer)
        peer.round_budget = MAX_BYTES
        peer.server = SimpleNamespace(sealed={})
        peer.rules = SimpleNamespace(anchor={"height": 1})
        peer.decision = {"announcement": {"data": 1}, "prevotes": {"data": 2}, "precommits": {"data": 3}}
        peer.own = {("application", None): {"kind": "application"}, ("prevote", 0): {"kind": "prevote"}}
        peer.publish()
        frame = loads(peer.server.sealed[PROGRESS])
        self.assertEqual(frame["decision"], peer.decision)
        self.assertEqual(frame["messages"], [{"kind": "application"}])
        self.assertIsNone(frame["prevote"])
        self.assertIsNone(frame["announcement"])

    def test_test_only_and_mtls_required_before_any_process_creation(self):
        seats = {f"seat-{i}": {} for i in range(4)}
        for options, asset in (({"tls": False}, "TEST"), ({"governed": False}, "TEST"), ({}, "SOV")):
            genesis = {"native_asset": {"symbol": asset, "decimals": 0},
                       "round_protocol": ledger.SUSTAINED_ROUND_PROFILE,
                       "launch_profile": ledger.PQ_ONLY_LAUNCH_PROFILE, "validators": seats}
            with self.subTest(options=options), self.assertRaises(ledger.LedgerError):
                CoalescedLiveNetwork(None, SimpleNamespace(genesis=genesis), seats, **options)

    def test_cold_reader_refuses_missing_family_wrong_tip_and_replayed_certificate(self):
        from sovereign_compute.batch_campaign import material
        crypto, seats, keys, genesis = material(StandardCrypto())
        genesis["native_asset"] = {"symbol": "TEST", "decimals": 0}
        fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
        tx = fixture.ledger.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 4})
        fixture.include(ledger.envelope(tx, wallet.sign_message(crypto, keys["sponsor-0"], ledger.tx_message(tx))))
        seal = fixture.seals[0]
        reader = StandardNativeLedger(genesis, StandardCrypto())
        with pair() as (node, server, _):
            for fault in (*ledger.PQ_ONLY_ALGORITHMS, "parent", "body"):
                changed = deepcopy(seal)
                block = changed["native_block"]
                if fault == "parent":
                    block["body"]["parent_hash"] = "wrong"
                elif fault == "body":
                    block["body"]["transactions"][0]["body"]["payload"]["amount"] = 5
                else:
                    del block["certificate"][seats[0]][fault]
                server.sealed["/certified/1"] = canonical(changed)
                with self.subTest(fault=fault), self.assertRaises(ledger.LedgerError):
                    verify_certified(reader, read(node, "/certified/1"))
                self.assertEqual(reader.height, 0)
                self.assertEqual(node._views, {})
            server.sealed["/certified/1"] = canonical(seal)
            accepted = verify_certified(reader, read(node, "/certified/1"))
            self.assertEqual(accepted.state["accounts"]["worker-0"]["balance"], 20_004)
            with self.assertRaises(ledger.LedgerError):
                verify_certified(accepted, read(node, "/certified/1"))
            self.assertEqual(accepted.height, 1)
