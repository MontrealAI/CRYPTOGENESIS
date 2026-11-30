"""Compare five bounded research methods under the same defensive evidence budget."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

from cryptogenesis.codec import canonical, loads
from cryptogenesis.continuity_research import ARMS, TASK_SCHEMA, Task, Worlds, make_judgment, verify_judgment
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "cryptogenesis/continuity_research.py"
POLICY = {
    "objective": "Reach an evidence-supported defensive decision under the declared budget.",
    "guardrail": "Every opinion must agree with the independent enumeration and the sealed fixture observations.",
    "comparison": "Maximize resolved cases, then minimize declared evidence units spent across the suite.",
    "scope": "Finite read-only Boolean evidence tasks with complete declared alternatives.",
}
CONTROL_NAMES = {
    "direct": "Static requirement-frequency engineering checklist ranked by evidence cost.",
    "specialist": "Exact conventional budgeted decision tree, optimizing solved assignments and evidence units.",
    "unchanged": "Pinned fixed-priority selector and exact evidence index, consuming the available check budget.",
    "adaptive": "Conditional outcome-pair elimination per evidence unit with a verified stopping rule.",
    "ablated": "The candidate's stopping rule with fixed task priorities instead of adaptive ranking.",
}


def source_identity(frontier):
    return {
        "instrument": sha256(read_bounded(ROOT / INSTRUMENT, 65536)),
        "benchmark": sha256(read_bounded(Path(__file__), 65536)),
        "frontier_revision": frontier.provenance()["revision"],
        "policy": sha256(canonical(POLICY)),
        "contract": TASK_SCHEMA,
    }


def load_suite(path, expected=None):
    data = read_bounded(path, 256 * 1024)
    digest = sha256(data)
    if expected is not None and expected != digest:
        raise ValueError("research suite does not match the expected SHA-256")
    suite = loads(data)
    if (type(suite) is not dict or set(suite) != {"cases"} or type(suite["cases"]) is not list
            or not 1 <= len(suite["cases"]) <= 32):
        raise ValueError("research suite requires 1–32 distinct cases")
    rows, ids, workload_ids = [], set(), set()
    for row in suite["cases"]:
        if type(row) is not dict or set(row) != {"task", "facts"}:
            raise ValueError("each case must have a task and separate evidence fixtures")
        task = Task.read(row["task"])
        facts = row["facts"]
        if (type(facts) is not dict or facts.keys() != dict(task.checks).keys()
                or any(type(value) is not bool for value in facts.values())):
            raise ValueError("fixture evidence must cover exactly the task's evidence checks")
        identity = workload_identity(task)
        if task.identity in ids or identity in workload_ids:
            raise ValueError("repeated defensive task")
        ids.add(task.identity)
        workload_ids.add(identity)
        rows.append((task, facts))
    return rows, digest


def workload_identity(task):
    # The logical workload is invariant to display IDs and input row order.
    shape = {
        "checks": [list(check) for check in sorted(task.checks)],
        "requirements": sorted(sorted(sorted(term) for term in routes) for _name, routes in task.requirements),
    }
    return sha256(canonical(shape))


def execute_arm(task, observe, arm, frontier, method):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    observations, calls, remaining = {}, [], task.budget
    model = Worlds(task)
    connected = arm in ("unchanged", "adaptive", "ablated")
    index = frontier.evidence_index("public-continuity-evidence.v1") if connected else None
    dependencies = {"task": task.sha256, "instrument": method["instrument"], "policy": method["policy"]}
    worlds = model.universe
    while arm == "unchanged" or model.verdict(worlds) == "needs-evidence":
        eligible = model.inspect(worlds, remaining, arm)
        if not eligible:
            break
        if index is not None:
            actions = [
                {"id": name, "priority": len(eligible) - rank, "spec": {"check": name}, "dependencies": dependencies}
                for rank, name in enumerate(eligible)
            ]
            result = frontier.successor_select(index, actions, 1, lambda spec: {
                "accepted": True, "measured_value": observe(spec["check"]),
            })
            if len(result["outcomes"]) != 1 or result["verification_calls"] != 1:
                raise ValueError("expected exactly one fresh evidence check")
            action = result["outcomes"][0]
            selected, value = action["id"], action["result"]["measured_value"]
        else:
            selected = eligible[0]
            value = observe(selected)
        if type(value) is not bool:
            raise ValueError("the observation provider returned an invalid value")
        observations[selected] = value
        calls.append(selected)
        remaining -= model.costs[selected]
        worlds = model.observed(observations)
    return {
        "certificate": make_judgment(task, model, observations),
        "selected_checks": calls,
        "elapsed_ns": time.perf_counter_ns() - wall,
        "process_cpu_ns": time.process_time_ns() - cpu,
    }


def compare(cases, frontier, method):
    outcomes = {}
    totals = {arm: {"units": 0, "resolved": 0, "checks": 0, "qualification_reads": 0,
                    "execution_ns": 0, "cpu_ns": 0, "qualification_ns": 0} for arm in ARMS}
    for task, facts in cases:
        decisions = {}
        for arm in ARMS:
            visited = set()

            def observe(name):
                if name in visited:
                    raise ValueError("a research arm attempted to reread a fixture")
                visited.add(name)
                return facts[name]

            result = execute_arm(task, observe, arm, frontier, method)
            if visited != set(result["selected_checks"]):
                raise ValueError("selected evidence differs from actual calls")
            judgment = result["certificate"]
            verifier_started = time.perf_counter_ns()
            verdict = verify_judgment(task, judgment, facts.__getitem__)
            qualification_ns = time.perf_counter_ns() - verifier_started
            counts = totals[arm]
            counts["units"] += judgment["units"]
            counts["resolved"] += verdict != "needs-evidence"
            counts["checks"] += len(visited)
            counts["qualification_reads"] += len(judgment["observations"])
            counts["execution_ns"] += result["elapsed_ns"]
            counts["cpu_ns"] += result["process_cpu_ns"]
            counts["qualification_ns"] += qualification_ns
            decisions[arm] = result
        verdicts = {result["certificate"]["verdict"] for result in decisions.values()} - {"needs-evidence"}
        if len(verdicts) > 1:
            raise ValueError("research arms reached incompatible judgments")
        outcomes[task.identity] = decisions
    scores = {arm: (row["resolved"], -row["units"]) for arm, row in totals.items()}
    best = max(scores.values())
    return {
        "cases": outcomes, "metrics": totals, "best_measured_arms": [arm for arm in ARMS if scores[arm] == best],
        "adaptive_vs_specialist": ("ahead" if scores["adaptive"] > scores["specialist"] else
                                    "tied" if scores["adaptive"] == scores["specialist"] else "behind"),
        "all_judgments_checked": True,
    }


def retain_method(state, frontier, scope, lesson):
    return frontier.retention.store(state / "flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": scope["instrument"]},
        "applicability": {
            "schema_version": 1, "conditions": scope, "assumptions": [POLICY["scope"]],
            "uncertainty": "Probe values and requirement completeness need independent support for field use.",
            "failures": [],
        },
        "generative_operator": {"language": "BooleanEvidenceSelection", "program": {"strategy": "adaptive"}},
        "provenance": {"frontier": frontier.provenance(), "generation": "development"},
        "verification": {"status": "verified-in-scope", "receipt_sha256": lesson},
        "costs": {"deployment_authority": "none"}, "exposure": [], "supersedes": [],
    })


def reopen_method(state, frontier, scope, receipt, cases):
    recovered = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    selected = [item["record"] for item in recovered["records"] if item["id"] == receipt]
    if len(selected) != 1:
        raise ValueError("retained method is absent or its source and scope differ")
    lesson = selected[0]["verification"]["receipt_sha256"]
    development = retained(state / "studies", lesson)
    if (development["phase"] != "develop" or development["source_identity"] != scope
            or set(development["workload_identities"]) & {workload_identity(task) for task, _facts in cases}):
        raise ValueError("successor task overlaps the development workload or its frozen source has changed")
    changed = {**scope, "instrument": "0" * 64}
    obsolete = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": changed}, ROOT)
    if any(item["id"] == receipt for item in obsolete["records"]):
        raise ValueError("changed instrument scope unexpectedly reused the retained method")
    return lesson


def experiment_graph(frontier, scope, phase, cases, parent):
    return frontier.graph({
        "objective": POLICY["objective"],
        "workshop": {"uncertainty": "Which evidence checks can settle the decision under the shared cap?",
                     "routes": list(CONTROL_NAMES.values()), "sources": [{"title": scope["frontier_revision"]}],
                     "case_ids": [task.identity for task, _facts in cases]},
        "artifacts": {"research-method": {"sha256": scope["instrument"]}, "contract": {"sha256": scope["policy"]}},
        "verification": {"checks": [{"passed": True} for _case in cases]},
        "spec": {"inherited_capability": parent} if parent else {},
    }, {"status": "admitted", "phase": phase}, [])


def execute(phase, suite, state, frontier_source, *, expected=None, inherited=None):
    started = time.perf_counter_ns()
    if phase not in ("develop", "evaluate") or (phase == "evaluate") != (inherited is not None):
        raise ValueError("successor evaluation requires a retained method receipt")
    frontier = connect(frontier_source)
    scope = source_identity(frontier)
    state = Path(state)
    cases, suite_digest = load_suite(suite, expected)
    parent = reopen_method(state, frontier, scope, inherited, cases) if inherited is not None else None
    setup = time.perf_counter_ns() - started
    comparisons = compare(cases, frontier, scope)
    graph = experiment_graph(frontier, scope, phase, cases, inherited)
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    report = {
        "schema": "cryptogenesis.continuum-research.v1", "phase": phase, "suite_sha256": suite_digest,
        "source_identity": scope, "policy": POLICY, "methods": CONTROL_NAMES,
        "workload_identities": [workload_identity(task) for task, _facts in cases],
        "common_setup_ns": setup, "wall_before_retention_ns": time.perf_counter_ns() - started,
        "production_authority": False, "development_receipt": parent, "inherited_method_receipt": inherited,
        "graph_sha256": retain(state / "graphs", graph), **comparisons,
    }
    retain_started = time.perf_counter_ns()
    receipt = retain(state / "studies", report)
    if phase == "develop":
        report["retained_method_receipt"] = retain_method(state, frontier, scope, receipt)
    return {"study_receipt": receipt, "report": report, "record_persistence_ns": time.perf_counter_ns() - retain_started}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("develop", "evaluate"), required=True)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--expected-suite-sha256")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--method-receipt")
    args = parser.parse_args(argv)
    print(json.dumps(execute(args.phase, args.suite, args.state, args.frontier_source,
                             expected=args.expected_suite_sha256, inherited=args.method_receipt),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
