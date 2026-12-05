"""Verify bounded account batches from a native snapshot at a separately trusted root."""

from copy import deepcopy
from itertools import groupby

from . import codec, native_accounts, state_pages
from .ledger import LedgerError, _identifier, _object


MAX_SNAPSHOT_ACCOUNT_REQUESTS = 128
MAX_SNAPSHOT_ACCOUNT_WITNESSES = 1024
MAX_SNAPSHOT_ACCOUNT_WITNESS_BYTES = 16 * 1024 * 1024


def _encode_snapshot_accounts(keys, records):
    sizes = {}
    ordered = []
    size = 2
    for key in keys:
        pair = [key, records[key]]
        if key not in sizes:
            sizes[key] = len(codec.canonical(pair))
        size += bool(ordered) + sizes[key]
        if size > codec.MAX_BYTES:
            raise LedgerError("verified account response exceeds the protocol byte limit")
        ordered.append(pair)
    return codec.canonical(ordered)


def verify_snapshot_accounts(manifest, trusted_root, keys, fetch):
    """Verify an ordered account batch using a radix snapshot and a trusted root.

    ``fetch(commitment, maximum_bytes)`` reads one witness as bounded JSON bytes.
    Return a canonical JSON array of account name and record pairs. Keep repeated
    requests in their original positions. Fail the whole batch on any missing or
    unauthenticated record. The caller authenticates the checkpoint separately.
    """
    if type(keys) not in (tuple, list) or not 1 <= len(keys) <= MAX_SNAPSHOT_ACCOUNT_REQUESTS:
        raise LedgerError("invalid snapshot account request count")
    requested = tuple(_identifier(key, "snapshot account") for key in keys)
    manifest = deepcopy(_object(manifest, label="account snapshot manifest"))
    if state_pages.root(manifest) != trusted_root:
        raise LedgerError("State proof does not match the verified state root")
    state_pages.layout(manifest)
    if "account_tree" not in manifest:
        raise LedgerError("Snapshot does not use an authenticated account tree")

    demands = sorted((native_accounts._path(key), key) for key in set(requested))
    records = {}
    remaining_bytes = MAX_SNAPSHOT_ACCOUNT_WITNESS_BYTES
    visited = 0

    def walk(commitment, prefix, demands):
        nonlocal remaining_bytes, visited
        limit = min(codec.MAX_BYTES, remaining_bytes)
        if visited >= MAX_SNAPSHOT_ACCOUNT_WITNESSES or limit == 0:
            raise LedgerError("account snapshot witness budget exhausted")
        raw = fetch(commitment, limit)
        if type(raw) is not bytes or not 1 <= len(raw) <= limit:
            raise LedgerError("invalid or oversized account snapshot witness")
        remaining_bytes -= len(raw)
        visited += 1
        rows, branches = native_accounts._checked(codec.loads(raw), commitment, prefix)
        if rows is not None:
            entries = dict(rows)
            for _, key in demands:
                if key not in entries:
                    raise LedgerError("State proof omits the requested record")
                records[key] = entries[key]
            return
        children = dict(branches)
        depth = len(prefix)
        for slot, branch in groupby(demands, key=lambda item: item[0][depth]):
            child = children.get(int(slot, 16))
            if child is None:
                raise LedgerError("State proof omits the requested record")
            walk(child, prefix + slot, branch)

    walk(manifest["account_tree"], "", demands)
    return _encode_snapshot_accounts(requested, records)
