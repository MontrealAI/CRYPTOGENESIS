"""Inactive Linux TEST view of the outbox. Use under the native desktop lock."""
from copy import copy

from cryptogenesis.wallet_app import WalletApplication
from guard import ReviewWallet, _network_directory, require


class Snapshot:
    """Single overview only. Never glob names or expose a partial inventory."""

    def __init__(self, local, records):
        self.records = records
        self.local = local
        self.incomplete = False
        self.interrupted = []
        self.imported = []

    def accounts(self, chain):
        try:
            if _network_directory(self.local, chain) is None:
                return {}
        except (ValueError, OSError):
            self.incomplete = True
            return {}
        return self.local.accounts(chain)

    def pending(self, chain):
        if self.incomplete:
            return []
        try:
            rows = self.records(chain)
        except (ValueError, OSError, TypeError, KeyError):
            self.incomplete = True
            return []
        self.interrupted = sorted(i for i, row in rows.items() if row.location in ("linked", "staged"))
        self.imported = sorted(i for i, row in rows.items() if row.location == "imported")
        return sorted(rows)


class DesktopReview(ReviewWallet):
    def overview(self, data):
        # Give only the overview an isolated local view. The native writer and
        # all other methods retain their original storage and checks.
        with self._lock():
            view = copy(self)
            view.local = snap = Snapshot(self.local, self.records)
            report = WalletApplication.overview(view, data)
            report["outbox_review"] = {"incomplete": snap.incomplete, "interrupted": snap.interrupted}
            if snap.imported:
                report["outbox_review"]["imported"] = snap.imported
            return report

    def verify(self, data):
        with self._lock():
            reply = super().verify(data)
            reply["removable"] = False
            if reply["certificate"] is not None:
                chain = reply["certificate"]["chain_id"]
                try:
                    # A retained certificate remains viewable at expiry. Removal
                    # still needs the current network and a fresh verified head.
                    if self.history.ledger().chain_id != chain:
                        return reply
                    row = self.records(chain).get(data["id"])
                except (ValueError, OSError, TypeError, KeyError):
                    # A history result is still useful during offline inspection.
                    return reply
                reply["removable"] = row is not None and row.location in ("pending", "imported")
            return reply

    def forget(self, data):
        # A stale tab cannot authorize removal with the old ID-only route.
        require(type(data) is dict and set(data) == {"id", "chain_id"})
        require(data["chain_id"] == self.history.ledger().chain_id)
        return super().forget({"id": data["id"]})
