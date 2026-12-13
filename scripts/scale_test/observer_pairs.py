"""Single-install TEST optimization of public proof packing, never verification."""
from contextlib import contextmanager
from contextvars import ContextVar
from unittest.mock import patch

from qualification import proof_components as parts

_current = ContextVar("observer_pairs", default=None)


@contextmanager
def packet():
    """At most one native page of decoded pairs. Overflow uses the normal codec."""
    rows = {}
    token = _current.set(rows)
    try:
        yield
    finally:
        rows.clear()
        _current.reset(token)


@contextmanager
def installed():
    """Only in the combined disposable launcher's process family."""
    native = parts.pairs_to_bytes
    suites = tuple(parts.SUITES)

    def encode(values):
        rows = _current.get()
        if (rows is None or type(values) is not dict or len(values) != len(suites)
                or not all(type(k) is str for k in values) or values.keys() != set(suites)
                or not all(type(v) is str for v in values.values())):
            return native(values)
        # Complete immutable values in native suite order. No identity, tip,
        # truncated key or cryptographic verdict is shared or remembered.
        key = tuple(values[k] for k in suites)
        if key in rows:
            return rows[key]
        raw = native(dict(zip(suites, key, strict=True)))
        if len(rows) < parts.PAGE_PAIRS:
            rows[key] = raw
        return raw

    with patch.object(parts, "pairs_to_bytes", encode):
        yield


def observer(base, store):
    class Observer(base):
        def _install(self, seal, source, *, durable=False, advanced=None):
            if (source != "peer-sync" or durable or advanced is None or self.active
                    or not self.ledger.committee_test or self.federation_feed is not None
                    or self.external_signing or not self.disk_history or self.base_height
                    or self.public_proof_reservation is None or not isinstance(self.store, store)
                    or self.store._pinned_validator is not None
                    or self.identity in advanced._state["validators"]):
                return super()._install(seal, source, durable=durable, advanced=advanced)
            with packet():
                return super()._install(seal, source, durable=durable, advanced=advanced)
    return Observer
