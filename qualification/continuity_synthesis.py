"""Construct and qualify read-only continuity instruments with a frozen search policy."""

from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path
import time

from cryptogenesis.codec import canonical, loads
from cryptogenesis.continuity_program import ORDERS, compile_program, conventional_program, descriptor, execute_program
from cryptogenesis.continuity_program import validate_program
from cryptogenesis.continuity_research import Task
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256
from qualification.continuum_research import workload_identity


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "cryptogenesis/continuity_program.py"
METHOD = "cryptogenesis.continuity-constructor-freeze.v1"
CATALOG = {f"{order}-{width}": descriptor(order, width) for width in (1, 2, 3) for order in ORDERS}
FIRST = tuple(name for name, strategy in CATALOG.items() if strategy["width"] == 1)
ARMS = {
    "direct": ("direct-1",),
    "specialist": ("specialist",),
    "unchanged": ("adaptive-1",),
    "initial-constructor": FIRST,
    "expanded-constructor": tuple(CATALOG),
}
CONTRACT = {
    "input": "Typed Boolean requirements and declared read-only observation costs; no observations or target program.",
    "decision": "Maximize safely resolved assignments, then minimize total evidence units.",
    "guardrails": ["Every terminal assertion holds for every matching assignment.",
                   "No path repeats a check or exceeds the declared evidence budget."],
    "retention": "Constructor search shortlist and authenticated scope only. Revalidate each generated program.",
}


def scope_identity(frontier):
    files = (INSTRUMENT, "cryptogenesis/continuity_research.py", "qualification/continuum_research.py",
             "qualification/continuity_synthesis.py")
    return {
        "source": sha256(canonical({name: sha256(read_bounded(ROOT / name, 131072)) for name in files})),
        "instrument": sha256(read_bounded(ROOT / INSTRUMENT, 131072)),
        "upstream": sha256(canonical(frontier.provenance())),
        "contract": sha256(canonical(CONTRACT)),
    }


def read_tasks(path, expected=None):
    contents = read_bounded(path, 256 * 1024)
    digest = sha256(contents)
    if expected is not None and digest != expected:
        raise ValueError("task suite differs from the reviewer pin")
    data = loads(contents)
    if type(data) is not list or not 1 <= len(data) <= 16:
        raise ValueError("expected 1–16 distinct defensive continuity tasks")
    tasks = tuple(Task.read(item) for item in data)
    if len({workload_identity(t) for t in tasks}) != len(tasks) or len({t.identity for t in tasks}) != len(tasks):
        raise ValueError("repeated defensive continuity task")
    return tasks, digest


def check_method(task, name):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    if name == "specialist":
        program, states = conventional_program(task)
    else:
        program, states = compile_program(task, CATALOG[name])
    checked = validate_program(task, program)
    return {"accepted": True, "program": program, "validation": checked, "construction_states": states,
            "wall_ns": time.perf_counter_ns() - wall, "cpu_ns": time.process_time_ns() - cpu}


def score(result):
    observed = result["validation"]
    return observed["resolved"], -observed["evidence_units"]


def run_constructor(task, names, frontier, scope, state, *, connected):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    if connected:
        index = frontier.evidence_index("continuity-program-constructor")
        checks = [{"id": name, "priority": len(names) - offset, "spec": {"method": name, "task": task.sha256},
                   "dependencies": scope} for offset, name in enumerate(names)]
        report = frontier.successor_select(index, checks, len(checks), lambda spec: check_method(task, spec["method"]))
        if report["verification_calls"] != len(names) or report["unresolved"]:
            raise ValueError("constructor did not qualify every selected method")
        rows = {item["id"]: item["result"] for item in report["outcomes"]}
    else:
        rows = {name: check_method(task, name) for name in names}
    winner = max(rows, key=lambda name: score(rows[name]))
    # Preserve alternative candidates and adverse observations in the source-bound record.
    alternatives = {name: {key: row[key] for key in ("validation", "construction_states", "wall_ns", "cpu_ns")}
                    for name, row in rows.items()}
    alternatives_receipt = retain(state / "alternatives", alternatives)
    program_receipt = retain(state / "programs", rows[winner]["program"])
    return {
        "tasks": 1, "winner": winner, "alternatives_receipt": alternatives_receipt, "program_receipt": program_receipt,
        **rows[winner]["validation"], "candidates_qualified": len(rows),
        "qualified_assignments": sum(row["validation"]["assignments"] for row in rows.values()),
        "construction_states": sum(row["construction_states"] for row in rows.values()),
        "wall_ns": time.perf_counter_ns() - wall, "cpu_ns": time.process_time_ns() - cpu, "alternatives": alternatives,
    }


def shortlist(research):
    """Find the smallest catalog subset retaining every development optimum."""
    ties = []
    for task in research:
        plans = task["alternatives"]
        best = max(score(row) for row in plans.values())
        ties.append({name for name, row in plans.items() if score(row) == best})
    for size in range(1, len(CATALOG) + 1):
        for proposed in combinations(CATALOG, size):
            if all(set(proposed) & matches for matches in ties):
                return proposed
    raise ValueError("development program search produced no accepted candidate")


def flywheel(state, frontier, scope, digest, selected):
    return frontier.retention.store(state / "flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": scope["instrument"]},
        "applicability": {
            "schema_version": 1, "conditions": scope, "assumptions": [CONTRACT["input"]],
            "uncertainty": "Specialized evidence or task inadequacy can change the authorization conclusion.",
            "failures": [],
        },
        "generative_operator": {"language": "ContinuityCandidateSearch", "program": {"search": list(selected)}},
        "provenance": {"upstream": frontier.provenance()},
        "verification": {"status": "verified-in-scope", "receipt_sha256": digest},
        "costs": {"authority": "advisory"},
        "exposure": [],
        "supersedes": [],
    })


def train(tasks, suite_digest, state, frontier, scope):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    research = [run_constructor(task, tuple(CATALOG), frontier, scope, state, connected=True) for task in tasks]
    chosen = shortlist(research)
    method = {
        "schema": METHOD, "suite_sha256": suite_digest, "scope": scope, "shortlist": list(chosen),
        "workloads": [workload_identity(task) for task in tasks], "research": research,
        "construction_states": sum(row["construction_states"] for row in research),
        "qualified_assignments": sum(row["qualified_assignments"] for row in research),
        "candidates_qualified": sum(row["candidates_qualified"] for row in research),
        "wall_ns": time.perf_counter_ns() - wall, "cpu_ns": time.process_time_ns() - cpu,
    }
    method_receipt = retain(state / "freezes", method)
    capability = flywheel(state, frontier, scope, method_receipt, chosen)
    return {"method_receipt": method_receipt, "retained_capability": capability, "method": method}


def recover(tasks, state, frontier, scope, method_receipt):
    method = retained(state / "freezes", method_receipt)
    if (method["schema"] != METHOD or method["scope"] != scope
            or any(workload_identity(task) in method["workloads"] for task in tasks)):
        raise ValueError("retained constructor scope changed or overlaps its development workloads")
    recovered = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    matches = [row for row in recovered["records"] if row["record"]["verification"]["receipt_sha256"] == method_receipt]
    if len(matches) != 1 or matches[0]["record"]["generative_operator"]["program"] != {"search": method["shortlist"]}:
        raise ValueError("Flywheel did not recover the exact frozen search policy")
    return method, matches[0]["id"]


def experiment_graph(tasks, scope, method_receipt, capability, frontier):
    graph = frontier.graph({
        "objective": CONTRACT["decision"],
        "workshop": {"uncertainty": "Will an inherited search subset preserve fresh program quality?",
                     "routes": [name.replace("-", " ") for name in ARMS] + ["meta shortlist", "ablation"],
                     "sources": [{"title": "Pinned FRONTIER constructor adapter"}],
                     "case_ids": [task.identity for task in tasks]},
        "artifacts": {"frozen-method": {"sha256": method_receipt}, "program-checker": {"sha256": scope["source"]}},
        "verification": {"checks": [{"passed": True} for task in tasks]},
        "spec": {"inherited_capability": capability},
    }, {"status": "admitted"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    return graph


def evaluate(tasks, suite_digest, state, frontier, scope, method_receipt):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    method, capability = recover(tasks, state, frontier, scope, method_receipt)
    arms = {**ARMS, "meta-shortlist": tuple(method["shortlist"]),
            "ablation": tuple(CATALOG)[:len(method["shortlist"])]}
    details = {
        task.identity: {
            arm: run_constructor(task, names, frontier, scope, state,
                                 connected=arm not in {"direct", "specialist"})
            for arm, names in arms.items()
        }
        for task in tasks
    }
    measured = ("assignments", "resolved", "evidence_units", "construction_states", "qualified_assignments",
                "candidates_qualified", "wall_ns", "cpu_ns")
    totals = {arm: {key: sum(result[arm][key] for result in details.values()) for key in measured} for arm in arms}
    totals["meta-shortlist"]["training_included"] = {
        key: value + method[key] for key, value in totals["meta-shortlist"].items() if key in method
    }
    graph_receipt = retain(state / "graphs", experiment_graph(tasks, scope, method_receipt, capability, frontier))
    report = {
        "schema": "cryptogenesis.continuity-constructor-benchmark.v1", "task_suite_sha256": suite_digest,
        "scope": scope, "frozen_method": method_receipt, "inherited_capability": capability, "graph": graph_receipt,
        "contract": CONTRACT, "methods": {arm: list(names) for arm, names in arms.items()},
        "results": details, "totals": totals,
        "selection": {
            "expanded_vs_initial": {key: totals["expanded-constructor"][key] - totals["initial-constructor"][key]
                                    for key in ("resolved", "evidence_units", "qualified_assignments")},
            "shortlist_vs_expanded": {key: totals["meta-shortlist"][key] - totals["expanded-constructor"][key]
                                     for key in ("resolved", "evidence_units", "qualified_assignments")},
        },
        "wall_ns": time.perf_counter_ns() - wall, "cpu_ns": time.process_time_ns() - cpu,
        "qualification": "Every emitted program passed independent exhaustive validation of its task.",
        "production_authority": False,
    }
    return {"receipt": retain(state / "benchmarks", report), "report": report}


def launch(args):
    task = Task.read(loads(read_bounded(args.task, 65536)))
    artifact = retained(args.state / "programs", args.program_receipt)
    facts = loads(read_bounded(args.observations, 8192))
    costs = dict(task.checks)
    if type(facts) is not dict or facts.keys() - costs.keys() or any(type(value) is not bool for value in facts.values()):
        raise ValueError("observation keys and Boolean values must belong to the task")

    def observe(name):
        if name not in facts:
            raise ValueError(f"provide an independently checked observation for {name}")
        return facts[name]

    return execute_program(task, artifact, observe)


def main(argv=None):
    started = time.perf_counter_ns()
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("train", "evaluate"):
        part = subparsers.add_parser(command)
        part.add_argument("--state", type=Path, required=True)
        part.add_argument("--suite", type=Path, required=True)
        part.add_argument("--expected-suite-sha256")
        part.add_argument("--frontier-source", type=Path, required=True)
        if command == "evaluate":
            part.add_argument("--method-receipt", required=True)
    run = subparsers.add_parser("run")
    run.add_argument("--state", type=Path, required=True)
    run.add_argument("--task", type=Path, required=True)
    run.add_argument("--observations", type=Path, required=True)
    run.add_argument("--program-receipt", required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        output = launch(args)
    else:
        frontier = connect(args.frontier_source)
        scope = scope_identity(frontier)
        tasks, digest = read_tasks(args.suite, args.expected_suite_sha256)
        if args.command == "train":
            output = train(tasks, digest, args.state, frontier, scope)
        else:
            output = evaluate(tasks, digest, args.state, frontier, scope, args.method_receipt)
    output["process_elapsed_ns_before_output"] = time.perf_counter_ns() - started
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
