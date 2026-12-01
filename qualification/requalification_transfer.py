"""Compare scoped requalification routing with a direct dependency lookup."""

from argparse import ArgumentParser
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis.assurance_requalification import CHECKS, GRAPH_SHA256, qualification_scope
from cryptogenesis.codec import canonical
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain, sha256

CASES = {
    "nanoda": {
        "revision": "7aa17cf6d5aca6a298db935f5a317076db2d1e25",
        "source": "https://github.com/ammkrn/nanoda_lib/pull/98",
        "claims": ["consensus-nanoda", "lattice-nanoda"],
        "checks": ["frozen-consensus-replay", "frozen-lattice-replay"],
    },
    "openssl": {
        "revision": "3.5.9",
        "source": "https://github.com/openssl/openssl/releases/tag/openssl-3.5.9",
        "claims": ["historical-provider-replay", "native-peer-tls-qualification", "native-signer-correspondence"],
        "checks": ["frozen-signer-vectors", "pinned-public-archive-replay", "valueless-peer-transport"],
    },
    "libsodium": {
        "revision": "1.0.22",
        "source": "https://github.com/jedisct1/libsodium/releases/tag/1.0.22-RELEASE",
        "claims": ["historical-provider-replay"],
        "checks": ["pinned-public-archive-replay"],
    },
}
ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "cryptogenesis/assurance_requalification.py"


def direct(component):
    return CASES[component]["checks"]


def observe(spec):
    component = spec["component"]
    scope = qualification_scope([component])
    accepted = (spec["publisher_revision"] == CASES[component]["revision"]
                and scope["candidate_requires_requalification"] == CASES[component]["claims"]
                and scope["bounded_checks"] == direct(component))
    return {"accepted": accepted, "scope": scope, "authority": False}


def experiment(frontier_source, out):
    out.mkdir(parents=True, exist_ok=False)
    all_start = perf_counter_ns()
    frontier = connect(frontier_source)
    conditions = {"dependency-graph": GRAPH_SHA256, "scope": "advisory-dispatch"}
    artifact = {
        "path": INSTRUMENT,
        "sha256": sha256((ROOT / INSTRUMENT).read_bytes()),
    }
    index = frontier.evidence_index("cryptogenesis-assurance-dispatch")
    cases = [
        {"id": component, "priority": 1, "dependencies": {"graph": GRAPH_SHA256},
         "spec": {"component": component, "publisher_revision": CASES[component]["revision"]}}
        for component in CASES
    ]

    def measured(operation):
        start, cpu = perf_counter_ns(), process_time_ns()
        result = operation()
        return result, {"wall_ns": perf_counter_ns() - start, "cpu_ns": process_time_ns() - cpu}

    initial, first_cost = measured(lambda: frontier.successor_select(index, cases[:1], 1, observe))
    if initial["unresolved"] or not all(item["accepted"] for item in initial["outcomes"]):
        raise ValueError("initial dispatch failed its independently enumerated expectations")
    first = retain(out / "receipts", {"case": cases[0], "result": initial["outcomes"][0]["result"]})
    record = {
        "instrument": artifact,
        "applicability": {"schema_version": 1, "conditions": conditions,
                          "uncertainty": "Verified routing is conditional on the reviewed dependency map.",
                          "assumptions": ["Publisher identities and claim edges have been independently reviewed."],
                          "failures": []},
        "generative_operator": {"language": "AssuranceDispatch", "program": {"scope": GRAPH_SHA256}},
        "provenance": frontier.provenance(),
        "verification": {"status": "verified-in-scope", "receipt_sha256": first},
        "costs": first_cost, "exposure": [], "supersedes": [],
    }
    portable = out / "flywheel"
    record_id = frontier.retention.store(portable, record)
    retained = frontier.retention.retrieve(portable, {"schema_version": 1, "conditions": conditions}, ROOT)
    if [entry["id"] for entry in retained["records"]] != [record_id]:
        raise ValueError("could not recover the exact retained dispatch instrument")
    fresh_index = frontier.evidence_index("cryptogenesis-assurance-dispatch")
    successor, successor_cost = measured(lambda: frontier.successor_select(fresh_index, cases[1:], 2, observe))
    conventional, conventional_cost = measured(lambda: {name: direct(name) for name in CASES})
    new_results = [item["result"] for item in successor["outcomes"]]
    matched = (not successor["unresolved"] and len(new_results) == 2
               and all(item["accepted"] for item in new_results)
               and successor["verification_calls"] == 2)
    if not matched:
        raise ValueError("a materially different verifier release failed the frozen dispatch contract")
    graph = frontier.graph({
        "objective": "Reuse verified claim routing on two different verifier releases",
        "workshop": {"uncertainty": "Does reused routing match the conventional lookup?",
                     "routes": ["Conventional dependency lookup", "Transitive assurance graph"],
                     "sources": [{"title": data["source"]} for data in CASES.values()],
                     "case_ids": [item["id"] for item in successor["outcomes"]]},
        "artifacts": {"dispatch-instrument": artifact, "retained-record": {"sha256": record_id}},
        "verification": {"checks": [{"passed": item["accepted"]} for item in new_results]},
        "spec": {"inherited_capability": first},
    }, {"status": "admitted"}, [])
    for item in graph["nodes"]:
        item["title"] = item["title"].replace(" · ", " | ")
    report = {
        "schema": "cryptogenesis.assurance-dispatch-transfer.v1", "approval_authority": False,
        "scope": "Retrospective routing on real releases. Cryptographic candidate binaries are outside this comparison.",
        "cases": CASES, "first_receipt": first, "retained_record": record_id, "graph": graph,
        "provenance": frontier.provenance(), "conventional": conventional,
        "scoped": {case: qualification_scope([case]) for case in CASES},
        "direct_replay_all_inventory": sorted(set(CHECKS.values())),
        "measurements": {"first": first_cost, "successor": successor_cost, "conventional_lookup": conventional_cost,
                         "complete_wall_ns": perf_counter_ns() - all_start, "successor_verifications": 2},
        "verdict": "matched-conventional-routing", "measured_cryptographic_replay_savings": None,
    }
    (out / "qualification.json").write_bytes(canonical(report) + b"\n")
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = experiment(args.frontier_source, args.output)
    print(json.dumps({key: report[key] for key in ("verdict", "measurements", "conventional", "retained_record")}, sort_keys=True))


if __name__ == "__main__":
    main()
