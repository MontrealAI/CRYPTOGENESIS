"""Verify individual records against an independently authenticated native state root."""

from copy import deepcopy

from . import state_pages
from .ledger import LedgerError, _integer, _object


def _section(manifest, section):
    offset = 0
    for name, size, count in state_pages.layout(manifest):
        pages = (count + size - 1) // size
        if section == name:
            return size, count, range(offset, offset + pages)
        offset += pages
    raise LedgerError("invalid state proof section")


def record_proof(ledger, section, key, schema):
    state = ledger.state
    manifest = state_pages.index(state)
    _, _, bounds = _section(manifest, section)
    pages = state_pages.contents(state)
    for position, page in enumerate(pages):
        if position in bounds and any(name == key for name, _ in page):
            return {"schema": schema, "manifest": manifest, "section": section, "position": position,
                    "key": key, "page": page}
    raise LedgerError("record is absent from the current certified state")


def verify_record_proof(proof, trusted_root, section, key, schema):
    """Verify a record against a root obtained from verified finality or a pinned checkpoint."""
    _object(proof, {"schema", "manifest", "section", "position", "key", "page"}, "state record proof")
    if proof["schema"] != schema or (proof["section"], proof["key"]) != (section, key):
        raise LedgerError("unexpected state proof format, section, or identity")
    manifest = _object(proof["manifest"], label="state proof manifest")
    if state_pages.root(manifest) != trusted_root:
        raise LedgerError("State proof does not match the verified state root")
    size, count, positions = _section(manifest, section)
    position = _integer(proof["position"], label="state proof position")
    page = proof["page"]
    if (position not in positions or type(page) is not list
            or len(page) != min(size, count - (position - positions.start) * size)
            or state_pages.page_digest(page) != manifest["pages"][position]):
        raise LedgerError("State proof page differs from its authenticated section")
    previous = ""
    match = None
    for entry in page:
        if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str or entry[0] <= previous:
            raise LedgerError("proof records are not in canonical order")
        previous, value = entry
        if previous == key:
            match = value
    if match is None:
        raise LedgerError("State proof page omits the requested record")
    return deepcopy(match)
