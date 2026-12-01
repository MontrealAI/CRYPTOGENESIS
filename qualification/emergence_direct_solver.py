#!/usr/bin/env python3
"""Exact finite correlated-readiness solver. Input is a byte-pinned local JSON file."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from time import process_time_ns


def solve(task):
    if task["schema"] != "cryptogenesis.correlated-readiness.v1":
        raise ValueError("unsupported model")
    domains = sorted(task["domains"])
    if not 1 <= len(domains) <= 12 or len(set(domains)) != len(domains):
        raise ValueError("invalid domains")
    fault_limit = task["fault_limit"]
    if not 0 <= fault_limit <= 3 or len(task["options"]) > 8:
        raise ValueError("outside finite problem range")
    worlds = [failed for size in range(fault_limit + 1) for failed in combinations(domains, size)]
    all_worlds = (1 << len(worlds)) - 1
    up = {d: sum(1 << i for i, failed in enumerate(worlds) if d not in failed) for d in domains}

    def route_worlds(route):
        result = all_worlds
        for domain in route:
            result &= up[domain]
        return result

    baseline = {}
    for role, routes in task["roles"].items():
        baseline[role] = 0
        for route in routes:
            baseline[role] |= route_worlds(route)

    requirements = task["requirements"]

    def failure_masks(availability):
        # threshold[j] indexes worlds where >=j distinct roles can serve.
        outages = {}
        for service, requirement in requirements.items():
            minimum = requirement["minimum"]
            if minimum > len(requirement["roles"]):
                outages[service] = all_worlds
                continue
            threshold = [all_worlds] + [0] * minimum
            for role in requirement["roles"]:
                ready = availability[role]
                for j in range(minimum, 0, -1):
                    threshold[j] |= threshold[j - 1] & ready
            outages[service] = all_worlds ^ threshold[minimum]
        return outages

    failures = failure_masks(baseline)
    any_failure = 0
    for failed in failures.values():
        any_failure |= failed
    positions = {world: index for index, world in enumerate(worlds)}
    minimal = []
    for index, world in enumerate(worlds):
        if not any_failure & (1 << index):
            continue
        parents = (world[:j] + world[j+1:] for j in range(len(world)))
        if any(any_failure & (1 << positions[parent]) for parent in parents):
            continue
        minimal.append({"failed": list(world),
                        "failed_requirements": sorted(k for k, mask in failures.items() if mask & (1 << index))})

    options = task["options"]
    changes = {name: (opt["role"], route_worlds(opt["route"])) for name, opt in options.items()}
    choices = []
    for count in range(len(options) + 1):
        for names in combinations(sorted(options), count):
            cost = sum(options[name]["cost"] for name in names)
            if cost <= task["budget"]:
                choices.append((cost, count, names))
    repair = None
    checked = 0
    for cost, _, names in sorted(choices):
        checked += 1
        if not names:
            works = not any_failure
        else:
            augmented = baseline.copy()
            for name in names:
                role, extra = changes[name]
                augmented[role] |= extra
            works = not any(failure_masks(augmented).values())
        if works:
            repair = {"options": list(names), "cost": cost}
            break
    result = {"baseline_minimal_outages": minimal, "repair": repair}
    metrics = {"worlds": len(worlds), "options": len(options), "subsets_generated": 1 << len(options),
               "within_budget_subsets": len(choices), "repair_subsets_checked": checked}
    return result, metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("expected_sha256")
    args = parser.parse_args()
    with args.input.open("rb") as stream:
        data = stream.read(32769)
    if len(data) > 32768 or sha256(data).hexdigest() != args.expected_sha256:
        parser.exit(2, "input byte bound or SHA-256 mismatch\n")
    started = process_time_ns()
    result, metrics = solve(json.loads(data))
    metrics["solve_cpu_ns"] = process_time_ns() - started
    print(json.dumps(result, sort_keys=True))
    print(json.dumps(metrics, sort_keys=True), file=sys.stderr)


if __name__ == "__main__":
    main()
