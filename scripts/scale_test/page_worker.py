"""Exact-byte page memo for an unarmed TEST fork, per node, poll thread only."""
from contextlib import contextmanager
from threading import local
from unittest.mock import patch

from page_reuse import Pages, codec, state_pages


@contextmanager
def candidate(base, *, duties=None):
    slot = local()
    original = state_pages.page_digest

    def dispatch(page):
        memo = getattr(slot, "pages", None)
        return original(page) if memo is None else memo(page)

    class LocalPages(base):
        @contextmanager
        def _using_pages(self):
            if not hasattr(self, "_test_pages"):
                self._test_pages = Pages(codec.MAX_BYTES)
                self._test_pages.original = original
            if getattr(slot, "pages", None) is not None:
                raise ValueError("nested worker page context")
            slot.pages = self._test_pages
            try:
                yield
            finally:
                del slot.pages

        def _open_store(self, genesis, crypto):
            if (genesis.get("native_asset",{}).get("symbol") != "TEST" or "financial_authority" in genesis
                    or self.base_height or not self.disk_history or self.federation_feed is not None
                    or not self.public_proof_reservation):
                return super()._open_store(genesis, crypto)
            if duties is None:  # historical keyless opening experiment only
                with self._using_pages():
                    return super()._open_store(genesis, crypto)
            store = super()._open_store(genesis, crypto)
            self._test_page_eligible = True
            return store

        def poll(self):
            if duties is not None:
                if (not getattr(self, "_test_page_eligible", False)
                        or not duties["first"] <= self.ledger.height + 1 <= duties["last"]):
                    return super().poll()
            elif not hasattr(self, "_test_pages"):
                return super().poll()
            if (self.active or self.peer is not None or not self.ledger.committee_test
                    or self.federation_feed is not None):
                return super().poll()
            with self._using_pages():
                return super().poll()

    with patch.object(state_pages, "page_digest", dispatch):
        yield LocalPages
