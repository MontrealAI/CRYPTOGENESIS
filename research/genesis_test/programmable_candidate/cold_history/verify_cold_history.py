"""Read-only Community TEST archive qualification; does not operate validators.

Run inside the authenticated native runtime, not as a browser verifier.
The separately retained expected checkpoint is an input, not a value created
from the untrusted archive. Historical checkpoints are replayed at issuance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES = 32 * 1024 * 1024
MAX_BLOCKS = 128

FIELDS = {"schema", "source", "genesis", "chain", "policy", "pin", "seals", "checkpoints", "receipts"}
ANCHOR = {"source", "chain", "pin", "head", "tip", "root", "height", "payment_id"}


def _load(path, limit):
    from cryptogenesis.codec import loads
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("outside archive size bound")
    return loads(data, max_bytes=limit)


def _digest(obj):
    from cryptogenesis.codec import canonical
    return hashlib.sha256(canonical(obj)).hexdigest()


def verify(profile, expected):
    from cryptogenesis import browser_access, history, submission
    from qualification.unified_network import StandardCrypto, verify_certified
    from qualification.unified_rules import StandardNativeLedger
    if not isinstance(profile, dict) or set(profile) != FIELDS or profile["schema"] != "sovereign-test-cold-history/1":
        raise ValueError("unknown archive schema")
    if not isinstance(expected, dict) or set(expected) != ANCHOR:
        raise ValueError("an independently retained final checkpoint and payment are required")
    if profile["source"] != expected["source"]:
        raise ValueError("wrong certified archive source pin")
    if profile["genesis"].get("native_asset") != {"symbol": "TEST", "decimals": 0} or "financial_authority" in profile["genesis"]:
        raise ValueError("only valueless TEST history is accepted")
    n = expected["height"]
    if type(n) is not int or not 1 <= n <= MAX_BLOCKS:
        raise ValueError("checkpoint outside rehearsal height bound")
    if any(not isinstance(profile[k], list) or len(profile[k]) != n for k in ("seals", "checkpoints", "receipts")):
        raise ValueError("archive incomplete or beyond retained checkpoint")
    if any(profile[k] != expected[k] for k in ("chain", "pin")):
        raise ValueError("wrong chain or witness policy")
    if _digest(profile["checkpoints"][-1]) != expected["head"]:
        raise ValueError("wrong retained checkpoint digest")
    backend = StandardCrypto()
    current = StandardNativeLedger(profile["genesis"], backend)
    if not browser_access.test_network(current) or current.chain_id != expected["chain"]:
        raise ValueError("wrong native TEST chain")
    history.require_dual_family_witnesses(profile["policy"])
    anchor = None
    seen = set()
    for seal, checkpoint, receipts in zip(profile["seals"],profile["checkpoints"],profile["receipts"],strict=True):
        block = seal["native_block"]
        at = checkpoint["statement"]["issued_at"]
        verified_anchor, keys = history.authenticate(profile["policy"],expected["pin"],checkpoint,
            at_unix=at, minimum_height=current.height+1, previous=anchor, backend=backend)
        if anchor is None:
            history._observes_history(keys)(current,None)
        advanced = verify_certified(current,seal,witness_keys=keys)
        history._observes_history(keys,verified_anchor)(advanced,block)
        committed = current.fork().commit(block)
        if (advanced.height != current.height+1 or advanced.height != verified_anchor["height"]
                or advanced.tip != verified_anchor["block_id"]
                or advanced.state_commitment() != committed["state_root"]):
            raise ValueError("native execution and witness checkpoint disagree")
        ids = [submission.transaction_id(tx) for tx in block["body"]["transactions"]]
        if len(ids) != len(set(ids)) or seen.intersection(ids):
            raise ValueError("repeated transaction")
        seen.update(ids)
        computed = [dict(packet=submission.browser_settlement(advanced,checkpoint,lambda h:block["body"],
                         id,advanced.height,at_unix=at),certificate=block["certificate"]) for id in ids]
        if not isinstance(receipts,list) or [_digest(r) for r in receipts] != [_digest(r) for r in computed]:
            raise ValueError("Receipt differs from the reconstructed native settlement proof")
        current, anchor = advanced, verified_anchor
    if current.tip != expected["tip"] or current.state_commitment() != expected["root"]:
        raise ValueError("wrong independently retained state root or tip")
    last = profile["seals"][-1]["native_block"]["body"]["transactions"]
    match = [tx["body"] for tx in last if submission.transaction_id(tx) == expected["payment_id"]]
    if len(match) != 1 or match[0].get("kind") != "transfer":
        raise ValueError("expected fresh payment absent from certified final block")
    return {"scope":"historical-native-replay-not-live",
            "height":current.height, "chain":current.chain_id,
            "tip":current.tip, "root":current.state_commitment(),
            "payment_id":expected["payment_id"], "amount":match[0]["payload"]["amount"]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path); p.add_argument("expected",type=Path)
    args = p.parse_args(argv)
    result = verify(_load(args.archive, MAX_BYTES),_load(args.expected, 4096))
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main()
