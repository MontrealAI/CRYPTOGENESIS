"""Detached conventional version-space control for valid evidence-binding tasks."""
import argparse
from collections import defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path


def facts(row):
    """Index the true positive atoms of a row, preserving JSON value types."""
    atoms = set()
    groups = defaultdict(list)
    for key, value in row.items():
        typed = (type(value).__name__, value)
        atoms.add(("present", key))
        atoms.add(("literal", key, *typed))
        groups[typed].append(key)
    for fields in groups.values():
        atoms.update(("pair", a, b) for a, b in combinations(sorted(fields), 2))
    return atoms


def solve(task):
    common = set.intersection(*(facts(r) for r in task["positive"]))
    repairs = {frozenset(common.difference(facts(r))) for r in task["negative"]}
    if frozenset() in repairs:
        return ["undetermined"] * len(task["queries"])
    decisions = []
    for row in task["queries"]:
        matches = common.intersection(facts(row))
        if matches == common:
            decisions.append("consistent")
        elif any(matches.isdisjoint(needed) for needed in repairs):
            decisions.append("inconsistent")
        else:
            decisions.append("undetermined")
    return decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.expected_sha256:
        parser.error("input content differs from pinned digest")
    print(json.dumps({"decisions": solve(json.loads(raw))}, sort_keys=True))


if __name__ == "__main__":
    main()
