"""Compare a compiled cost audit with a full exact conventional audit."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from cryptogenesis.cost_coverage import read_case
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, sha256

from .cost_method import METHOD
from .readiness_gate import ROOT, _isolation, _phase, _sandbox, _total


WORKER = "qualification/cost_method.py"
REVIEW = "cryptogenesis/cost_coverage.py"
CONTRACT = "qualification/emergence_cost_freeze.json"
PRIOR = "evidence/emergence-readiness.json"
PRIOR_PIN = "0741e8cb76523be5b6587433ad1e8cb61b8ffeaa5465874b42894605f9cd78da"
OPERATOR = {"operation": "cost-coverage-audit", "instrument": METHOD, "authority": "advisory"}
PILOT = "qualification/emergence_cost_pilot.json"
PILOT_PIN = "1bfe05f4f7e871db521729aca6ae50847d41eb6c87979fd49d8d73e991b987a7"


def _phase_pair(path, pin, frontier, state, arm):
    state.mkdir(mode=0o700, parents=True)
    worker = _sandbox(path, frontier, state)
    mount = worker.index("--chdir")
    worker[mount:mount] = ["--ro-bind", str(ROOT / WORKER), "/code/" + WORKER]
    isolation, isolation_cost = _isolation(worker)
    input_scope = ("--input", "/case.json", "--expected-sha256", pin)
    output, construction = _phase([
        *worker, "-m", "qualification.cost_method", *input_scope,
        "--arm", arm, "--metrics", "/output/metrics.json",
    ])
    (state / "result.json").write_bytes(canonical(output))
    review, acceptance = _phase([
        *_sandbox(path, frontier, state, verify=True), "-m", "cryptogenesis.cost_coverage",
        *input_scope, "--proposed", "/result.json",
    ])
    if not review["verified"] or review["result_sha256"] != sha256(canonical(output)):
        raise ValueError("the separate cost verifier did not accept the constructed result")
    return {"input_sha256": pin, "result": output, "review": review, "isolation": isolation,
            "metrics": loads(read_bounded(state / "metrics.json", 32 * 1024)),
            "cost": {"namespace": isolation_cost, "construction": construction, "independent_review": acceptance}}


def _cases(values):
    if not 1 <= len(values) <= 6:
        raise ValueError("supply one to six independent case files")
    cases = []
    for value in values:
        raw, separator, pin = value.rpartition("=")
        if not raw or not separator or pin == PILOT_PIN or any(old == pin for _, old in cases):
            raise ValueError("each held-out must specify a distinct PATH=SHA256 outside the pilot")
        path = Path(raw).resolve(strict=True)
        read_case(path, pin)
        cases.append((path, pin))
    return cases


def qualify(cases, frontier_path, state):
    prior = read_bounded(ROOT / PRIOR, 64 * 1024)
    if sha256(prior) != PRIOR_PIN or not loads(prior).get("adverse_results"):
        raise ValueError("the earlier exact metering failure evidence differs from the adopted observation")
    frontier = connect(frontier_path)
    sources = {path: sha256(read_bounded(ROOT / path, 64 * 1024)) for path in (WORKER, REVIEW, CONTRACT)}
    scope = {"builder": sources[WORKER], "reviewer": sources[REVIEW], "contract": sources[CONTRACT],
             "past_evidence": PRIOR_PIN, "upstream": sha256(canonical(frontier.provenance()))}
    modes = ("compiled", "exact")
    experiments = [{"id": arm, "priority": int(arm == "compiled"),
                    "spec": {"arm": arm, "pilot": PILOT_PIN}, "dependencies": scope} for arm in modes]

    def run_pilot(spec):
        arm = spec["arm"]
        row = _phase_pair(ROOT / PILOT, spec["pilot"], frontier_path, state / ("pilot-" + arm), arm)
        return {**row, "accepted": row["review"]["verified"]}

    result = frontier.successor_select(frontier.evidence_index("cost-observation-research"), experiments,
                                       len(modes), run_pilot)
    pilots = {row["id"]: row["result"] for row in result["outcomes"]}
    if (set(pilots) != set(modes) or result["verification_calls"] != len(modes) or result["unresolved"]
            or pilots["compiled"]["result"] != pilots["exact"]["result"]):
        raise ValueError("compiled and exact cost experiment pilots disagree")
    review_pin = retain(state / "reviews", {"source": scope, "verified": True,
                                          "result_sha256": pilots["compiled"]["review"]["result_sha256"]})
    graph = frontier.graph({
        "objective": "Qualify performance research before crediting a reported reduction",
        "workshop": {"uncertainty": "Can overlapping meters and missing phases reverse a reported gain?",
                     "routes": ["compiled containment", "conventional exact interval search"],
                     "sources": [{"title": "Recorded namespace CPU undercount and corrected measurement"}],
                     "case_ids": [PILOT_PIN]},
        "artifacts": {"cost-comparison": {"sha256": pilots["compiled"]["review"]["result_sha256"]}},
        "verification": {"checks": [{"passed": True}]}, "spec": {"scope": scope},
    }, {"status": "independently replayed finite model"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    graph_pin = retain(state / "graphs", graph)
    before_wall, before_cpu = perf_counter_ns(), process_time_ns()
    cap_id = frontier.retention.store(state / "flywheel", {
        "instrument": {"path": WORKER, "sha256": sources[WORKER]},
        "applicability": {"schema_version": 1, "conditions": scope,
                          "assumptions": ["A component is exclusive and every named meter is additive."],
                          "uncertainty": "Meter coverage must be independently justified.", "failures": []},
        "generative_operator": {"language": "bounded-cost-qualification", "program": OPERATOR},
        "provenance": {"upstream": frontier.provenance()},
        "verification": {"status": "verified-in-scope", "receipt_sha256": review_pin},
        "costs": {"authority": "advisory"}, "exposure": [], "supersedes": [],
    })
    inherited = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    records = [row["record"] for row in inherited["records"] if row["id"] == cap_id]
    if (len(records) != 1 or records[0]["generative_operator"]["program"] != OPERATOR
            or records[0]["verification"]["receipt_sha256"] != review_pin):
        raise ValueError("further-generation capability exceeded its source-bound retention scope")
    retention_cost = {"elapsed_ns": perf_counter_ns() - before_wall, "host_cpu_ns": process_time_ns() - before_cpu}
    evaluated = {mode: [] for mode in modes}
    for index, (path, pin) in enumerate(cases, start=1):
        for arm in modes:
            evaluated[arm].append(_phase_pair(path, pin, frontier_path, state / f"heldout-{index}-{arm}", arm))
        if evaluated["compiled"][-1]["result"] != evaluated["exact"][-1]["result"]:
            raise ValueError("compiled cost judgment did not match exact replay")
    return {"schema": "cryptogenesis.cost-method-qualification.v1", "source": scope, "pilot": pilots,
            "retained": cap_id, "graph_sha256": graph_pin, "verification_sha256": review_pin,
            "heldout": evaluated, "retention_cost": retention_cost, "approval_authority": False,
            "arm_totals": {arm: _total([pilots[arm], *evaluated[arm]], retention_cost if arm == "compiled" else None)
                           for arm in modes}}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[], metavar="PATH=SHA256")
    parser.add_argument("--frontier-source", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        with TemporaryDirectory(prefix="cost-observation-") as folder:
            output = qualify(_cases(args.case), args.frontier_source.resolve(), Path(folder))
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"further-generation measurement: {error.stderr.decode()}\n")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"further-generation measurement: {error}\n")
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
