"""Measure bounded exact-frame reuse over the existing authenticated TEST transport."""

from collections import OrderedDict
from contextlib import suppress
from functools import partial
from hashlib import sha256
from http.client import HTTPException, HTTPResponse, IncompleteRead
import re
from threading import Lock

from cryptogenesis.codec import loads
from cryptogenesis.ledger import EXPANDED_TEST_PROFILE, LedgerError
from cryptogenesis.peer_tls import _Connection

from .distributed_peer import _Handler, published_read
from .live_admission import LiveNode
from .live_admission_campaign import LiveNetwork
from .sustained_peer import PROGRESS


OPT_IN = "X-Sovereign-Round-Pull"
TAG_PATTERN = re.compile(r'"[0-9a-f]{64}"')
OFFER_LIMIT = 8
CACHE_ENTRIES = 32
CACHE_WIRE_BYTES = 12 * 1024 * 1024
COUNTERS = ("requests", "full_responses", "reused_responses", "unusable_responses",
            "body_bytes", "reused_body_bytes")


def frame_tag(wire):
    return '"' + sha256(wire).hexdigest() + '"'


class RoundPullHandler(_Handler):
    def do_GET(self):
        if self.path != PROGRESS or self.headers.get_all(OPT_IN) != ["1"]:
            return super().do_GET()
        wire = published_read(self.server, self.path)
        if wire is None:
            return super().do_GET()

        with self.server.round_pull_lock:
            previous, tag = self.server.round_pull_value
            if wire != previous:
                tag = frame_tag(wire)
                self.server.round_pull_value = wire, tag

        offers = self.headers.get_all("If-None-Match", [])
        match = False
        if len(offers) == 1 and len(offers[0]) <= 68 * OFFER_LIMIT:
            offered = tuple(part.strip() for part in offers[0].split(","))
            match = len(offered) <= OFFER_LIMIT and all(TAG_PATTERN.fullmatch(part) for part in offered) and tag in offered
        with suppress(BrokenPipeError, ConnectionResetError, TimeoutError):
            self.send_response(304 if match else 200)
            self.send_header("ETag", tag)
            self.send_header("Content-Type", "application/json")
            if not match:
                self.send_header("Content-Length", str(len(wire)))
            self.end_headers()
            if not match:
                self.wfile.write(wire)


class RoundPull:
    """Cache transport representations only. All accepted frames reach the usual verifier."""

    def __init__(self, context, maximum, conditional, counters):
        self.context = context
        self.maximum = maximum
        self.conditional = conditional
        self.counters = counters
        self.lock = Lock()
        self.frames = OrderedDict()
        self.size = 0

    def _store(self, tag, frame, size):
        # Call with the cache lock. A shared object is retained once per exact wire representation.
        if size > CACHE_WIRE_BYTES:
            return
        if tag in self.frames:
            self.frames.move_to_end(tag)
            return
        while len(self.frames) >= CACHE_ENTRIES or self.size + size > CACHE_WIRE_BYTES:
            _, (_, released) = self.frames.popitem(last=False)
            self.size -= released
        self.frames[tag] = frame, size
        self.size += size

    def _count(self, *, full=0, reused=0, bad=0, body=0, saved=0):
        with self.counters.get_lock():
            for i, value in enumerate((1, full, reused, bad, body, saved)):
                self.counters[i] += value

    def read(self, endpoint):
        headers = {"Accept": "application/json"}
        with self.lock:
            offers = tuple(reversed(self.frames))[:OFFER_LIMIT] if self.conditional else ()
        if self.conditional:
            headers[OPT_IN] = "1"
            if offers:
                headers["If-None-Match"] = ", ".join(offers)
        connection = _Connection(endpoint, self.context)
        received = 0
        try:
            connection.request("GET", PROGRESS, headers=headers)
            with HTTPResponse(connection.sock, method="GET") as response:
                response.begin()
                tags = response.headers.get_all("ETag", [])
                tag = tags[0] if len(tags) == 1 and TAG_PATTERN.fullmatch(tags[0]) else None
                if response.status == 304:
                    with self.lock:
                        retained = self.frames.get(tag) if tag in offers else None
                        if retained is not None:
                            self.frames.move_to_end(tag)
                    if not response.chunked and retained is not None:
                        frame, size = retained
                        self._count(reused=1, saved=size)
                        return frame
                elif (response.status == 200 and not response.chunked
                      and response.getheader("Content-Type") == "application/json"):
                    lengths = response.headers.get_all("Content-Length", [])
                    if len(lengths) == 1 and re.fullmatch(r"[0-9]{1,8}", lengths[0]):
                        size = int(lengths[0])
                        if 1 <= size <= self.maximum:
                            wire = response.read(size)
                            received = len(wire)
                            if received == size and (not tags or tag == frame_tag(wire)):
                                frame = loads(wire, max_bytes=self.maximum)
                                if self.conditional and tag is not None and type(frame) is dict:
                                    with self.lock:
                                        self._store(tag, frame, size)
                                self._count(full=1, body=received)
                                return frame
        except IncompleteRead as exc:
            received = len(exc.partial)
        except (OSError, HTTPException, ValueError):
            pass
        finally:
            connection.finish()
        self._count(bad=1, body=received)
        return None


class RoundPullNode(LiveNode):
    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, counts, conditional, **options):
        if genesis.get("validator_capacity") != EXPANDED_TEST_PROFILE:
            raise LedgerError("round pull campaign requires the expanded TEST genesis")
        self.round_counts, self.conditional = counts[identity], conditional
        server.round_pull_lock = Lock()
        server.round_pull_value = None, None
        server.RequestHandlerClass = RoundPullHandler
        super().__init__(identity, root, genesis, crypto, server, endpoints, **options)

    def enable_framed(self, server, client, endpoints):
        super().enable_framed(server, client, endpoints)
        self.round_pull = RoundPull(client.context, self.ledger.round_envelope_budget,
                                    self.conditional, self.round_counts)
        self.round_endpoints = endpoints

    def _fetch_peers(self, identities, path):
        if path == PROGRESS:
            return self.requests.map(lambda name: self.round_pull.read(self.round_endpoints[name]), identities)
        return super()._fetch_peers(identities, path)


class RoundPullNetwork(LiveNetwork):
    def __init__(self, root, ledger, wallets, *, conditional):
        super().__init__(root, ledger, wallets, tls=True)
        self.counts = {identity: self.context.Array("Q", len(COUNTERS)) for identity in wallets}
        self.peer_type = partial(RoundPullNode, counts=self.counts, conditional=conditional)

    def measurements(self):
        return {name: sum(counts[i] for counts in self.counts.values()) for i, name in enumerate(COUNTERS)}
