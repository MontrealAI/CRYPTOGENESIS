"""Select and qualify an exact, proof-pruned defensive constructor."""

from __future__ import annotations

import argparse
from functools import cache
import json
from pathlib import Path
import time

from cryptogenesis.codec import canonical, loads
from cryptogenesis.continuity_program import compile_program, conventional_program, serialize, validate_program
from cryptogenesis.continuity_research import Worlds
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256
from qualification.continuity_synthesis import CATALOG, read_tasks, scope_identity, score
from qualification.continuum_research import workload_identity


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "qualification/continuity_selection.py"
PRIOR = "evidence/continuum-constructor.json"
PRIOR_SHA = "93f2a937ecca1c1f91da8dc46529aa17a631e7fb89df6b5f057e53611a9d24fe"
RECIPES = {
    "influence-direct": ("direct", True, False),
    "influence-adaptive": ("adaptive", True, False),
    "bound-direct": ("direct", True, True),
    "bound-adaptive": ("adaptive", True, True),
}
CONTRACT = {
    "quality": "Match the exact conventional coverage and declared evidence units for every task.",
    "selection": "Minimize development states, followed by followed branches, across exact recipes.",
    "fresh_gate": "Revalidate each generated program and compare coverage and cost against an independent exact recurrence.",
}


def influence_masks(model):
    """Mark both endpoints of every world pair differing in a decisive observation."""
    result = {}
    for index, name in enumerate(model.ids):
        distance = 1 << index
        positive = model.qualifying & model.true[name]
        negative = model.qualifying & (model.universe ^ model.true[name])
        paired = negative ^ (positive >> distance)
        result[name] = paired | (paired << distance)
    return result


def construct(task, recipe):
    """Produce an exact decision graph, pruning only with semantic bounds."""
    order, use_influence, use_bound = recipe
    model = Worlds(task)
    masks = influence_masks(model) if use_influence else {}
    counts = {"states": 0, "options_considered": 0, "branches_followed": 0, "irrelevant_pruned": 0,
              "cost_bound_pruned": 0}

    @cache
    def solve(worlds, budget):
        counts["states"] += 1
        verdict = model.verdict(worlds)
        population = worlds.bit_count()
        if verdict != "needs-evidence":
            return population, 0, verdict
        choices = model.inspect(worlds, budget, order)
        contributions = {name: model.costs[name] * (worlds & masks[name]).bit_count()
                         for name in choices} if use_influence else {}
        required = sum(contributions.values())
        best = (0, 0, verdict)
        for name in choices:
            counts["options_considered"] += 1
            cost = model.costs[name]
            if use_influence and not contributions[name]:
                counts["irrelevant_pruned"] += 1
                continue
            # Each resolved assignment must inspect every remaining variable
            # whose flip changes the verdict. A root costs its full price on
            # all paths. Its overlap with sensitivity is subtracted once.
            if use_bound and best[0] == population:
                units_floor = cost * population + required - contributions[name]
                if units_floor >= -best[1]:
                    counts["cost_bound_pruned"] += 1
                    continue
            counts["branches_followed"] += 1
            yes, no = model.split(worlds, name)
            y_count, y_units, y_tree = solve(yes, budget - cost)
            n_count, n_units, n_tree = solve(no, budget - cost)
            combined = y_count + n_count, y_units + n_units - cost * population
            if combined > best[:2]:
                best = (*combined, (name, n_tree, y_tree))
        return best

    _, _, plan = solve(model.universe, task.budget)
    return serialize(task, plan), counts


def identity(frontier):
    return {**scope_identity(frontier), "selection": sha256(read_bounded(ROOT / SOURCE, 128 * 1024)),
            "acceptance": sha256(canonical(CONTRACT)), "prior": PRIOR_SHA}


def check_plan(task, program, counters, wall, cpu, state):
    evidence = validate_program(task, program)
    return {"accepted": True, "validation": evidence, "cost": counters,
            "program_receipt": retain(state / "programs", program),
            "elapsed_ns": time.perf_counter_ns() - wall, "cpu_ns": time.process_time_ns() - cpu}


def attempt(task, name, state):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    if name == "specialist":
        program, states = conventional_program(task)
        counters = {"states": states}
    elif name in CATALOG:
        program, states = compile_program(task, CATALOG[name])
        counters = {"states": states}
    else:
        recipe = (name.removeprefix("ablation-"), False, False) if name.startswith("ablation-") else RECIPES[name]
        program, counters = construct(task, recipe)
    return check_plan(task, program, counters, wall, cpu, state)


def catalog_run(task, names, frontier, scope, state):
    index = frontier.evidence_index("defensive-constructor-selection")
    experiments = [
        {"id": name, "priority": len(names) - rank, "spec": {"name": name, "task": task.sha256}, "dependencies": scope}
        for rank, name in enumerate(names)
    ]
    result = frontier.successor_select(index, experiments, len(names), lambda spec: attempt(task, spec["name"], state))
    if result["verification_calls"] != len(names) or result["unresolved"]:
        raise ValueError("constructor evaluation failed to complete")
    return {row["id"]: row["result"] for row in result["outcomes"]}


def totals(rows):
    return {
        "assignments": sum(row["validation"]["assignments"] for row in rows),
        "resolved": sum(row["validation"]["resolved"] for row in rows),
        "evidence_units": sum(row["validation"]["evidence_units"] for row in rows),
        "states": sum(row["cost"]["states"] for row in rows),
        "elapsed_ns": sum(row["elapsed_ns"] for row in rows),
        "cpu_ns": sum(row["cpu_ns"] for row in rows),
    }


def train(tasks, suite, frontier, scope, state):
    observations = {
        task.identity: catalog_run(task, ("specialist", *RECIPES), frontier, scope, state) for task in tasks
    }
    exact = [name for name in RECIPES if all(score(row[name]) == score(row["specialist"]) for row in observations.values())]
    if not exact:
        raise ValueError("no proposed selection recipe preserved every measured optimum")
    winner = min(exact, key=lambda name: (
        sum(row[name]["cost"]["states"] for row in observations.values()),
        sum(row[name]["cost"]["branches_followed"] for row in observations.values()),
    ))
    freeze = {
        "schema": "cryptogenesis.continuity-selection-freeze.v1", "suite": suite, "scope": scope, "recipe": winner,
        "workloads": [workload_identity(task) for task in tasks],
        "observations": observations, "cost": totals([row for trial in observations.values() for row in trial.values()]),
    }
    receipt = retain(state / "selection-freezes", freeze)
    capability = frontier.retention.store(state / "selection-flywheel", {
        "instrument": {"path": SOURCE, "sha256": scope["selection"]},
        "applicability": {
            "schema_version": 1, "conditions": scope,
            "assumptions": ["Finite independent Boolean observations and fixed declared costs."],
            "uncertainty": "Fresh tasks require independent program validation and exact comparison.", "failures": [],
        },
        "generative_operator": {"language": "ExactConstructor", "program": {"recipe": winner}},
        "provenance": {"frontier": frontier.provenance()}, "costs": {"authority": "advisory"},
        "verification": {"status": "verified-in-scope", "receipt_sha256": receipt}, "exposure": [], "supersedes": [],
    })
    return {"freeze_receipt": receipt, "capability": capability, "freeze": freeze}


def evaluate(tasks, suite, frontier, scope, state, receipt):
    freeze = retained(state / "selection-freezes", receipt)
    if (freeze["schema"] != "cryptogenesis.continuity-selection-freeze.v1" or freeze["scope"] != scope
            or any(workload_identity(task) in freeze["workloads"] for task in tasks)):
        raise ValueError("frozen selection changed scope or overlaps development tasks")
    applicable = frontier.retention.retrieve(state / "selection-flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    records = [item for item in applicable["records"] if item["record"]["verification"]["receipt_sha256"] == receipt]
    if len(records) != 1 or records[0]["record"]["generative_operator"]["program"] != {"recipe": freeze["recipe"]}:
        raise ValueError("frozen recipe did not survive source-bound recovery")
    prior = read_bounded(ROOT / PRIOR, 128 * 1024)
    if sha256(prior) != PRIOR_SHA:
        raise ValueError("previous shortlist evidence differs from the pinned control")
    previous, = loads(prior)["development"]["selected_catalog"]
    improved = freeze["recipe"]
    ablation = "ablation-" + RECIPES[improved][0]
    names = ("specialist", previous, improved, ablation)
    results = {task.identity: catalog_run(task, names, frontier, scope, state) for task in tasks}
    exact = all(score(row[improved]) == score(row["specialist"]) == score(row[ablation]) for row in results.values())
    costs = {name: totals([row[name] for row in results.values()]) for name in names}
    including_training = {key: costs[improved][key] + freeze["cost"][key]
                          for key in ("assignments", "states", "elapsed_ns", "cpu_ns")}
    graph = frontier.graph({
        "objective": CONTRACT["quality"],
        "workshop": {"uncertainty": "Do pruning bounds reduce search while retaining exact decisions?",
                     "routes": list(names), "sources": [{"title": "Pinned frontier interface and typed continuity tasks"}],
                     "case_ids": [task.identity for task in tasks]},
        "artifacts": {"method": {"sha256": receipt}, "verified-constructor": {"sha256": scope["selection"]}},
        "verification": {"checks": [{"passed": score(row[improved]) == score(row["specialist"])} for row in results.values()]},
        "spec": {"inherited_capability": records[0]["id"]},
    }, {"status": "admitted" if exact else "refuted"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    report = {
        "schema": "cryptogenesis.continuity-selection-result.v1", "suite": suite, "scope": scope,
        "freeze_receipt": receipt, "graph_receipt": retain(state / "selection-graphs", graph),
        "recipe": improved, "conventional": "specialist", "previous_shortlist": previous, "pruning_ablation": ablation,
        "exact_across_every_task": exact, "costs": costs, "improved_including_training": including_training,
        "controls": CONTRACT, "results": results, "authority": "advisory",
    }
    return {"receipt": retain(state / "selection-reports", report), "report": report}


def main(argv=None):
    started = time.perf_counter_ns()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("train", "evaluate"))
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--expected-suite-sha256")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--freeze-receipt")
    args = parser.parse_args(argv)
    if (args.phase == "evaluate") != (args.freeze_receipt is not None):
        parser.error("provide the frozen recipe receipt for evaluation")
    tasks, digest = read_tasks(args.suite, args.expected_suite_sha256)
    upstream = connect(args.frontier_source)
    scope = identity(upstream)
    if args.phase == "train":
        output = train(tasks, digest, upstream, scope, args.state)
    else:
        output = evaluate(tasks, digest, upstream, scope, args.state, args.freeze_receipt)
    output["process_elapsed_ns_before_output"] = time.perf_counter_ns() - started
    print(json.dumps(output, indent=2, sort_keys=True))
    return int(not output.get("report", {}).get("exact_across_every_task", True))


if __name__ == "__main__":
    raise SystemExit(main())
