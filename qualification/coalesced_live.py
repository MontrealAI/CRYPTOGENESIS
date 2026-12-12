"""Opt-in sustained TEST transport. All received objects use the ordinary verifier.

A single authenticated GET per neighbor normally replaces three TLS connections
per poll. A certificate takes precedence over intake and round progress. Views
expire before the next poll, even on an early return or an exception.
"""

from contextlib import suppress
from functools import partial
from hashlib import sha256
import re

from cryptogenesis.codec import MAX_BYTES
from cryptogenesis.ledger import LedgerError, PQ_ONLY_LAUNCH_PROFILE, SUSTAINED_ROUND_PROFILE

from .distributed_peer import _Handler, published_read
from .live_admission import LiveNode
from .live_admission_campaign import LiveNetwork
from .sustained_peer import PROGRESS, SustainedPeer


INTAKE = "/transfer-intake"
POLL = re.compile(r"/test-poll/([1-9][0-9]{0,18})/([0-9a-f]{64})")
COUNTERS = ("polls", "combined_gets", "combined_views", "combined_certificates",
            "ordinary_gets", "unchanged_queues")


def _reply(server, height, known):
    seal = published_read(server, "/certified/" + height)
    if seal is not None:
        wire = b'{"seal":' + seal + b'}'
    else:
        # Published values are immutable canonical bytes. Queue equality is
        # only a bandwidth hint. No authority or finality follows from a tag.
        queue = published_read(server, INTAKE) or b"[]"
        progress = published_read(server, PROGRESS) or b"null"
        if sha256(queue).hexdigest() == known:
            queue = b"null"
        wire = b'{"intake":' + queue + b',"progress":' + progress + b'}'
    # Preserve the standard TLS client budget. The ordinary routes can
    # deliver both legal frames separately if their sum is too large.
    return wire if len(wire) <= MAX_BYTES else None


class PollHandler(_Handler):
    def do_GET(self):
        match = POLL.fullmatch(self.path)
        if not match:
            return super().do_GET()
        data = _reply(self.server, *match.groups())
        with suppress(BrokenPipeError, ConnectionResetError, TimeoutError):
            self.send_response(200 if data is not None else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data) if data is not None else 0))
            self.end_headers()
            if data is not None:
                self.wfile.write(data)


class DecisionPeer(SustainedPeer):
    def publish(self):
        if self.decision is None:
            return super().publish()
        # Use the existing expanded-roster frame shape. The persisted
        # decision already contains the signed announcement and phase
        # proofs. Application votes remain separate and mandatory.
        self._publish_frame({
            "anchor": self.rules.anchor, "timeout": [], "announcement": None, "prevote": None,
            "prior": None, "decision": self.decision,
            "messages": [packet for packet in self.own.values() if packet["kind"] == "application"],
        })


class CoalescedNode(LiveNode):
    sustained_peer_type = DecisionPeer

    def __init__(self, identity, *args, counts, **kwargs):
        self._counts = counts[identity]
        self._views = {}
        super().__init__(identity, *args, **kwargs)

    def poll(self):
        self._counts[0] += 1
        try:
            return super().poll()
        finally:
            self._views.clear()

    def _fetch_peers(self, identities, path):
        names = tuple(identities)
        values = {}
        if path == f"/certified/{self.ledger.height + 1}":
            tag = sha256(self.server.sealed[INTAKE]).hexdigest()
            request = f"/test-poll/{self.ledger.height + 1}/{tag}"
            self._counts[1] += len(names)
            replies = super()._fetch_peers(names, request)
            for name, reply in zip(names, replies, strict=True):
                if type(reply) is not dict:
                    continue
                if reply.keys() == {"seal"} and type(reply["seal"]) is dict:
                    values[name] = reply["seal"]
                    self._counts[3] += 1
                elif (reply.keys() == {"intake", "progress"}
                      and (reply["intake"] is None or type(reply["intake"]) is list)
                      and (reply["progress"] is None or type(reply["progress"]) is dict)):
                    self._counts[2] += 1
                    # The same local pending entries have already gone through
                    # the normal signed intake. Do not re-admit them here.
                    if reply["intake"] is None:
                        self._counts[5] += 1
                    self._views[name] = {INTAKE: reply["intake"] or [], PROGRESS: reply["progress"]}
                    values[name] = None
        elif path in (INTAKE, PROGRESS):
            values = {name: self._views[name][path] for name in names if name in self._views}
        missing = tuple(name for name in names if name not in values)
        if missing:
            # Compatibility with legacy, malformed or unavailable combined
            # responses. Never substitute a previous poll on a read failure.
            self._counts[4] += len(missing)
            values.update(zip(missing, super()._fetch_peers(missing, path), strict=True))
        return [values[name] for name in names]


class CoalescedLiveNetwork(LiveNetwork):
    """Four-role, valueless TEST experiment using the pinned mTLS client."""

    handler = PollHandler

    def __init__(self, root, ledger, wallets, *, tls=True, governed=True):
        genesis = ledger.genesis
        if (tls is not True or governed is not True or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
                or genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE
                or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
                or len(wallets) != 4 or set(wallets) != set(genesis["validators"])
                or {"evolution_registry", "financial_authority", "validator_capacity"}.intersection(genesis)):
            raise LedgerError("coalesced reads require the four-role sustained dual-PQ TEST mTLS profile")
        super().__init__(root, ledger, wallets, tls=tls, governed=governed)
        self.counts = {name: self.context.Array("Q", len(COUNTERS)) for name in wallets}
        self.peer_type = partial(CoalescedNode, counts=self.counts)

    def measurements(self):
        return {name: sum(items[i] for items in self.counts.values()) for i, name in enumerate(COUNTERS)}
