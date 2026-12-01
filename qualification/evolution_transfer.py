"""Measure source-pinned Flywheel transfer over the separately sealed real-record workloads."""

from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns, perf_counter_ns

from cryptogenesis import evidence_binding
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import sha256
from qualification.evolution_binding import discover, record_review, transfer
from qualification.evolution_receipt_cases import build, canonical, commitment


REVIEW = "ed67da24700be12d6d4ca46d213e2b9b5aa75ac367596a7e7385aca448bc9fe0"
CASES = "9fa6bc26050242b57b6cfba70effb77aa96fce24a0c5a3829c4725a4b2cf897d"
LABELS = "e905051ddaeda546ef93788dd47d57c8e988b07d52ca518bdf6e877874a1a39c"


def metered(func, *args):
    wall, cpu = perf_counter_ns(), process_time_ns()
    result = func(*args)
    return result, {"elapsed_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu}


def campaign(frontier_source, review_file):
    cases, labels, _ = build()
    manifest = commitment()
    if manifest["cases_sha256"] != CASES or manifest["literal_expected_sha256"] != LABELS:
        raise ValueError("externally sealed input or acceptance file changed")
    with TemporaryDirectory(prefix="evolution-transfer-") as work:
        state = Path(work)
        frontier, loading = metered(connect, frontier_source)
        found, discovery = metered(discover, frontier, state)
        retained, retention = metered(record_review, frontier, state, found["discovery_sha256"], review_file, REVIEW)
        rows = []
        for name, case in cases.items():
            raw = canonical(case)
            path = state / (name + ".json")
            path.write_bytes(raw)
            outcomes = {}
            for arm in ("transfer", "fresh-exact"):
                if arm == "transfer":
                    result, costs = metered(transfer, frontier, state, retained["capability"], path, sha256(raw), REVIEW)
                else:
                    result, costs = metered(lambda: evidence_binding.evaluate(evidence_binding.load_task(path, sha256(raw)), "exact"))
                outcomes[arm] = {**costs, "matches_sealed": result["decisions"] == labels[name],
                                 "result_sha256": sha256(canonical(result))}
                if not outcomes[arm]["matches_sealed"]:
                    raise ValueError("method did not match the sealed reference")
            rows.append({"case": name, "pin": sha256(raw), "decisions": len(labels[name]), "arms": outcomes})
        return {"frontier_loading": loading, "discovery": discovery, "retention": retention,
                "generated_program": found["program_sha256"], "external_review": REVIEW, "received": retained,
                "instrument": found["scope"]["constructor"], "frontier": frontier.provenance(), "sealed": manifest,
                "development": found, "cases": rows,
                "scope": "Cold setup and training charged once. Per-case timings include input, constructing the new program and scoring. Transfer also authenticates the retained operator. External adjudicator costs are reported separately. Model, authoring and human costs unmetered.",
                "approval_authority": False}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--review-file", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(campaign(args.frontier_source, args.review_file), sort_keys=True, indent=2))
