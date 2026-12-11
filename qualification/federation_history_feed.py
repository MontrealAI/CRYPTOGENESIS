"""Consume public, certified TEST history relayed from authenticated operators."""

from pathlib import Path

from cryptogenesis import native_federation as federation
from cryptogenesis.codec import loads
from cryptogenesis.ledger import LedgerError, _object
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.rotating_federation_history import RotatingFederationHistory


class FederationHistoryFeed:
    """Read one ordered stream of causal dependencies into a keyless index."""

    def __init__(self, directory, receiver, *, receipt_budget):
        self.directory = Path(directory).resolve(strict=True)
        self.history = RotatingFederationHistory(receiver, receipt_budget=receipt_budget)
        self.limit = receiver.round_envelope_budget
        self.position = 0
        self.blocked = False
        for slot in range(self.history.registry["domains"]):
            genesis = loads(read_bounded(self.directory / f"genesis-{slot}.json", self.limit),
                            max_bytes=self.limit)
            # add_source verifies each genesis against the receiving allocation root.
            self.history.add_source(genesis)

    def refresh(self, *, limit=16):
        """Process a bounded prefix. Withhold proofs after a gap or rejected record."""
        for _ in range(limit):
            path = self.directory / f"{self.position + 1:012d}.json"
            try:
                raw = read_bounded(path, self.limit)
            except FileNotFoundError:
                self.blocked = False
                break
            except (OSError, ValueError):
                self.blocked = True
                break
            try:
                entry = _object(loads(raw, max_bytes=self.limit), {"slot", "block"}, "TEST history feed entry")
                if type(entry["slot"]) is not int:
                    raise LedgerError("TEST history feed slot must be an integer")
                self.history.append(entry["slot"], entry["block"])
            except (KeyError, TypeError, ValueError):
                self.blocked = True
                break
            self.position += 1
            self.blocked = False
        return self.position

    def catch_up(self):
        """Prepare authority before opening a durable reader or an operator store."""
        previous = -1
        while self.position != previous:
            previous = self.position
            self.refresh()
