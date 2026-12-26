"""Supplementary review authentication only. No operational authority."""
import hashlib
import json
from pathlib import Path
import sys
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from inventory import inspect, pin, require, unique

DOMAIN = b"SOVEREIGN-TEST-v888-review-v1\x00"


def digest_file(path, digest):
    require(path.is_file() and not path.is_symlink() and pin(digest))
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == digest)


def read_json(path, digest):
    require(path.is_file() and not path.is_symlink() and pin(digest))
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest)
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(type(data) is dict)
    return data


def message(claim):
    return DOMAIN + json.dumps(claim, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True, allow_nan=False).encode("ascii")


def verify(folder, expected, policy_path, policy_sha, now):
    policy = read_json(policy_path, policy_sha)
    require(set(policy) == {"genesis", "build", "producer", "reviewer", "start", "end"})
    for k in ("genesis", "build", "producer", "reviewer"):
        require(pin(policy[k]))
    require(policy["producer"] != policy["reviewer"])
    require(type(policy["start"]) is type(policy["end"]) is int)
    require(policy["start"] <= now < policy["end"])
    keys = {role: Ed25519PublicKey.from_public_bytes(bytes.fromhex(policy[role]))
            for role in ("producer", "reviewer")}

    def check(row):
        require(set(row) == {"network", "genesis", "build", "gate", "environment",
                             "result", "artifact", "review"})
        require(all(row[k] == policy[k] for k in ("genesis", "build")))
        gate = row["gate"]
        digest_file(folder / (gate + ".artifact"), row["artifact"])
        envelope = read_json(folder / (gate + ".review.json"), row["review"])
        require(set(envelope) == {"issued", "expires", "producer", "reviewer", "report"})
        require(type(envelope["issued"]) is type(envelope["expires"]) is int)
        require(policy["start"] <= envelope["issued"] <= now < envelope["expires"] <= policy["end"])
        digest_file(folder / (gate + ".report"), envelope["report"])
        claim = {k: v for k, v in row.items() if k != "review"}
        claim.update(policy=policy_sha, **{k: envelope[k] for k in ("issued", "expires", "report")})
        for role, key in keys.items():
            sig = envelope[role]
            require(type(sig) is str and len(sig) == 128)
            key.verify(bytes.fromhex(sig), message(dict(claim, role=role)))

    result = inspect(folder, expected, check_row=check)
    require(not result["missing"])
    result["scope"] = "file integrity and review signatures only"
    result["live_qualification"] = "HOLD"
    return result


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: verify_reviews.py DIRECTORY INVENTORY_SHA256 POLICY POLICY_SHA256")
    try:
        print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]),
                                sys.argv[4], int(time.time()))))
    except (ValueError, OSError, RecursionError, InvalidSignature):
        sys.exit("HOLD | review verification failed")
