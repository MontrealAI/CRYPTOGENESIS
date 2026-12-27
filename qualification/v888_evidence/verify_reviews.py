"""Supplementary review authentication only. No operational authority."""
import hashlib
import json
import os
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
        # A matching digest alone cannot supply a missing observation or report.
        require(os.fstat(stream.fileno()).st_size > 0)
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


def read_policy(policy_path, policy_sha):
    policy = read_json(policy_path, policy_sha)
    require(set(policy) == {"genesis", "build", "producer", "reviewer", "start", "end"})
    for k in ("genesis", "build", "producer", "reviewer"):
        require(pin(policy[k]))
    require(policy["producer"] != policy["reviewer"])
    require(type(policy["start"]) is type(policy["end"]) is int)
    return policy


def progress(folder, expected, policy_path, policy_sha, now):
    """Check every supplied record. Never certify a gate from a signature."""
    policy = read_policy(policy_path, policy_sha)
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
        # Signatures over two filenames do not distinguish identical content.
        require(envelope["report"] != row["artifact"])
        digest_file(folder / (gate + ".report"), envelope["report"])
        claim = {k: v for k, v in row.items() if k != "review"}
        claim.update(policy=policy_sha, **{k: envelope[k] for k in ("issued", "expires", "report")})
        for role, key in keys.items():
            sig = envelope[role]
            require(type(sig) is str and len(sig) == 128)
            key.verify(bytes.fromhex(sig), message(dict(claim, role=role)))

    result = inspect(folder, expected, check_row=check)
    # An empty inventory has no rows in which to compare these pins.
    inventory = read_json(folder / "inventory.json", expected)
    require(all(inventory[k] == policy[k] for k in ("genesis", "build")))
    result["reviewed_records"] = sorted(inventory["records"])
    result["scope"] = "file integrity and review signatures only"
    result["live_qualification"] = "HOLD"
    return result


def verify(folder, expected, policy_path, policy_sha, now):
    result = progress(folder, expected, policy_path, policy_sha, now)
    require(not result["missing"])
    return result


if __name__ == "__main__":
    partial = len(sys.argv) == 6 and sys.argv[1] == "--progress"
    args = sys.argv[2:] if partial else sys.argv[1:]
    if len(args) != 4:
        sys.exit("usage: verify_reviews.py [--progress] DIRECTORY INVENTORY_SHA256 POLICY POLICY_SHA256")
    try:
        run = progress if partial else verify
        result = run(Path(args[0]), args[1], Path(args[2]), args[3], int(time.time()))
        print(json.dumps(result))
        sys.exit(2 if result["missing"] else 0)
    except (ValueError, OSError, RecursionError, InvalidSignature, TypeError, KeyError):
        sys.exit("HOLD | review verification failed")
