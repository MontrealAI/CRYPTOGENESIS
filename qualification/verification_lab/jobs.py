"""Replay a valueless local verification docket against independently held trust digests."""

from argparse import ArgumentParser
import json
from pathlib import Path
import re

from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto

from . import aggregate, disclosure, group

JOB = "cryptogenesis.local-verification-job.v1"
POLICY = "cryptogenesis.local-review-policy.v1"
DOCKET = "cryptogenesis.local-verification-docket.v1"
ROLES = {"detached", "source-replay"}
SIGNING_DOMAIN = b"CRYPTOGENESIS/local-verification-job/review/v1\x00"


def _policy(policy):
    if (type(policy) is not dict or set(policy) != {"schema", "reviewers", "disclosure"}
            or policy["schema"] != POLICY or type(policy["reviewers"]) is not dict
            or set(policy["reviewers"]) != ROLES):
        raise ValueError("both local review roles must be independently enrolled")
    keys = policy["reviewers"]
    if any(type(val) is not str or not 1 <= len(val) <= 128 for val in keys.values()):
        raise ValueError("invalid local reviewer key")
    if len(set(keys.values())) != len(ROLES):
        raise ValueError("local reviewers must have distinct keys")
    return keys


def define(job_id, anchor, policy, queries):
    _policy(policy)
    disclosure.authorize(anchor, policy["disclosure"], queries)
    return {"schema": JOB, "mode": "valueless-local", "id": job_id,
            "anchor_sha256": aggregate.digest(anchor), "policy_sha256": aggregate.digest(policy),
            "queries": queries, "cap_base_units": "0"}


def review_body(job, packet, role, result):
    return {"job_sha256": aggregate.digest(job), "packet_sha256": aggregate.digest(packet),
            "reviewer": role, "result_sha256": aggregate.digest(result), "verdict": "verified-local"}


def signing_bytes(body):
    return SIGNING_DOMAIN + canonical(body)


def verify_docket(anchor, policy, docket, *, anchor_sha, policy_sha, job_sha):
    for stamp in (anchor_sha, policy_sha, job_sha):
        group.hex_bytes(stamp)
    if aggregate.digest(anchor) != anchor_sha or aggregate.digest(policy) != policy_sha:
        raise ValueError("external anchor or reviewer policy changed")
    keys = _policy(policy)
    if (type(docket) is not dict or set(docket) != {"schema", "job", "packet", "reviews"}
            or docket["schema"] != DOCKET):
        raise ValueError("unsupported local verification docket")
    job = docket["job"]
    if (type(job) is not dict or set(job) != {"schema", "mode", "id", "anchor_sha256", "policy_sha256",
                                            "queries", "cap_base_units"}
            or job["schema"] != JOB or job["mode"] != "valueless-local" or job["cap_base_units"] != "0"
            or type(job["id"]) is not str or not re.fullmatch(r"[a-z0-9-]{1,80}", job["id"])
            or job["anchor_sha256"] != anchor_sha or job["policy_sha256"] != policy_sha
            or aggregate.digest(job) != job_sha):
        raise ValueError("uncommissioned or nonzero job")
    disclosure.authorize(anchor, policy["disclosure"], job["queries"])
    packet = docket["packet"]
    if len(canonical(packet)) > aggregate.MAX_WIRE:
        raise ValueError("job evidence exceeds its wire budget")
    result = aggregate.verify(anchor, job["queries"], packet)
    reviews = docket["reviews"]
    if type(reviews) is not list or len(reviews) != len(ROLES):
        raise ValueError("missing, duplicate or conflicting review records")
    backend = OpenSSLCrypto()
    seen = set()
    for entry in reviews:
        if type(entry) is not dict or set(entry) != {"body", "signature"}:
            raise ValueError("invalid local review envelope")
        body = entry["body"]
        role = body.get("reviewer") if type(body) is dict else None
        if type(role) is not str or role not in keys or role in seen:
            raise ValueError("ineligible or duplicate local reviewer")
        if (body != review_body(job, packet, role, result)
                or not backend.verify("ed25519", keys[role], entry["signature"], signing_bytes(body))):
            raise ValueError("review signature, evidence or verdict mismatch")
        seen.add(role)
    return {"qualification": "verified-local", "job_sha256": job_sha, "reviewers": sorted(seen),
            "packet_sha256": aggregate.digest(packet), "result": result, "cap_base_units": "0",
            "settlement": "unconnected", "authority": "none"}


def _read(path):
    with path.open("rb") as source:
        raw = source.read(2 * aggregate.MAX_WIRE + 1)
    if len(raw) > 2 * aggregate.MAX_WIRE:
        raise ValueError("local docket input exceeds its byte limit")
    return loads(raw)


def replay(folder, **pins):
    return verify_docket(*(_read(folder / name) for name in ("anchor.json", "review-policy.json", "job-docket.json")),
                         **pins)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--anchor-sha", required=True)
    parser.add_argument("--policy-sha", required=True)
    parser.add_argument("--job-sha", required=True)
    args = parser.parse_args()
    try:
        result = replay(args.bundle, anchor_sha=args.anchor_sha, policy_sha=args.policy_sha, job_sha=args.job_sha)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
