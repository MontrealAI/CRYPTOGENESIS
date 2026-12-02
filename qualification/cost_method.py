"""Compile a qualification-cost comparison or defer crossed meters to exact replay."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical
from cryptogenesis.cost_coverage import exact_arm, read_case, solve, summary
from cryptogenesis.research_storage import sha256


METHOD = "laminar-meter-cover-with-exact-fallback-v1"


def _meet(left, right):
    minimum = max(left[0], right[0])
    highs = [item for item in (left[1], right[1]) if item is not None]
    maximum = min(highs) if highs else None
    return minimum, maximum


def _add(values):
    low = high = 0
    for minimum, maximum in values:
        low += minimum
        high = None if high is None or maximum is None else high + maximum
    return low, high


def compiled_arm(arm):
    leaves = tuple(frozenset((index,)) for index in range(len(arm.components)))
    inventory = dict(zip(leaves, arm.bounds, strict=True))
    for terms, interval in arm.meters:
        scope = frozenset(terms)
        inventory[scope] = _meet(inventory.get(scope, (0, None)), interval)
    global_scope = frozenset(range(len(arm.components)))
    inventory.setdefault(global_scope, (0, None))
    scopes = sorted(inventory, key=lambda scope: (len(scope), tuple(sorted(scope))))
    checks = 0
    for left, right in combinations(scopes, 2):
        checks += 1
        if left & right and not (left <= right or right <= left):
            result, counters = exact_arm(arm)
            return result, {**counters, "compiled_method": METHOD, "fallback": "crossing-meters",
                            "containment_checks": checks, "compiled_scopes": 0}
    children = {scope: [] for scope in scopes}
    for offset, scope in enumerate(scopes[:-1]):
        parent = next(ancestor for ancestor in scopes[offset + 1:] if scope < ancestor)
        children[parent].append(scope)
    reachable = {}
    counts = {"method": METHOD, "containment_checks": checks, "compiled_scopes": 0, "visited_boxes": 0}
    for scope in scopes:
        interval = _meet(inventory[scope], _add(reachable[child] for child in children[scope])) if children[scope] else inventory[scope]
        if interval[1] is not None and interval[0] > interval[1]:
            return summary(None, None), counts
        reachable[scope] = interval
        counts["compiled_scopes"] += 1
    return summary(*reachable[global_scope]), counts


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--arm", choices=("compiled", "exact"), default="exact",
                        help="use the exact specialist by default or select the retained compiled method")
    parser.add_argument("--metrics", type=Path)
    args = parser.parse_args(argv)
    wall, cpu = perf_counter_ns(), process_time_ns()
    try:
        result, counters = solve(read_case(args.input, args.expected_sha256),
                                 compiled_arm if args.arm == "compiled" else exact_arm)
        if args.metrics:
            with args.metrics.open("xb") as stream:
                stream.write(canonical({"process_cpu_ns": process_time_ns() - cpu,
                                        "elapsed_ns": perf_counter_ns() - wall, "counters": counters,
                                        "input_sha256": args.expected_sha256,
                                        "result_sha256": sha256(canonical(result))}) + b"\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"cost method: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
