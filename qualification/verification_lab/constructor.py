"""Construct bounded typed measurement expressions and propose search-policy changes."""

from argparse import ArgumentParser
from itertools import combinations
import json
import re
from time import process_time_ns

NODES = 5
CANDIDATES = 96
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}\Z")


def validate(expression, features, choices, depth=0):
    if depth >= NODES or type(expression) not in (list, tuple) or not expression:
        raise ValueError("invalid measurement expression")
    op, *args = expression
    if type(op) is not str:
        raise ValueError("invalid measurement operator")
    if op in {"read", "length", "equals"}:
        kind = {"read": "int", "length": "list", "equals": "text"}[op]
        if (len(args) != (2 if op == "equals" else 1) or type(args[0]) is not str
                or features.get(args[0]) != kind or (op == "equals" and args[1] not in choices)):
            raise ValueError("unavailable typed source field or constant")
        return {"read": 1, "length": 2, "equals": 3}[op]
    if (op, len(args)) not in {("absolute", 1), ("add", 2), ("subtract", 2)}:
        raise ValueError("unsupported measurement operator")
    nodes = 1 + sum(validate(arg, features, choices, depth + 1) for arg in args)
    if nodes > NODES:
        raise ValueError("measurement exceeds its construction limit")
    return nodes


def evaluate(expression, row):
    op, *args = expression
    if op == "read":
        return row[args[0]]
    if op == "length":
        return len(row[args[0]])
    if op == "equals":
        return int(row[args[0]] == args[1])
    if op == "absolute":
        return abs(evaluate(args[0], row))
    left, right = (evaluate(arg, row) for arg in args)
    if op == "add":
        return left + right
    if op == "subtract":
        return left - right
    raise ValueError("unsupported measurement operator")


def shape(expression):
    op, *args = expression
    if op in {"read", "length", "equals"}:
        return op
    return op + "(" + ",".join(shape(arg) for arg in args) + ")"


def dependencies(expression):
    op, *args = expression
    if op in {"read", "length", "equals"}:
        return {args[0]}
    return set().union(*(dependencies(arg) for arg in args))


def grammar(features, choices):
    """Enumerate bounded typed expressions once in ascending size."""
    sizes = [[] for _ in range(NODES + 1)]
    for name, kind in sorted(features.items()):
        if kind == "int":
            sizes[1].append(("read", name))
        elif kind == "list":
            sizes[2].append(("length", name))
        elif kind == "text":
            sizes[3].extend(("equals", name, constant) for constant in sorted(choices))
    for size in range(1, NODES + 1):
        sizes[size].extend(("absolute", expr) for expr in sizes[size - 1] if expr[0] != "absolute")
        for left_size in range(1, size - 1):
            for left in sizes[left_size]:
                for right in sizes[size - left_size - 1]:
                    if left != right:
                        sizes[size].append(("subtract", left, right))
                    if left <= right:
                        sizes[size].append(("add", left, right))
    return [expr for level in sizes for expr in sorted(level)]


def required_fields(features, development):
    """A changed output under a one-column intervention requires that column."""
    required = set()
    for (left, outcome), (right, other) in combinations(development, 2):
        if outcome == other:
            continue
        differences = [field for field in features if left[field] != right[field]]
        if len(differences) == 1:
            required.add(differences[0])
    return required


def check_policy(policy):
    if (type(policy) is not dict or set(policy) != {"shapes", "contrast"}
            or type(policy["contrast"]) is not bool or type(policy["shapes"]) is not list
            or len(policy["shapes"]) > 16 or any(type(s) is not str or len(s) > 100 for s in policy["shapes"])
            or len(set(policy["shapes"])) != len(policy["shapes"])):
        raise ValueError("invalid inventor policy")
    return policy


def construct(task, policy, *, exact=False):
    started = process_time_ns()
    policy = check_policy(policy)
    features, choices, development = (task[key] for key in ("features", "choices", "examples"))
    if (not 1 <= len(features) <= 6 or any(not NAME.fullmatch(name) for name in features)
            or not set(features.values()) <= {"int", "list", "text"} or len(choices) > 8
            or not 2 <= len(development) <= 32):
        raise ValueError("unsupported construction dossier")
    pool = grammar(features, choices)
    required = required_fields(features, development) if exact or policy["contrast"] else set()
    ranks = {name: i for i, name in enumerate(policy["shapes"])}
    if ranks and not exact:
        pool.sort(key=lambda expr: ranks.get(shape(expr), len(ranks)))
    tested = 0
    for expr in pool:
        if not required <= dependencies(expr):
            continue
        if tested == CANDIDATES:
            break
        tested += 1
        if all(evaluate(expr, row) == expected for row, expected in development):
            return {"program": expr, "candidates": tested, "pool": len(pool),
                    "required_fields": sorted(required), "cpu_ns": process_time_ns() - started}
    return {"program": None, "candidates": tested, "pool": len(pool),
            "required_fields": sorted(required), "cpu_ns": process_time_ns() - started}


def propose(policy, accepted):
    """Abstract qualified expressions into reusable search priorities."""
    started = process_time_ns()
    check_policy(policy)
    derived = list(dict.fromkeys([*(shape(expr) for expr in accepted), *policy["shapes"]]))[:16]
    proposals = [
        policy,
        {"shapes": derived, "contrast": policy["contrast"]},
        {"shapes": policy["shapes"], "contrast": True},
        {"shapes": derived, "contrast": True},
    ]
    return {"proposals": [item for i, item in enumerate(proposals) if item not in proposals[:i]],
            "cpu_ns": process_time_ns() - started}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("dossier")
    args = parser.parse_args()
    with open(args.dossier, encoding="ascii") as source:
        dossier = json.load(source)
    if "task" in dossier:
        result = construct(dossier["task"], dossier["policy"], exact=dossier.get("exact", False))
    else:
        result = propose(dossier["policy"], dossier["accepted"])
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
