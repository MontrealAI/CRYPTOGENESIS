"""Fresh third-machine verification, with reference outcomes unavailable to the two blind reviewers."""
import argparse
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import subprocess
import time

from kit import BUNDLE, COMMISSION_SHA, ISSUER, OMIT, VERIFIER, canonical, case_inventory, require, sha, write
from rehearsal import AUTHORITY, BRANCH, ENROLL, JOBS, REPO, REVIEW, ROSTER, SCOPE, ZERO
from rehearsal import boot_id, load, native, now, verify

ANCHOR = "481d4ec890daa2da5d10b313fe0237151c24086e0474673ef31f6f4b649551d4"
PACKET = "2774db68deda0b5ed807cc860c1e2456234b689ab208c5cf1e413090035e3530"
EXPECTED_ADVERSE = {"changed-sum": "rejected", "omitted-authenticated-record": "rejected",
                    "omitted-original-input": "reconstruction-stopped", "row-recovering-query-slate": "rejected",
                    "substituted-request": "rejected", "unapproved-root": "rejected"}


def accepted(audit):
    require(audit == {"adverse": EXPECTED_ADVERSE, "anchor_sha256": ANCHOR, "commission_sha256": COMMISSION_SHA,
                      "packet_sha256": PACKET, "qualification": "source-and-detached-replay-passed",
                      "result": [159, 57, 33], "scope": {"source_bytes": 6206568, "verified_blocks": 39,
                                                        "verified_histories": 5}}, "unexpected historical audit")


def check_one(packet, case, commission, expected_audit):
    require(set(packet) == {"schema", "enrollment", "roster", "decision"} and
            packet["schema"] == "contribution-0001.hosted-scoped-review.v1", "unrecognized public packet")
    d = packet["decision"]["body"]
    pub, reg = d["reviewer_key"], d["registrar_key"]
    verify(pub, REVIEW, packet["decision"])
    e = verify(pub, ENROLL, packet["enrollment"])
    r = verify(reg, ROSTER, packet["roster"])
    require(e == {"scope": SCOPE, "account": d["account"], "reviewer_key": pub, "challenge": e["challenge"],
                  "authority": AUTHORITY, "context": d["context"], **ZERO} and
            len(bytes.fromhex(e["challenge"])) == 32 and d["account"].startswith("SIM-0001-"), "enrollment differs")
    require(r == {"scope": SCOPE, "account": d["account"], "reviewer_key": pub, "registrar_key": reg,
                  "enrollment_sha256": sha(canonical(packet["enrollment"])), **ZERO}, "synthetic roster differs")
    require(d["authority"] == AUTHORITY and d["case"] == case and d["context"]["job"] == JOBS[case] and
            d["scope"] == SCOPE and all(d[k] == v for k, v in ZERO.items()) and
            d["enrollment_sha256"] == r["enrollment_sha256"] and d["roster_sha256"] == sha(canonical(packet["roster"])),
            "wrong commission, role, enrollment or scope")
    require(d["delivered_files"] == len(case_inventory(case)) and
            d["delivered_inventory_sha256"] == sha(canonical(case_inventory(case))) and
            d["historical_worker_timeout_seconds"] == 45 and d["historical_probe_timeout_seconds"] == 15 and
            d["time_source"] == "ordinary Linux CLOCK_MONOTONIC" and 0 < d["audit_wall_monotonic_ns"] and
            datetime.fromisoformat(d["audit_started_utc"]) <= datetime.fromisoformat(d["audit_finished_utc"]),
            "historical inventory or timing differs")
    if case == "complete":
        require(d["decision"] == "accepted historical replay" and d["native_audit"] == expected_audit and
                d["native_error"] is None, "complete delivery did not earn acceptance")
        inspected = commission.inspect_review(expected_audit, ISSUER, d["account"], pub, d["native_signed_acceptance"])
        require(inspected == d["native_inspection"], "historical acceptance verification differs")
        from cryptogenesis.crypto import OpenSSLCrypto
        probe = d["native_dissent_probe"]
        commission._verify(OpenSSLCrypto(), pub, b"review", probe["signed"])
        changed = deepcopy(d["native_signed_acceptance"]["body"])
        changed["decision"] = "dissent"
        require(probe["signed"]["body"] == changed, "dissent probe changed other accepted fields")
        try:
            commission.inspect_review(expected_audit, ISSUER, d["account"], pub, probe["signed"])
        except ValueError as exc:
            require(str(exc) == probe["historical_refusal"], "native dissent reason changed")
        else:
            raise ValueError("historical accepted-only wire admitted dissent")
    else:
        err = d["native_error"]
        require(d["decision"] == "signed dissent on missing original" and err["type"] == "LabError" and
                "FileNotFoundError:" in err["message"] and OMIT in err["message"] and
                all(d[k] is None for k in ("native_audit","native_signed_acceptance","native_inspection","native_dissent_probe")),
                "missing-original case did not earn its exact signed dissent")
    return d


def match_registry(contexts, jobs):
    indexed = {j["name"]: j for j in jobs["jobs"]}
    require(jobs["total_count"] == len(jobs["jobs"]) == 3 and set(indexed) == set(JOBS.values()),
            "hosted run roster differs")
    for label, c in contexts.items():
        job = indexed[JOBS[label]]
        require(c["repository"] == REPO and c["branch"] == BRANCH and c["job"] == JOBS[label] and
                job["run_id"] == c["run"] and job["run_attempt"] == c["attempt"] and job["head_sha"] == c["source"] and
                job["runner_name"] == c["runner"] and job["runner_id"] > 0, "public hosted job/runner differs")
        if label != "receiver":
            require(job["status"] == "completed" and job["conclusion"] == "success", "review job not successful")
    require(len({j["id"] for j in indexed.values()}) == 3 and
            len({j["runner_id"] for j in indexed.values()}) == 3 and
            len({c["host_boot_id"] for c in contexts.values()}) == 3, "three distinct host boots required")
    require(indexed[JOBS["complete"]]["completed_at"] <= indexed[JOBS["missing"]]["started_at"] and
            indexed[JOBS["missing"]]["completed_at"] <= indexed[JOBS["receiver"]]["started_at"], "jobs overlap")
    return {key: {k: j[k] for k in ("id", "name", "runner_name", "runner_id", "run_id", "run_attempt",
                                      "head_sha", "started_at", "completed_at", "status", "conclusion",
                                      "html_url")} for key, j in indexed.items()}


def checked_receiver(root, complete, missing, context, registry=None):
    commission, _ = native(root, "complete")
    started = time.monotonic_ns()
    reference, issuer = commission.audit(root / BUNDLE, COMMISSION_SHA)
    cold_ns = time.monotonic_ns() - started
    accepted(reference)
    require(issuer == ISSUER, "third reader's signed issuer differs")
    packets = {"complete": complete, "missing": missing}
    decisions = {k: check_one(v, k, commission, reference) for k, v in packets.items()}
    contexts = {k: v["context"] for k, v in decisions.items()} | {"receiver": context}
    require(len({d[k] for d in decisions.values() for k in ("reviewer_key", "registrar_key")} | {ISSUER}) == 5,
            "an enrollment or reviewer key was reused")
    require(len({d["account"] for d in decisions.values()}) == 2 and
            len({p["enrollment"]["body"]["challenge"] for p in packets.values()}) == 2,
            "reviewer account or challenge reused")
    require(all(context[k] == c[k] for c in contexts.values() for k in
                ("source","run","attempt","branch","mode","repository")), "reviewer provenance differs")
    hosted = context["mode"] == "github-hosted"
    if hosted:
        require(registry is not None, "public hosted registry required")
    else:
        require(context["mode"] == "local-common-boot" and registry is None, "unknown execution profile")
    rows = match_registry(contexts, registry) if hosted else {}
    if hosted:
        for label, d in decisions.items():
            require(d["visible_network_interfaces"] == ["lo"], "hosted review scope had a routable interface")
            job = rows[JOBS[label]]
            start = datetime.fromisoformat(job["started_at"]).timestamp()
            finish = datetime.fromisoformat(job["completed_at"]).timestamp() + 1
            require(start <= datetime.fromisoformat(d["audit_started_utc"]).timestamp() <= finish and
                    start <= datetime.fromisoformat(d["audit_finished_utc"]).timestamp() <= finish,
                    "signed wall-clock interval falls outside the real job")
    adverse = {}
    for name, packet, case in (("exchange-delivery", missing, "complete"), ("exchange-native-signer", complete, "complete"),
                               ("alter-elapsed-time", missing, "missing")):
        altered = deepcopy(packet)
        if name == "exchange-native-signer":
            altered["decision"]["body"]["reviewer_key"] = decisions["missing"]["reviewer_key"]
        elif name == "alter-elapsed-time":
            altered["decision"]["body"]["audit_wall_monotonic_ns"] += 1
        try:
            check_one(altered, case, commission, reference)
        except (ValueError, subprocess.CalledProcessError):
            adverse[name] = "rejected"
        else:
            raise ValueError("altered role evidence was accepted")
    return {"schema":"contribution-0001.hosted-public-receiver.v1", "scope": SCOPE, "authority": AUTHORITY,
            "execution": context["mode"], "completed_utc": now(), "hosted_separate_boots_confirmed": hosted,
            "contexts": contexts, "public_registry": rows, "native_third_replay": reference,
            "native_third_wall_monotonic_ns": cold_ns, "ordinary_worker_timeout_seconds":45, "adverse": adverse,
            "reviews": {k: {"signed_public_packet_sha256": sha(canonical(packets[k]) + b"\n"),
                             "decision": d["decision"], "native_wall_monotonic_ns": d["audit_wall_monotonic_ns"],
                             "delivered_inventory_sha256": d["delivered_inventory_sha256"],
                             "reviewer_key": d["reviewer_key"], "registrar_key": d["registrar_key"]}
                        for k, d in decisions.items()}, **ZERO}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    recv = sub.add_parser("receive")
    recv.add_argument("complete", type=Path)
    recv.add_argument("missing", type=Path)
    recv.add_argument("--registry", type=Path)
    cold = sub.add_parser("readback")
    for name in ("original", "complete", "missing", "registry", "source", "output"):
        cold.add_argument(name, type=Path)
    for cmd in (recv,):
        cmd.add_argument("source", type=Path)
        cmd.add_argument("context", type=Path)
        cmd.add_argument("output", type=Path)
    a = p.parse_args()
    if a.command == "readback":
        original = load(a.original)
        require(original["execution"] == "github-hosted", "a hosted original receiver record is required")
        current = checked_receiver(a.source.resolve(), load(a.complete), load(a.missing),
                                   original["contexts"]["receiver"], load(a.registry))
        changing = {"native_third_wall_monotonic_ns", "completed_utc"}
        require({k:v for k,v in current.items() if k not in changing} ==
                {k:v for k,v in original.items() if k not in changing}, "original hosted result differs")
        write(a.output, {"schema":"contribution-0001.offline-readback.v1", "original_receiver_sha256":sha(a.original.read_bytes()),
                         "hosted_run":original["contexts"]["receiver"]["run"], "local_boot_id":boot_id(),
                         "local_cold_wall_ns":current["native_third_wall_monotonic_ns"], "source":VERIFIER,
                         "replayed_histories":5, "replayed_blocks":39, "scope":SCOPE, **ZERO})
    else:
        result = checked_receiver(a.source.resolve(), load(a.complete), load(a.missing), load(a.context),
                                  load(a.registry) if a.registry else None)
        write(a.output, result)
        print("Verified the two original signed decisions and independently replayed 39 native blocks.")


if __name__ == "__main__":
    main()
