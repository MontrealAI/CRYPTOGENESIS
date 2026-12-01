"""Run, freeze and compare passive research generations under separate review."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
import resource
import shutil
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain
from cryptogenesis.sovereign_pq import Sandbox, export_network_filter

from .fixtures import ROOT, digest, prepare, serialize
from .inventor import METHODS, checked_recipes
from .review import controls, review

SOURCE = Path(__file__).with_name("inventor.py")
NOMINATIONS = SOURCE.with_name("model-nominations.json")
CAPABILITY = {"domain": "passive-public-assurance", "rule": "selection-time-producer-closure"}
WORKER = '''
import json, resource, runpy, sys, time
from contextlib import redirect_stdout
from io import StringIO
import os
assert sorted(os.listdir("/lab")) == ["dossier.json", "inventor.py"]
assert not os.path.exists("/workspace")
start = time.perf_counter_ns()
sys.argv = ["inventor.py", sys.argv[1], "dossier.json"]
with redirect_stdout(StringIO()) as result:
    runpy.run_path("inventor.py", run_name="__main__")
usage = resource.getrusage(resource.RUSAGE_SELF)
print(json.dumps({"programs": json.loads(result.getvalue()),
                  "cost": {"wall_ns": time.perf_counter_ns() - start,
                           "cpu_ns": round((usage.ru_utime + usage.ru_stime) * 1e9),
                           "peak_rss_kib": usage.ru_maxrss}}, sort_keys=True))
'''


def construct(specifications, arm, nominations, *, policy=None):
    hypotheses = nominations["direct" if arm == "direct-model" else "structured"]["recipes"]
    if hypotheses.keys() != {task["family"] for task in specifications}:
        raise ValueError("the nomination family list does not match the study scope")
    for cases in hypotheses.values():
        checked_recipes(cases)
    public = [{**task, "recipes": hypotheses[task["family"]]} for task in specifications]
    if policy is not None:
        for task in public:
            task["policy"] = policy
    raw = serialize(public)
    with TemporaryDirectory(prefix="passive-rsi-") as folder, TemporaryFile() as policy:
        workspace = Path(folder)
        shutil.copyfile(SOURCE, workspace / SOURCE.name)
        (workspace / "dossier.json").write_bytes(raw)
        export_network_filter(policy.fileno())
        sandbox = Sandbox(workspace, policy, read_only_workspace=True)
        start = perf_counter_ns()
        sandbox.probe()
        output = sandbox.run(".", ["python3", "-IB", "-c", WORKER, arm], timeout=30)
        wall = perf_counter_ns() - start
    result = json.loads(output)
    if result.keys() != {"programs", "cost"} or len(result["programs"]) != len(specifications):
        raise ValueError("incomplete candidate batch")
    return result["programs"], {"constructor": result["cost"], "isolated_wall_ns": wall,
                                "public_input_bytes": len(raw), "worker_output_bytes": len(output.encode()),
                                "public_input_sha256": digest(raw),
                                "programs_sha256": digest(serialize(result["programs"]))}


def summarize(cells):
    sums = {key: sum(row[key] for row in cells)
            for key in ("correct", "abstentions", "errors", "false_support", "units", "blocked", "failed_nominations")}
    return {**sums, "complete_cells": sum(row["accepted"] for row in cells),
            "maximum_units": max(row["maximum_units"] for row in cells),
            "coverage": {family: sum(row["accepted"] for row in cells if row["family"] == family)
                         for family in sorted({row["family"] for row in cells})}}


def run(frontier_source, out):
    start = perf_counter_ns()
    dossiers, fixture_seal = prepare()
    public = [task for task, _ in dossiers]
    nominations_raw = NOMINATIONS.read_bytes()
    nominations = json.loads(nominations_raw)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    frontier = connect(frontier_source)
    with ThreadPoolExecutor(max_workers=len(METHODS)) as workers:
        futures = {arm: workers.submit(construct, public, arm, nominations) for arm in METHODS}
        compiled = {arm: futures[arm].result() for arm in METHODS}

    # Holdouts and the reviewer remain outside every worker. Persist the
    # proposal commitments before the controller releases any test result.
    artifact = {"path": str(SOURCE.relative_to(ROOT)), "sha256": digest(SOURCE.read_bytes())}
    inputs = {arm: cost for arm, (_, cost) in compiled.items()}
    frozen = retain(out / "records", {"artifacts": inputs, "fixture": fixture_seal["fixtures_sha256"],
                                       "author_inputs": digest(nominations_raw), "inventor": artifact})
    controller_start = perf_counter_ns()
    checked = {}
    records = {}
    for arm, (programs, _) in compiled.items():
        cells = [review(task, program, withheld) for program, (task, withheld) in zip(programs, dossiers, strict=True)]
        checked[arm] = summarize(cells)
        records[arm] = {"programs": programs, "cells": cells}
    rejects = controls(next(task for task in public if task["profile"] == "delayed"))
    qualification_ns = perf_counter_ns() - controller_start

    evidence = {"freeze": frozen, "rows": checked, "negative_controls": rejects,
                "production_authority": False}
    verification = retain(out / "records", evidence)
    index = frontier.evidence_index("autogenesis-rsi-frozen-controller")
    experiment = [{"id": arm, "priority": 1, "dependencies": {"programs": cost["programs_sha256"],
                    "review": verification}, "spec": {"arm": arm}} for arm, cost in inputs.items()]
    outcome = frontier.successor_select(index, experiment, len(experiment),
                                        lambda spec: {"accepted": True, "scope": "recorded measured disposition",
                                                      "result": checked[spec["arm"]]})
    if outcome["unresolved"] or outcome["verification_calls"] != len(METHODS):
        raise ValueError("successor registry did not bind every measured arm")
    g2, g1, exact = (checked[method] for method in ("G2", "G1", "exact"))
    improved = g2["complete_cells"] > g1["complete_cells"] and g2["errors"] <= g1["errors"]
    retain_start = perf_counter_ns()
    retained = None
    if improved and not g2["errors"]:
        scope = {**CAPABILITY, "fixture_sha256": fixture_seal["fixtures_sha256"]}
        retained = frontier.retention.store(out / "flywheel", {
            "instrument": artifact, "applicability": {
                "schema_version": 1, "conditions": scope,
                "assumptions": ["A declared finite set of passive producers and a fixed protected review."],
                "uncertainty": "Improvement over the ordered predecessor in a controlled availability experiment.",
                "failures": [],
            },
            "generative_operator": {"language": "PassiveEvidencePlanner", "program": {
                "method": "G2", "scope": "selection-time costed closure", "governance": False,
            }},
            "provenance": frontier.provenance(),
            "verification": {"status": "verified-in-scope", "receipt_sha256": verification},
            "costs": inputs["G2"]["constructor"], "exposure": [], "supersedes": [],
        })
        recalled = frontier.retention.retrieve(out / "flywheel",
                                               {"schema_version": 1, "conditions": scope}, ROOT)
        if not any(row["id"] == retained for row in recalled["records"]):
            raise ValueError("retained research method failed exact retrieval")
    retain_ns = perf_counter_ns() - retain_start
    graph = frontier.graph({
        "objective": "Discover affordable offline assurance distinctions",
        "workshop": {"uncertainty": "Can a bounded successor overcome unavailable evidence producers?",
                     "routes": list(METHODS), "sources": [{"title": name} for name in fixture_seal["sources"]],
                     "case_ids": list(METHODS)},
        "artifacts": {"inventor": artifact, "review": {"sha256": verification}},
        "verification": {"checks": [{"passed": checked[arm]["errors"] == 0} for arm in METHODS]},
        "spec": {"inherited_capability": frozen},
    }, {"status": "verified-qualification-only"}, [])
    summary = {
        "schema": "cryptogenesis.autogenesis-rsi.v1", "fixture": fixture_seal,
        "arms": checked, "costs": inputs, "controller_wall_ns": qualification_ns, "retention_wall_ns": retain_ns,
        "whole_wall_ns": perf_counter_ns() - start,
        "controller_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "host": {"system": platform.system(), "architecture": platform.machine()},
        "nomination_sha256": digest(nominations_raw), "provenance": frontier.provenance(), "graph": graph,
        "freeze_receipt": frozen, "verification_receipt": verification, "retained_method": retained,
        "hypotheses": {"G2_more_complete_cells_than_G1_without_more_errors": improved,
                       "G2_more_complete_cells_than_exact": g2["complete_cells"] > exact["complete_cells"],
                       "autonomous_recursive_improvement_established": False},
        "negative_controls": rejects, "production_authority": False,
    }
    (out / "qualification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out / "replay.json").write_bytes(serialize(records))
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.frontier_source, args.output)
    print(args.output / "qualification.json")


if __name__ == "__main__":
    main()
