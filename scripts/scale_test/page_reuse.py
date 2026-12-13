"""Private, disposable TEST reader. Exact public page bytes only, no shared verdicts."""
from collections import OrderedDict
from contextlib import contextmanager
from hashlib import sha384, sha3_384
from unittest.mock import patch

from cryptogenesis import codec, state_pages


class Pages:
    def __init__(self, memo_bytes, *, audit=False):
        if type(memo_bytes) is not int or memo_bytes < 0:
            raise ValueError("invalid memo allowance")
        self.limit = memo_bytes
        self.audit = audit
        self.original = state_pages.page_digest
        self.entries = OrderedDict()
        self.size = self.peak = self.hits = self.calls = self.evictions = 0

    def __call__(self, page):
        # Always validate and canonicalize again, even on a hit. Both digest
        # functions use the installed account page domain, never a height.
        raw = codec.canonical(page)
        self.calls += 1
        value = self.entries.get(raw)
        if value is None:
            message = b"CRYPTOGENESIS/digest/v1\x00ledger-account-page\x00" + raw
            value = sha384(message).hexdigest() + ":" + sha3_384(message).hexdigest()
            cost = len(raw) + len(value)
            if cost <= self.limit:
                while self.size + cost > self.limit:
                    k, v = self.entries.popitem(last=False)
                    self.size -= len(k) + len(v)
                    self.evictions += 1
                self.entries[raw] = value
                self.size += cost
                self.peak = max(self.peak, self.size)
        else:
            self.hits += 1
            self.entries.move_to_end(raw)
        if self.audit and value != self.original(page):
            raise ValueError("different native page commitment")
        return value

    @contextmanager
    def use(self):
        if state_pages.page_digest is not self.original:
            raise ValueError("unexpected page implementation")
        with patch.object(state_pages, "page_digest", self):
            yield
