"""Issue and independently review the valueless signed-history contribution."""

from argparse import ArgumentParser
from base64 import b64encode
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
from secrets import token_hex
import subprocess

from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import KeyPair, OpenSSLCrypto
from qualification.observation_frontier import cold, sources
from qualification.verification_lab import aggregate, disclosure, domains, group, isolated

JOB = "sovereign-contribution-0001"
REVISION = "5e05719bff622346e18e5e739d41135dea5f0440"
PROGRAM = ["absolute", ["subtract", ["read", "balance_after"], ["read", "balance_before"]]]
QUERIES = [[0, 39], [4, 12], [15, 27]]
FILES = ("proof-job.json", "proposed-anchor.json", "packet.json", "enrollment.json")
DOMAIN = b"SOVEREIGN/contribution-genesis/1/"
LIMIT = aggregate.MAX_WIRE * 2
CRITERIA = [
    "Independently replay the original signed histories and reproduce the projected row commitments and anchor.",
    "Verify the same packet with the authorized queries in a separate detached process.",
    "Reject all adverse controls and retain the receipts.",
    "Publish a signed review from a separately administered account, host and key.",
]


def _read(path):
    with path.open("rb") as stream:
        content = stream.read(LIMIT + 1)
    if len(content) > LIMIT:
        raise ValueError("contribution input exceeds its byte limit")
    return content


def _stamp(raw):
    return sha256(raw).hexdigest()


def _sign(backend, key, label, body):
    return {"body": body, "signature": backend.sign(key, DOMAIN + label + b"\x00" + canonical(body))}


def _verify(backend, key, label, receipt):
    if type(receipt) is not dict or set(receipt) != {"body", "signature"} or type(receipt["body"]) is not dict:
        raise ValueError("invalid contribution signature envelope")
    if not backend.verify("ed25519", key, receipt["signature"], DOMAIN + label + b"\x00" + canonical(receipt["body"])):
        raise ValueError("invalid contribution signature")


def _work_order():
    return {
        "id": JOB, "mission_id": "sovereign-contribution-genesis", "role": "independent-verifier",
        "task": "Reconstruct and check authenticated sums of absolute balance movement in pinned signed histories.",
        "allowed_tools": ["read-public-repository", "local-source-replay", "detached-proof-verifier", "offline-review-signature"],
        "inputs": [REVISION, sources.HISTORICAL_PIN, *FILES[1:]],
        "outputs": ["signed-review.json"],
        "trace_requirements": ["source and tool revisions", "exact anchor and packet digests", "adverse-control outcomes"],
        "done_gate": CRITERIA,
        "cost_limit": {"currency_units": "0", "reimbursement": False},
        "settlement_condition": "Separate local rehearsal after independently accepted evidence",
    }


def issue(output):
    values, receipt = domains.project("history", PROGRAM)
    if receipt["verified_blocks"] != 39 or receipt["verified_histories"] != 5:
        raise ValueError("the original archive scope differs from the commission")
    if values != domains.exact("history")[0]:
        raise ValueError("signed-history projections disagree")
    blinds = [group.blind() for _ in values]
    instrument = aggregate.Instrument(domains.scope("history", PROGRAM), values, blinds)
    disclosure.enroll(instrument.anchor, QUERIES)
    data = [_work_order(), instrument.anchor, instrument.issue(QUERIES),
            {"program": PROGRAM, "openings": [group.encode_scalar(value).hex() for value in blinds]}]
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    hashes = {}
    for name, item in zip(FILES, data, strict=True):
        content = canonical(item)
        (output / name).write_bytes(content)
        hashes[name] = _stamp(content)
    backend = OpenSSLCrypto()
    issuer = backend.generate("ed25519")
    body = {"schema": "sovereign.contribution-commission.v1", "job": JOB, "source_revision": REVISION,
            "source_manifest_sha256": sources.HISTORICAL_PIN, "queries": QUERIES, "artifacts": hashes,
            "issuer_public_key": issuer.public_key, "nonce": token_hex(24),
            "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": "public-valueless",
            "funding_base_units": "0"}
    content = canonical(_sign(backend, issuer, b"commission", body))
    (output / "commission.json").write_bytes(content)
    return _stamp(content)


def load_bundle(folder, expected_sha):
    group.hex_bytes(expected_sha)
    raw = _read(folder / "commission.json")
    if _stamp(raw) != expected_sha:
        raise ValueError("commission differs from the independently published digest")
    receipt = loads(raw)
    body = receipt.get("body") if type(receipt) is dict else None
    if type(body) is not dict or set(body) != {
        "schema", "job", "source_revision", "source_manifest_sha256", "queries", "artifacts",
        "issuer_public_key", "nonce", "issued_at", "mode", "funding_base_units",
    }:
        raise ValueError("invalid commission body")
    if (body["schema"], body["job"], body["source_revision"], body["source_manifest_sha256"],
            body["mode"], body["funding_base_units"]) != (
                "sovereign.contribution-commission.v1", JOB, REVISION, sources.HISTORICAL_PIN, "public-valueless", "0"):
        raise ValueError("commission differs from the approved signed-history scope")
    if canonical(body["queries"]) != canonical(QUERIES):
        raise ValueError("commission includes an unapproved query")
    _verify(OpenSSLCrypto(), body["issuer_public_key"], b"commission", receipt)
    if type(body["artifacts"]) is not dict or set(body["artifacts"]) != set(FILES):
        raise ValueError("commission inventory is incomplete")
    data = []
    for name in FILES:
        content = _read(folder / name)
        if _stamp(content) != body["artifacts"][name]:
            raise ValueError(f"commission artifact differs from its commitment: {name}")
        data.append(loads(content))
    if data[0] != _work_order():
        raise ValueError("the evaluation contract was changed")
    return body, *data[1:]


def _expect_rejection(check, *args):
    try:
        check(*args)
    except ValueError:
        return "rejected"
    raise ValueError("an adverse review control was accepted")


def audit(folder, expected_sha):
    body, proposed, packet, enrollment = load_bundle(folder, expected_sha)
    if type(enrollment) is not dict or set(enrollment) != {"program", "openings"} or enrollment["program"] != PROGRAM:
        raise ValueError("unrecognized source projection")
    blinds = [group.scalar(value) for value in enrollment["openings"]]
    cold_receipt = isolated.cold_enroll("history", PROGRAM, blinds)
    anchor = cold_receipt["anchor"]
    if anchor != proposed:
        raise ValueError("independent source replay produced a different anchor")
    values, exact = domains.exact("history")
    results = [sum(values[a:b]) for a, b in QUERIES]
    verified, _ = isolated.detached(anchor, QUERIES, packet)
    if verified != results:
        raise ValueError("detached verifier disagrees with exact historical reconstruction")

    changed = deepcopy(packet)
    changed["claims"][0][0] += 1
    incomplete = deepcopy(packet)
    incomplete["proof"]["leaves"].pop()
    wrong_anchor = deepcopy(anchor)
    wrong_anchor["prefixes"]["root"] = "0" * 64
    missing_input = isolated.cold_enroll("history", PROGRAM, blinds, cold.DATA["history"][0])
    adverse = {
        "changed-sum": _expect_rejection(aggregate.verify, anchor, QUERIES, changed),
        "omitted-authenticated-record": _expect_rejection(aggregate.verify, anchor, QUERIES, incomplete),
        "substituted-request": _expect_rejection(aggregate.verify, anchor, list(reversed(QUERIES)), packet),
        "unapproved-root": _expect_rejection(aggregate.verify, wrong_anchor, QUERIES, packet),
        "row-recovering-query-slate": _expect_rejection(disclosure.enroll, anchor, [[0, 39], [1, 39]]),
        "omitted-original-input": missing_input["status"],
    }
    return {"commission_sha256": expected_sha, "scope": exact, "anchor_sha256": aggregate.digest(anchor),
            "packet_sha256": body["artifacts"]["packet.json"], "result": results, "adverse": adverse,
            "qualification": "source-and-detached-replay-passed"}, body["issuer_public_key"]


def _key(path):
    private = _read(path)
    public = subprocess.run(["openssl", "pkey", "-in", str(path), "-passin", "pass:", "-pubout", "-outform", "DER"],
                            capture_output=True, check=True, timeout=10).stdout
    return KeyPair("ed25519", private, b64encode(public).decode("ascii"))


def sign_review(audit_result, issuer, signing_key, reviewer):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", reviewer):
        raise ValueError("provide the enrolled reviewer account")
    key = _key(signing_key)
    if key.public_key == issuer:
        raise ValueError("issuer key cannot sign as reviewer")
    body = {"schema": "sovereign.contribution-review.v1", "reviewer": reviewer, "decision": "accept", "audit": audit_result}
    return _sign(OpenSSLCrypto(), key, b"review", body)


def inspect_review(audit_result, issuer, reviewer, public_key, receipt):
    if public_key == issuer:
        raise ValueError("issuer and reviewer must use different keys")
    _verify(OpenSSLCrypto(), public_key, b"review", receipt)
    expected = {"schema": "sovereign.contribution-review.v1", "reviewer": reviewer, "decision": "accept",
                "audit": audit_result}
    if canonical(receipt["body"]) != canonical(expected):
        raise ValueError("review signature does not bind the accepted exact result and controls")
    return {"review_sha256": aggregate.digest(receipt), "signature": "verified",
            "administrative_independence": "requires-separate-enrollment-evidence"}


def _save(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value))


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("issue")
    create.add_argument("output", type=Path)
    for name in ("audit", "sign-review", "verify-review"):
        command = sub.add_parser(name)
        command.add_argument("bundle", type=Path)
        command.add_argument("--commission-sha", required=True)
        if name == "sign-review":
            command.add_argument("--reviewer", required=True)
            command.add_argument("--signing-key", required=True, type=Path)
            command.add_argument("--output", required=True, type=Path)
        if name == "verify-review":
            command.add_argument("--reviewer", required=True)
            command.add_argument("--public-key", required=True, type=Path, help="Enrolled Base64 DER public key")
            command.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "issue":
        print(issue(args.output))
        return
    result, issuer = audit(args.bundle, args.commission_sha)
    if args.command == "sign-review":
        _save(args.output, sign_review(result, issuer, args.signing_key, args.reviewer))
    elif args.command == "verify-review":
        public_key = _read(args.public_key).decode("ascii").strip()
        result = inspect_review(result, issuer, args.reviewer, public_key, loads(_read(args.receipt)))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
