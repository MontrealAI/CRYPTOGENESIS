"""Bind a recovered public wallet packet to a separate native replay.

The trust inputs below must come from the local disposable run, never IPFS.
No live profile, transaction submission or credential handling.
"""
from hashlib import sha256
import json


def recover(path, raw, digest, chain, tip, txid):
    if sha256(raw).digest() != digest:
        raise ValueError("archive differs from locally pinned wallet proof")
    packet = json.loads(raw)
    if (packet["profile"]["chain_id"], packet["expected_tip"], packet["expected_id"]) != (
            chain, tip, txid):
        raise ValueError("recovered wallet proof differs from replay")
    # Never silently verify a leftover local packet when recovery was skipped.
    with path.open("xb") as stream:
        stream.write(raw)
