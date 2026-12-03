"""Native execution and independent public receipt verification for Contribution 0001."""
import argparse
import base64
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import secrets
import subprocess
import sys
import tempfile
import time
from uuid import UUID

from kit import BASE, BUNDLE, COMMISSION_SHA, HISTORY, ISSUER, MANIFEST_SHA, VERIFIER
from kit import canonical, case_inventory, require, sha, write

SCOPE = "synthetic GitHub-hosted qualification; single project administration"
REPO = "MontrealAI/CRYPTOGENESIS"
BRANCH = "research/hosted-contribution-0001"
JOBS = {"complete": "review-complete", "missing": "review-missing", "receiver": "verify-receipts"}
ENROLL = b"contribution-0001/hosted-simulation/enrollment/v1\0"
ROSTER = b"contribution-0001/hosted-simulation/registrar/v1\0"
REVIEW = b"contribution-0001/hosted-simulation/decision/v1\0"
AUTHORITY = {"historical_source": HISTORY, "verifier_source": VERIFIER, "commission_sha256": COMMISSION_SHA,
             "issuer_public_key_der_base64": ISSUER, "signed_manifest_sha256": MANIFEST_SHA}
ZERO = {"external_registrations": 0, "independent_administrations": 0, "public_submissions": 0,
        "funding_base_units": 0, "payment_base_units": 0}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def load(path):
    return json.loads(path.read_bytes())


def call(*arguments):
    return subprocess.run(arguments, capture_output=True, check=True, timeout=15).stdout


def keys(directory, role):
    key = directory / role
    call("openssl", "genpkey", "-algorithm", "ED25519", "-out", key)
    key.chmod(0o600)
    return key, base64.b64encode(call("openssl", "pkey", "-in", key, "-pubout", "-outform", "DER")).decode()


def sign(directory, key, domain, value):
    msg = directory / "message"
    msg.write_bytes(domain + canonical(value))
    sig = call("openssl", "pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", msg)
    return {"body": value, "signature": base64.b64encode(sig).decode()}


def verify(public, domain, envelope):
    require(set(envelope) == {"body", "signature"}, "unexpected signature envelope")
    with tempfile.TemporaryDirectory() as folder:
        place = Path(folder)
        (place / "pub").write_bytes(base64.b64decode(public, validate=True))
        (place / "sig").write_bytes(base64.b64decode(envelope["signature"], validate=True))
        (place / "msg").write_bytes(domain + canonical(envelope["body"]))
        call("openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER", "-inkey",
             place / "pub", "-sigfile", place / "sig", "-in", place / "msg")
    return envelope["body"]


def boot_id():
    return str(UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip()))


def capture_context(role):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        source = os.environ["GITHUB_SHA"]
        require(os.environ["GITHUB_REPOSITORY"].lower() == REPO.lower() and
                os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_REF_NAME"] == BRANCH and
                os.environ["GITHUB_JOB"] == JOBS[role] and len(bytes.fromhex(source)) == 20,
                "hosted execution outside its enrolled repository, event, job or branch")
        require(os.environ.get("C0001_RUNTIME_REPORT"), "hosted runtime inventory is missing")
        runtime = load(Path(os.environ["C0001_RUNTIME_REPORT"]))
        return {"runtime": runtime, "mode": "github-hosted", "repository": REPO, "branch": BRANCH, "source": source,
                "run": int(os.environ["GITHUB_RUN_ID"]), "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
                "job": JOBS[role], "runner": os.environ["RUNNER_NAME"], "os": os.environ["RUNNER_OS"],
                "arch": os.environ["RUNNER_ARCH"], "image": os.environ["ImageOS"],
                "image_version": os.environ["ImageVersion"], "host_boot_id": boot_id(), "kernel": platform.release()}
    return {"mode": "local-common-boot", "repository": REPO, "branch": BRANCH, "source": "local-source",
            "run": 0, "attempt": 0, "job": JOBS[role], "runner": platform.node(), "os": platform.system(),
            "arch": platform.machine(), "image": "local", "image_version": platform.release(),
            "host_boot_id": boot_id(), "kernel": platform.release()}


def native(root, case):
    expected = case_inventory(case)
    actual = {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
    require(actual == expected, "scoped source inventory differs")
    require(actual[BUNDLE + "/commission.json"] == COMMISSION_SHA and actual[BASE + "manifest.json"] == MANIFEST_SHA,
            "original work order or historical manifest changed")
    sys.path.insert(0, str(root))
    from qualification.contribution_genesis import commission
    require(Path(commission.__file__).resolve() == (root / "qualification/contribution_genesis/commission.py").resolve(),
            "another installed commission program is active")
    body, *_ = commission.load_bundle(root / BUNDLE, COMMISSION_SHA)
    require(body["issuer_public_key"] == ISSUER, "original issuing key differs")
    return commission, sha(canonical(actual))


def make_review(case, root, context):
    os.umask(0o077)
    require(context["job"] == JOBS[case], "review job differs")
    commission, inventory = native(root, case)
    net = [v.split(":")[0].strip() for v in Path("/proc/net/dev").read_text().splitlines()[2:]]
    if context["mode"] == "github-hosted":
        require(net == ["lo"] and not Path("/workspace").exists() and not Path("/home/runner").exists(),
                "reviewer scope exposes an external network or host home")
    historical_manifest = load(root / BASE / "manifest.json")
    missing_files = [BASE + row["archive"] for row in historical_manifest["archives"]
                     if not (root / BASE / row["archive"]).is_file()]
    account = "SIM-0001-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder)
        key, public = keys(temp, "reviewer")
        registrar, registrar_pub = keys(temp, "registrar")
        enrollment = sign(temp, key, ENROLL, {"scope": SCOPE, "account": account, "reviewer_key": public,
                         "challenge": secrets.token_hex(32), "authority": AUTHORITY, "context": context, **ZERO})
        roster = sign(temp, registrar, ROSTER, {"scope": SCOPE, "account": account, "reviewer_key": public,
                      "registrar_key": registrar_pub, "enrollment_sha256": sha(canonical(enrollment)), **ZERO})
        start_utc = now()
        start_ns = time.monotonic_ns()
        audit = native_review = native_inspection = dissent_probe = error = None
        try:
            audit, issuer = commission.audit(root / BUNDLE, COMMISSION_SHA)
        except Exception as exc:
            error = {"type": type(exc).__name__, "message": str(exc)[-2400:]}
        elapsed_ns = time.monotonic_ns() - start_ns
        finish_utc = now()
        if audit is not None:
            require(not missing_files, "native audit accepted an absent source")
            require(issuer == ISSUER, "cold issuer differs")
            native_review = commission.sign_review(audit, issuer, key, account)
            native_inspection = commission.inspect_review(audit, issuer, account, public, native_review)
            changed = deepcopy(native_review["body"])
            changed["decision"] = "dissent"
            from cryptogenesis.crypto import OpenSSLCrypto
            alternative = commission._sign(OpenSSLCrypto(), commission._key(key), b"review", changed)
            commission._verify(OpenSSLCrypto(), public, b"review", alternative)
            try:
                commission.inspect_review(audit, issuer, account, public, alternative)
            except ValueError as exc:
                dissent_probe = {"signed": alternative, "historical_refusal": str(exc)}
            require(dissent_probe is not None, "historical schema unexpectedly admitted dissent as acceptance")
            decision = "accepted historical replay"
        elif (error and len(missing_files) == 1 and error["type"] == "LabError" and
              "FileNotFoundError:" in error["message"] and missing_files[0] in error["message"]):
            decision = "signed dissent on missing original"
        else:
            decision = "inconclusive historical runtime or input failure"
        body = {"scope": SCOPE, "case": case, "decision": decision, "context": context,
                "authority": AUTHORITY, "account": account, "reviewer_key": public, "registrar_key": registrar_pub,
                "enrollment_sha256": sha(canonical(enrollment)), "roster_sha256": sha(canonical(roster)),
                "delivered_files": len(case_inventory(case)), "delivered_inventory_sha256": inventory,
                "historical_worker_timeout_seconds": 45, "historical_probe_timeout_seconds": 15,
                "audit_started_utc": start_utc, "audit_finished_utc": finish_utc,
                "audit_wall_monotonic_ns": elapsed_ns, "time_source": "ordinary Linux CLOCK_MONOTONIC",
                "visible_network_interfaces": net, "kernel": platform.release(), "openssl": call("openssl", "version").decode().strip(),
                "python": platform.python_version(), "bubblewrap": call("bwrap", "--version").decode().strip(),
                "openssl_binary_sha256": sha(Path("/usr/bin/openssl").read_bytes()),
                "native_audit": audit, "native_error": error, "native_signed_acceptance": native_review,
                "native_inspection": native_inspection, "native_dissent_probe": dissent_probe, **ZERO}
        result = {"schema": "contribution-0001.hosted-scoped-review.v1", "enrollment": enrollment,
                  "roster": roster, "decision": sign(temp, key, REVIEW, body)}
    require(not temp.exists(), "ephemeral role keys remain")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    ctx = sub.add_parser("context")
    ctx.add_argument("role", choices=JOBS)
    ctx.add_argument("output", type=Path)
    review = sub.add_parser("review")
    review.add_argument("case", choices=("complete", "missing"))
    for name in ("source", "context", "output"):
        review.add_argument(name, type=Path)
    args = p.parse_args()
    if args.command == "context":
        write(args.output, capture_context(args.role))
    else:
        result = make_review(args.case, args.source.resolve(), load(args.context))
        write(args.output, result)
        observed = result["decision"]["body"]
        print(observed["decision"])
        require(observed["decision"] != "inconclusive historical runtime or input failure",
                "historical audit unsuccessful: " + str(observed["native_error"]))


if __name__ == "__main__":
    main()
