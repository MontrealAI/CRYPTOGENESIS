"""Compile and independently check portable, read-only continuity programs."""

from __future__ import annotations

from functools import cache
from itertools import product

from .continuity_research import Worlds


PROGRAM_SCHEMA = "cryptogenesis.continuity-program.v1"
ORDERS = ("unchanged", "direct", "adaptive")
VERDICTS = frozenset(("supported", "refuted", "needs-evidence"))


def descriptor(order, width):
    if order not in ORDERS or type(width) is not int or not 1 <= width <= 10:
        raise ValueError("invalid continuity construction method")
    return {"order": order, "width": width}


def serialize(task, tree):
    nodes = []

    @cache
    def append(branch):
        if isinstance(branch, str):
            node = {"verdict": branch}
        else:
            check, no, yes = branch
            node = {"check": check, "false": append(no), "true": append(yes)}
        nodes.append(node)
        return len(nodes) - 1

    root = append(tree)
    return {"schema": PROGRAM_SCHEMA, "task_sha256": task.sha256, "root": root, "nodes": nodes}


def compile_program(task, method):
    """Search a bounded, typed construction space. The task has no observations."""
    if type(method) is not dict or set(method) != {"order", "width"}:
        raise ValueError("invalid continuity construction method")
    method = descriptor(method["order"], method["width"])
    model = Worlds(task)
    explored = 0

    @cache
    def build(worlds, budget):
        nonlocal explored
        explored += 1
        verdict = model.verdict(worlds)
        if verdict != "needs-evidence":
            return (worlds.bit_count(), 0), verdict
        choices = model.inspect(worlds, budget, method["order"])[:method["width"]]
        if not choices:
            return (0, 0), verdict
        possibilities = []
        for check in choices:
            cost = model.costs[check]
            yes, no = model.split(worlds, check)
            yes_score, yes_branch = build(yes, budget - cost)
            no_score, no_branch = build(no, budget - cost)
            agreement = yes_score[0] + no_score[0]
            units = yes_score[1] + no_score[1] - cost * worlds.bit_count()
            possibilities.append(((agreement, units), (check, no_branch, yes_branch)))
        return max(possibilities, key=lambda item: item[0])

    _score, tree = build(model.universe, task.budget)
    return serialize(task, tree), explored


def conventional_program(task):
    """Exact specialist control with a separate full-state recurrence."""
    model = Worlds(task)
    explored = 0

    @cache
    def solve(worlds, remaining):
        nonlocal explored
        explored += 1
        result = model.verdict(worlds)
        if result != "needs-evidence":
            return worlds.bit_count(), 0, result
        best = (0, 0, result)
        for check, units in task.checks:
            yes, no = model.split(worlds, check)
            if not yes or not no or units > remaining:
                continue
            y_count, y_units, y_tree = solve(yes, remaining - units)
            n_count, n_units, n_tree = solve(no, remaining - units)
            total = (y_count + n_count, y_units + n_units - units * worlds.bit_count())
            if total > best[:2]:
                best = (*total, (check, n_tree, y_tree))
        return best

    _, _, tree = solve(model.universe, task.budget)
    return serialize(task, tree), explored


def _structure(task, program):
    fields = {"schema", "task_sha256", "root", "nodes"}
    if (type(program) is not dict or set(program) != fields or program["schema"] != PROGRAM_SCHEMA
            or program["task_sha256"] != task.sha256):
        raise ValueError("invalid or out-of-scope continuity program")
    root, nodes = program["root"], program["nodes"]
    if (type(nodes) is not list or not 1 <= len(nodes) <= 2047 or type(root) is not int or root != len(nodes) - 1):
        raise ValueError("invalid continuity program size or root")
    costs = dict(task.checks)
    seen = set()
    for index, node in enumerate(nodes):
        if type(node) is not dict:
            raise ValueError("invalid continuity program node")
        if set(node) == {"verdict"} and type(node["verdict"]) is str and node["verdict"] in VERDICTS:
            item = (node["verdict"],)
        elif (set(node) == {"check", "false", "true"} and type(node["check"]) is str and node["check"] in costs
              and all(type(node[key]) is int and 0 <= node[key] < index for key in ("false", "true"))):
            item = (node["check"], node["false"], node["true"])
        else:
            raise ValueError("invalid continuity program operation")
        if item in seen:
            raise ValueError("duplicate continuity program node")
        seen.add(item)
    return root, tuple(node.copy() for node in nodes), costs


def _walk(root, nodes, costs, observe):
    observations = {}
    seen = {root}
    index, units = root, 0
    while "check" in nodes[index]:
        node = nodes[index]
        name = node["check"]
        if name in observations:
            raise ValueError("continuity program repeats an evidence check")
        value = observe(name)
        if type(value) is not bool:
            raise ValueError("evidence check must return a Boolean value")
        observations[name] = value
        units += costs[name]
        index = node["true" if value else "false"]
        seen.add(index)
    return nodes[index]["verdict"], observations, units, seen


def _requirements(task, facts):
    # Intentionally separate from the bitset interpretation used by both compilers.
    for _, routes in task.requirements:
        if not any(
            all(facts[literal.lstrip("!")] == (literal[0] != "!") for literal in route)
            for route in routes
        ):
            return False
    return True


def _validate_paths(task, root, nodes, costs):
    judgments = {}
    reached = set()
    total_units = resolved = 0
    for assignment in product((False, True), repeat=len(costs)):
        facts = dict(zip(costs, assignment))
        verdict, observed, units, visited = _walk(root, nodes, costs, facts.__getitem__)
        if units > task.budget:
            raise ValueError("continuity program exceeded the evidence budget")
        reached.update(visited)
        total_units += units
        resolved += verdict != "needs-evidence"
        key = tuple(sorted(observed.items()))
        if key not in judgments:
            judgments[key] = (verdict, set())
        judgments[key][1].add(_requirements(task, facts))
    if len(reached) != len(nodes):
        raise ValueError("continuity program has unreachable operations")
    for verdict, possible in judgments.values():
        expected = "needs-evidence" if len(possible) == 2 else "supported" if True in possible else "refuted"
        # A conservative stop is valid when no continuation under the cap was selected.
        # It earns no resolved assignments even when the observed facts suffice.
        if verdict != "needs-evidence" and verdict != expected:
            raise ValueError("continuity program reached a judgment its evidence does not support")
    return {"assignments": 1 << len(costs), "resolved": resolved, "evidence_units": total_units,
            "nodes": len(nodes), "verified_terminal_paths": len(judgments)}


def validate_program(task, program):
    """Independently enumerate all observations and verify every terminal claim."""
    return _validate_paths(task, *_structure(task, program))


def execute_program(task, program, observe):
    """Requalify untrusted program data before calling the observation provider."""
    root, nodes, costs = _structure(task, program)
    _validate_paths(task, root, nodes, costs)
    verdict, observations, units, _ = _walk(root, nodes, costs, observe)
    return {"verdict": verdict, "observations": observations, "units": units, "authority": "advisory"}
