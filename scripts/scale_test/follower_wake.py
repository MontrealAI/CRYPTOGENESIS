"""Unarmed TEST follower discovery experiment. Hints carry no proof or authority."""
from mmap import mmap


class Wake:
    """Create once in the fork launcher before the first disposable worker.

    An observation can tear, be stale, or be absent. Only equality can
    postpone a request. There is no reliance on monotonic publication.
    """
    def __init__(self):
        self.slot = mmap(-1, 8)
        self.last = None
        self.skips = 0

    def publish(self, height):
        self.slot[:] = height.to_bytes(8, "big")

    def due(self, height):
        # Each worker owns private copy-on-write counters. Always contact
        # peers on first use, new height, zero or any discrepant hint.
        seen = int.from_bytes(self.slot[:], "big")
        if height and seen == height == self.last and self.skips < 3:
            self.skips += 1
            return False
        self.last, self.skips = height, 0
        return True


def candidate(base, wake):
    """For a local, bounded-sync TEST operator in a single fork family only."""
    class Hinted(base):
        def _after_install(self):
            super()._after_install()
            if self.ledger.committee_test and self.federation_feed is None:
                wake.publish(self.ledger.height)

        def _fetch_peers(self, identities, path):
            if (self.bounded_follower_sync and self.adaptive_poll and self.ledger.committee_test
                    and self.federation_feed is None and self.peer is None and not self.active
                    and self.shared_page_cache is not None and self.public_proof_reservation is not None
                    and path == f"/certified/{self.ledger.height + 1}" and not wake.due(self.ledger.height)):
                return iter(())
            return super()._fetch_peers(identities, path)
    return Hinted
