"""Regressions for optional exact-frame reuse on the real mTLS peer route."""

import multiprocessing
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from unittest import TestCase

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import EXPANDED_TEST_ROUND_BYTES
from qualification.distributed_peer import _Handler
from qualification.peer_tls_fixture import OBSERVER, lab_transport
from qualification.round_pull import COUNTERS, RoundPull, RoundPullHandler
from qualification.sustained_peer import PROGRESS


class RoundPullTransport(TestCase):
    def test_identical_different_missing_and_legacy_frames(self):
        first = {"messages": ["a" * 240_000] * 9}
        second = {"messages": ["b" * 240_000] * 9}
        budget = EXPANDED_TEST_ROUND_BYTES
        raw = canonical(first, max_bytes=budget)
        with TemporaryDirectory() as scratch, socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            transport = lab_transport(Path(scratch) / "transport", {"peer": reservation.getsockname()[1]})
            server = transport.server("peer", reservation, RoundPullHandler)
            server.round_pull_lock = Lock()
            server.round_pull_value = None, None
            server.sealed = {PROGRESS: raw}
            worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
            worker.start()
            try:
                counts = multiprocessing.Array("Q", len(COUNTERS))
                reader = RoundPull(transport.client(OBSERVER).context, budget, True, counts)
                endpoint = transport.endpoints["peer"]
                self.assertEqual(reader.read(endpoint), first)
                self.assertEqual(reader.read(endpoint), first)
                server.sealed[PROGRESS] = canonical(second, max_bytes=budget)
                self.assertEqual(reader.read(endpoint), second)
                server.sealed.clear()
                self.assertIsNone(reader.read(endpoint))

                # A legacy responder supplies the full body, including when the caller has seen it.
                server.RequestHandlerClass = _Handler
                server.sealed[PROGRESS] = raw
                self.assertEqual(reader.read(endpoint), first)
                self.assertEqual(tuple(counts), (5, 3, 1, 1, len(raw) * 3, len(raw)))
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=3)

    def test_mismatched_representation_tag_is_refused(self):
        class WrongTag(RoundPullHandler):
            def send_header(self, keyword, value):
                return super().send_header(keyword, '"' + "0" * 64 + '"' if keyword == "ETag" else value)

        with TemporaryDirectory() as scratch, socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            transport = lab_transport(Path(scratch) / "transport", {"peer": reservation.getsockname()[1]})
            server = transport.server("peer", reservation, WrongTag)
            server.round_pull_lock = Lock()
            server.round_pull_value = None, None
            server.sealed = {PROGRESS: b"{}"}
            worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
            worker.start()
            try:
                counts = multiprocessing.Array("Q", len(COUNTERS))
                reader = RoundPull(transport.client(OBSERVER).context, EXPANDED_TEST_ROUND_BYTES, True, counts)
                self.assertIsNone(reader.read(transport.endpoints["peer"]))
                self.assertEqual(tuple(counts), (1, 0, 0, 1, 2, 0))
                self.assertEqual(len(reader.frames), 0)
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=3)
