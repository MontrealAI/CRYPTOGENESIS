"""Construct a check that distinguishes measurement programs before acquiring an answer."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from cryptogenesis.codec import loads

from . import constructor


def plan(task, catalogue, budget, strategy):
    options = constructor.grammar(task["features"], task["choices"])[:budget]
    possible = [expr for expr in options if all(constructor.evaluate(expr, row) == expected
                                               for row, expected in task["examples"])]
    counts = {"candidates": len(options), "consistent": len(possible)}
    if not possible:
        return {"program": None, "action": "no-consistent-program", **counts}
    if strategy == "first":
        return {"program": possible[0], "action": "first-consistent", **counts}

    disagreement = {}
    for index, row in catalogue:
        outcomes = Counter(constructor.evaluate(expr, row) for expr in possible)
        if len(outcomes) > 1:
            disagreement[index] = sorted(outcomes.items())
    if not disagreement:
        return {"program": possible[0], "action": "invariant-on-eligible-probes", **counts}
    if strategy == "ordered":
        choice = catalogue[0][0]
    elif strategy == "minimax":
        choice = min(disagreement, key=lambda i: (max(count for _, count in disagreement[i]), i))
    else:
        raise ValueError("unsupported probe policy")
    return {"program": None, "action": "observe", "index": choice,
            "predictions": disagreement.get(choice, []), **counts}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    record = loads(args.input.read_bytes())
    response = plan(record["task"], record["catalogue"], record["budget"], record["strategy"])
    print(json.dumps(response, sort_keys=True))


if __name__ == "__main__":
    main()
