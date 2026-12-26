"""Replay a pinned, disposable evidence set at its historical issuance times only."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import codec, crypto, history
import native_fixture as fixture

PAIRS = (("w1", "w2"), ("w2", "w3"), ("w1", "w3"))
DOMAIN = "v888-disposable-guardian-v1"


def require(ok):
    if not ok:
        raise ValueError("historical TEST proof rejected")


def pinned(directory, name, digest):
    require(Path(os.path.abspath(directory)) == directory.resolve(strict=True))
    with os.fdopen(os.open(directory/name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        st = os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= codec.MAX_BYTES)
        raw = f.read(codec.MAX_BYTES+1)
        require(len(raw) == st.st_size and sha256(raw).hexdigest() == digest)
        return raw


def check_sequence(doc):
    require(set(doc) == {"scope", "anchor", "policy", "checkpoints"} and doc["scope"] == DOMAIN)
    cps = doc["checkpoints"]
    require(type(cps) is list and len(cps) == len(PAIRS))
    previous = None
    for cp, pair in zip(cps, PAIRS, strict=True):
        require(type(cp["approvals"]) is dict and tuple(sorted(cp["approvals"])) == pair)
        statement = cp["statement"]
        require(all(statement[k] == val for k, val in doc["anchor"].items()))
        if previous is not None:
            require(previous["issued_at"] < statement["issued_at"] < previous["valid_until"]
                    < statement["valid_until"])
        previous = statement


def replay(directory, proof_sha256, history_sha256):
    doc = codec.loads(pinned(directory, "proof.json", proof_sha256))
    raw = pinned(directory, "history.jsonl", history_sha256)
    check_sequence(doc)
    backend = crypto.OpenSSLCrypto()
    policy, anchor = doc["policy"], doc["anchor"]
    pin = history.policy_digest(policy)
    previous = None
    with TemporaryDirectory() as tmp:
        # Replay the captured bytes, never reopen the supplied path after checking its pin.
        path = Path(tmp)/"history.jsonl"
        path.write_bytes(raw)
        fixture.verify(path, policy, anchor)
        for cp in doc["checkpoints"]:
            issued = cp["statement"]["issued_at"]
            ledger, previous = history.verify_history(
                path, policy, pin, cp, at_unix=issued, minimum_height=1,
                previous=previous, backend=backend)
            require(ledger.height == 1 and ledger.chain_id == anchor["chain_id"]
                    and ledger.tip == anchor["block_id"]
                    and ledger.state_commitment() == anchor["state_root"])
    return dict(scope=DOMAIN, historical_only=True, live=False, authorization="NONE",
                approvals=PAIRS, height=1, block=ledger.tip, chain_id=ledger.chain_id,
                transfer=7, supply=10000, verified_field_hours=0)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: readback.py DIRECTORY PROOF_SHA256 HISTORY_SHA256")
    try:
        result = replay(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
    except Exception:
        sys.exit("HOLD | historical TEST verification failed")
    print(json.dumps(result, sort_keys=True))
