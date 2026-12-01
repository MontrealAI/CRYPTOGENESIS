"""Construct exact least-cost repairs for a pinned correlated-readiness model."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path
import resource
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.readiness_review import read_case
from cryptogenesis.research_storage import sha256


METHOD = "compile-monotone-outage-obligations-v1"
SPECIALIST = "exact-cost-ordered-maximal-outage-replay-v1"


def _scenario_sets(case):
    return tuple(failed for size in range(case.fault_limit + 1) for failed in combinations(case.domains, size))


def _affordable(case):
    candidates = []
    for size in range(len(case.options) + 1):
        for selected in combinations(case.options, size):
            cost = sum(case.options[name].cost for name in selected)
            if cost <= case.budget:
                candidates.append((cost, size, selected))
    return sorted(candidates)


def _answer(blockers, optimum):
    repair = None if optimum is None else {"options": list(optimum[2]), "cost": optimum[0]}
    return {"baseline_minimal_outages": blockers, "repair": repair}


def construct(case):
    """
    Compile maximal-outage obligations for repair selection.

    Every permitted outage is contained in a maximal one, and adding outages
    cannot make any declared route available. Each obligation groups options
    by role so even two live alternatives cannot add two quorum members.
    """
    domain_bits = {name: 1 << index for index, name in enumerate(case.domains)}
    role_bits = {name: 1 << index for index, name in enumerate(case.roles)}
    option_bits = {name: 1 << index for index, name in enumerate(case.options)}

    def mask(items, flags):
        return sum(flags[item] for item in items)

    role_routes = {name: tuple(mask(route, domain_bits) for route in routes) for name, routes in case.roles.items()}
    requirements = {name: (mask(target.roles, role_bits), target.minimum) for name, target in case.requirements.items()}
    option_routes = {name: mask(option.route, domain_bits) for name, option in case.options.items()
                     if option.cost <= case.budget}
    scenario_sets = _scenario_sets(case)
    largest = min(case.fault_limit, len(case.domains))
    blockers, minimal_masks, clauses = [], [], set()
    raw_obligations = frontier_outages = 0
    for names in scenario_sets:
        failed = mask(names, domain_bits)
        active = sum(role_bits[name] for name, routes in role_routes.items()
                     if any(not (route & failed) for route in routes))
        deficits = {name: minimum - (members & active).bit_count()
                    for name, (members, minimum) in requirements.items() if (members & active).bit_count() < minimum}
        if deficits and not any(prior & failed == prior for prior in minimal_masks):
            minimal_masks.append(failed)
            blockers.append({"failed": list(names), "failed_requirements": sorted(deficits)})
        if len(names) < largest:
            continue
        frontier_outages += 1
        if not deficits:
            continue
        per_role = {role: 0 for role in case.roles}
        for name, route in option_routes.items():
            if not (route & failed):
                per_role[case.options[name].role] |= option_bits[name]
        for name, deficit in deficits.items():
            members = case.requirements[name].roles
            alternatives = tuple(sorted(per_role[role] for role in members if not (role_bits[role] & active)
                                        and per_role[role]))
            clauses.add((deficit, alternatives))
            raw_obligations += 1
    constraints = sorted(clauses, key=lambda item: (len(item[1]) - item[0], item))
    evaluations = candidates = 0
    optimum = None
    for candidate in _affordable(case):
        selected = mask(candidate[2], option_bits)
        candidates += 1
        possible = True
        for need, alternatives in constraints:
            evaluations += 1
            if sum(bool(selected & group) for group in alternatives) < need:
                possible = False
                break
        if possible:
            optimum = candidate
            break
    return _answer(blockers, optimum), {"method": METHOD, "baseline_scenarios": len(scenario_sets),
                                        "maximal_outages": frontier_outages, "raw_obligations": raw_obligations,
                                        "distinct_obligations": len(constraints), "candidate_repair_sets": candidates,
                                        "verification_predicates": evaluations}


def specialist(case):
    """Exact conventional control with cost ordering and maximal-outage replay."""
    scenario_sets = _scenario_sets(case)
    largest = min(case.fault_limit, len(case.domains))
    blockers, minimal, frontier_outages = [], [], []
    useful = {name: option for name, option in case.options.items() if option.cost <= case.budget}
    for names in scenario_sets:
        failed = frozenset(names)
        active = frozenset(role for role, routes in case.roles.items() if any(failed.isdisjoint(route) for route in routes))
        deficits = [(name, frozenset(need.roles) - active, need.minimum - len(active.intersection(need.roles)))
                    for name, need in case.requirements.items() if len(active.intersection(need.roles)) < need.minimum]
        if not deficits:
            continue
        if not any(previous <= failed for previous in minimal):
            minimal.append(failed)
            blockers.append({"failed": list(names), "failed_requirements": [name for name, _roles, _need in deficits]})
        if len(failed) == largest:
            effective = {name: option.role for name, option in useful.items() if failed.isdisjoint(option.route)}
            frontier_outages.append(([(roles, minimum) for _name, roles, minimum in deficits], effective))
    evaluations = candidates = 0
    optimum = None
    for candidate in _affordable(case):
        candidates += 1
        possible = True
        for deficits, effective in frontier_outages:
            available = {effective[name] for name in candidate[2] if name in effective}
            for roles, required in deficits:
                evaluations += 1
                if len(roles & available) < required:
                    possible = False
                    break
            if not possible:
                break
        if possible:
            optimum = candidate
            break
    return _answer(blockers, optimum), {"method": SPECIALIST, "baseline_scenarios": len(scenario_sets),
                                        "deficient_maximal_outages": len(frontier_outages),
                                        "candidate_repair_sets": candidates, "verification_predicates": evaluations}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--arm", choices=("constructed", "exact"), default="exact",
                        help="use the exact specialist by default or select the retained experimental constructor")
    parser.add_argument("--metrics", type=Path)
    args = parser.parse_args(argv)
    wall, cpu = perf_counter_ns(), process_time_ns()
    try:
        case = read_case(args.input, args.expected_sha256)
        frontier = connect(args.frontier_source)
        result, counters = (construct if args.arm == "constructed" else specialist)(case)
        if args.metrics:
            metrics = {**counters, "input_sha256": args.expected_sha256, "result_sha256": sha256(canonical(result)),
                       "frontier": frontier.provenance(), "process_cpu_ns": process_time_ns() - cpu,
                       "process_wall_ns": perf_counter_ns() - wall,
                       "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
            with args.metrics.open("xb") as stream:
                stream.write(canonical(metrics) + b"\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"correlated readiness: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
