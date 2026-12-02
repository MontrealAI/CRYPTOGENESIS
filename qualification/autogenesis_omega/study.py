"""Run passive source correspondence, acceptance and reuse under pinned FRONTIER tools."""

from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain, sha256
from . import lock_certificate, lock_review, transfer

ROOT = lock_certificate.ROOT
LOCATION = Path(__file__).parent.relative_to(ROOT)
SCHEMA = "cryptogenesis.autogenesis-omega.study.v1"
APPLICABILITY = {"method": "source-bound-decoded-decision-coverage", "mode": "passive-review"}


def meter(action, *args, **kwargs):
    wall, cpu = perf_counter_ns(), process_time_ns()
    result = action(*args, **kwargs)
    return result, {"wall_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu}


def require_refusal(action, value):
    try:
        action(value)
    except ValueError as error:
        return str(error)
    raise ValueError("a frozen rejection control was accepted")


def controls(certificate):
    omitted, changed, wrong_pin = (deepcopy(certificate) for _ in range(3))
    omitted["classes"].pop()
    changed["classes"][0]["allowed"] = not changed["classes"][0]["allowed"]
    wrong_pin["source_sha256"][lock_certificate.SIGNER] = "0" * 64
    original = lock_certificate.source_inputs()[lock_certificate.SIGNER].decode()
    boundary = '            if phase == "precommit":\n'
    assert original.count(boundary) == 1
    stricter = original.replace(boundary, '            if number % 2 == 1:\n'
                                           '                raise LedgerError("refuse odd rounds")\n' + boundary)
    return {
        "outside_comparison_grammar": require_refusal(lock_certificate.normalize, stricter),
        "omitted_class": require_refusal(lock_review.review, omitted),
        "changed_decision": require_refusal(lock_review.review, changed),
        "incorrect_commitment": require_refusal(lock_review.review, wrong_pin),
    }


def run(frontier_source, out):
    start = perf_counter_ns()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    frontier, load_cost = meter(connect, frontier_source)
    index = frontier.evidence_index("decoded-lock-review")
    certificate, construction_cost = meter(lock_certificate.construct)
    candidate_sha = retain(out / "receipts", certificate)
    dependency = {
        "code": sha256((ROOT / LOCATION / "lock_certificate.py").read_bytes()),
        "reviewer": sha256((ROOT / LOCATION / "lock_review.py").read_bytes()),
        "contract": sha256((ROOT / LOCATION / "lock_contract.json").read_bytes()),
        "candidate": candidate_sha,
        **certificate["source_sha256"],
    }
    experiment = {"id": "lock-subdecision", "priority": 1, "dependencies": dependency,
                  "spec": {"receipt": candidate_sha, "candidate": certificate}}
    checked, verification_cost = meter(
        frontier.successor_select, index, [experiment], 1,
        lambda spec: lock_review.review(spec["candidate"]),
    )
    if checked["unresolved"] or len(checked["outcomes"]) != 1 or not checked["outcomes"][0]["accepted"]:
        raise ValueError("the separate evaluator did not accept the passive candidate")
    review = checked["outcomes"][0]["result"]
    negative, negative_cost = meter(controls, certificate)
    accepted = retain(out / "receipts", {"accepted": review, "controls": negative, "dependencies": dependency})
    artifact = {"path": str(LOCATION / "lock_certificate.py"), "sha256": dependency["code"]}
    record = {
        "instrument": artifact,
        "applicability": {
            "schema_version": 1, "conditions": APPLICABILITY,
            "assumptions": ["Boundaries and input invariance are checked for an explicitly reviewed source fragment."],
            "uncertainty": "Source changes, authentication and production refinement require separate evidence.",
            "failures": [],
        },
        "generative_operator": {"language": "DecodedDecisionCoverage", "program": {
            "require_source_anchor": True, "check_fragment_shape": True, "check_independent_classes": True,
        }},
        "provenance": frontier.provenance(),
        "verification": {"status": "verified-in-scope", "receipt_sha256": accepted},
        "costs": {"construction": construction_cost, "verification": verification_cost, "controls": negative_cost},
        "exposure": [], "supersedes": [],
    }
    identity, retention_cost = meter(frontier.retention.store, out / "flywheel", record)
    found, retrieval_cost = meter(frontier.retention.retrieve, out / "flywheel",
                                  {"schema_version": 1, "conditions": APPLICABILITY}, ROOT)
    retained, = [row["record"] for row in found["records"] if row["id"] == identity]
    method = retained["generative_operator"]["program"]
    if (retained["verification"]["receipt_sha256"] != accepted
            or method != record["generative_operator"]["program"]):
        raise ValueError("retained correspondence method lost its accepted scope")
    with TemporaryDirectory(dir=out) as scratch:
        transferred, transfer_cost = meter(transfer.trial, Path(scratch) / "retained",
                                          qualify_source=method["check_fragment_shape"])
        conventional, conventional_cost = meter(transfer.trial, Path(scratch) / "direct", qualify_source=False)
    if any(transferred[key] != value for key, value in conventional.items() if key != "decoded_classes"):
        raise ValueError("retained transfer disagrees with the conventional executable reference")
    graph = frontier.graph({
        "objective": "Check source correspondence on decoded inputs",
        "workshop": {
            "uncertainty": "Does the decoded decision cover every declared class?",
            "routes": ["Direct source proof", "Source-bound decision certificate"],
            "sources": [{"title": name} for name in certificate["source_sha256"]],
            "case_ids": ["LOCK", "SOURCE-OBSERVATION"],
        },
        "artifacts": {"lock-certificate": {"sha256": candidate_sha}, "instrument": artifact},
        "verification": {"checks": [{"passed": True}, {"passed": True}]},
        "spec": {"inherited_capability": accepted},
    }, {"status": "verified-in-research-scope"}, [])
    report = {
        "schema": SCHEMA, "constructor_receipt": candidate_sha, "verification_receipt": accepted,
        "flywheel_record": identity, "provenance": frontier.provenance(),
        "verification_calls": checked["verification_calls"], "graph": graph,
        "review": review, "controls": negative, "transfer": transferred, "conventional": conventional,
        "cost": {
            "load": load_cost, "construction": construction_cost, "verification": verification_cost,
            "negative_controls": negative_cost, "retention": retention_cost, "retrieval": retrieval_cost,
            "transfer": transfer_cost, "direct_transfer": conventional_cost,
            "wall_ns": perf_counter_ns() - start,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        },
        "expanded_outcome_over_complete_alternative": False, "recursive_improvement": False,
        "production_authority": False,
    }
    (out / "study.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.frontier_source, args.output)
    print(args.output / "study.json")


if __name__ == "__main__":
    main()
