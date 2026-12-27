"""Read only public TEST statements and verify each at issuance under the supplied policy."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

MODULE = "qualification/test_fleet/recovery/custody.py"
PIN = "55184459681acb9241e1f33cb63eecc34a48f4b8ef489226f48639339252b71b"


def check(ok):
    if not ok:
        raise ValueError("invalid disposable TEST proof")


def library(repo):
    path = repo / MODULE
    check(sha256(path.read_bytes()).hexdigest() == PIN)
    sys.path.insert(0, str(repo))
    from qualification.test_fleet.recovery import custody
    check(Path(custody.__file__).resolve() == path)
    return custody


def review(repo, raw):
    c = library(repo)
    obj = c.codec.loads(raw)
    check(c.codec.canonical(obj) + b"\n" == raw and set(obj) == {"scope", "policy", "checkpoints"})
    scope, policy, points = obj["scope"], obj["policy"], obj["checkpoints"]
    check(set(scope) == {"domain", "chain", "policy", "stop", "run"})
    check(scope["domain"] == c.DOMAIN and re.fullmatch(r"[0-9a-f]{64}", scope["run"])
          and scope["chain"] == c.codec.digest(c.DOMAIN, scope["run"])
          and scope["policy"] == c.history.policy_digest(policy)
          and type(scope["stop"]) is int and policy["chain_id"] == scope["chain"])
    check(set(policy["witnesses"]) == set(c.WITNESSES) and policy["witness_threshold"] == 2
          and policy["minimum_height"] == 5 and policy["maximum_age_seconds"] == c.AGE
          and type(points) is list and len(points) == 3)
    c.history.require_dual_family_witnesses(policy)
    backend = c.crypto.OpenSSLCrypto()
    previous, expiry, times = None, None, []
    for cp in points:
        issued = cp["statement"]["issued_at"]
        check(not times or times[-1] + c.RENEW_AFTER <= issued < expiry)
        previous = c.authenticate(scope, dict(policy=policy, checkpoint=cp), issued, backend, previous)
        expiry = cp["statement"]["valid_until"]
        times.append(issued)
    keys = sorted(sha256(key.encode("ascii")).hexdigest()
                  for row in policy["witnesses"].values() for key in row["keys"].values())
    check(len(set(keys)) == len(keys) == 6 and 0 < scope["stop"] - times[0] <= 180)
    return dict(chain=scope["chain"], policy=scope["policy"], issued_at=times, keys_sha256=keys,
                proof_sha256=sha256(raw).hexdigest(), checkpoints=3, approvals=6,
                authority="NONE", live=False)


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    if sys.argv[2] == "-":
        proof = sys.stdin.buffer.read(2097153)
    else:
        with Path(sys.argv[2]).open("rb") as source:
            proof = source.read(2097153)
    print(json.dumps(review(Path(sys.argv[1]).resolve(strict=True), proof), sort_keys=True))
