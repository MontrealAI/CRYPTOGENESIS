"""Independently replay a finite correlated-continuity readiness proposal."""

from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from .codec import canonical, loads
from .continuity_research import NAME
from .research_storage import HEX, read_bounded, sha256


SCHEMA = "cryptogenesis.correlated-readiness.v1"
INPUT_LIMIT = 32 * 1024


@dataclass(frozen=True)
class Need:
    roles: tuple
    minimum: int


@dataclass(frozen=True)
class Option:
    role: str
    route: tuple
    cost: int


@dataclass(frozen=True)
class Case:
    domains: tuple
    fault_limit: int
    roles: dict
    requirements: dict
    options: dict
    budget: int


def _shape(item, fields, label):
    if type(item) is not dict or item.keys() != set(fields):
        raise ValueError(f"invalid {label} fields")


def _named(items, limit, label):
    if (type(items) is not list or not 1 <= len(items) <= limit
            or any(type(item) is not str or NAME.fullmatch(item) is None for item in items)
            or len(set(items)) != len(items)):
        raise ValueError(f"invalid {label}")
    return tuple(sorted(items))


def _map(item, minimum, maximum, label):
    if (type(item) is not dict or not minimum <= len(item) <= maximum
            or any(type(name) is not str or NAME.fullmatch(name) is None for name in item)):
        raise ValueError(f"invalid {label}")
    return sorted(item.items())


def _route(values, domains):
    route = _named(values, len(domains), "dependency route")
    if set(route) - domains:
        raise ValueError("dependency route cites an undeclared domain")
    return route


def parse_case(data):
    _shape(data, ("schema", "domains", "fault_limit", "roles", "requirements", "options", "budget"), "readiness case")
    if data["schema"] != SCHEMA:
        raise ValueError("unsupported correlated readiness schema")
    domains = _named(data["domains"], 12, "failure domains")
    fault_limit, budget = data["fault_limit"], data["budget"]
    if type(fault_limit) is not int or not 0 <= fault_limit <= 3 or type(budget) is not int or budget < 0:
        raise ValueError("invalid outage or repair budget")
    domain_set = set(domains)
    roles = {}
    for identity, alternatives in _map(data["roles"], 1, 16, "roles"):
        if type(alternatives) is not list or not 1 <= len(alternatives) <= 4:
            raise ValueError("each role needs one to four dependency routes")
        roles[identity] = tuple(_route(route, domain_set) for route in alternatives)
    requirements = {}
    for identity, item in _map(data["requirements"], 1, 6, "requirements"):
        _shape(item, ("roles", "minimum"), "requirement")
        members = _named(item["roles"], len(roles), "required roles")
        if set(members) - roles.keys() or type(item["minimum"]) is not int or not 1 <= item["minimum"] <= len(members):
            raise ValueError("requirement threshold is outside its declared roles")
        requirements[identity] = Need(members, item["minimum"])
    options = {}
    for identity, item in _map(data["options"], 0, 8, "repair options"):
        _shape(item, ("role", "route", "cost"), "repair option")
        if (type(item["role"]) is not str or item["role"] not in roles
                or type(item["cost"]) is not int or item["cost"] < 1):
            raise ValueError("repair must add a route to a declared role at positive cost")
        options[identity] = Option(item["role"], _route(item["route"], domain_set), item["cost"])
    return Case(domains, fault_limit, roles, requirements, options, budget)


def read_case(path, expected):
    raw = read_bounded(Path(path), INPUT_LIMIT)
    if type(expected) is not str or HEX.fullmatch(expected) is None or sha256(raw) != expected:
        raise ValueError("readiness input disagrees with the independently supplied SHA-256")
    return parse_case(loads(raw))


def _outages(case):
    return tuple(failed for count in range(case.fault_limit + 1) for failed in combinations(case.domains, count))


def _failures(case, failed, selected):
    unavailable = set(failed)
    active = {name for name, routes in case.roles.items() if any(unavailable.isdisjoint(route) for route in routes)}
    for name in selected:
        added = case.options[name]
        if unavailable.isdisjoint(added.route):
            active.add(added.role)
    return [name for name, target in case.requirements.items() if len(active.intersection(target.roles)) < target.minimum]


def _reference(case):
    """Recalculate conditions over every admitted outage and affordable repair."""
    scenarios, blockers, minimal = _outages(case), [], []
    for failed in scenarios:
        unmet = _failures(case, failed, ())
        keys = frozenset(failed)
        if unmet and not any(prior <= keys for prior in minimal):
            minimal.append(keys)
            blockers.append({"failed": list(failed), "failed_requirements": unmet})
    best = None
    examined = evaluations = len(scenarios)
    affordable = 0
    for width in range(len(case.options) + 1):
        for selected in combinations(case.options, width):
            cost = sum(case.options[name].cost for name in selected)
            if cost > case.budget:
                continue
            affordable += 1
            for failed in scenarios:
                evaluations += 1
                if _failures(case, failed, selected):
                    break
            else:
                ranking = (cost, width, selected)
                if best is None or ranking < best:
                    best = ranking
    repair = None if best is None else {"options": list(best[2]), "cost": best[0]}
    return {"baseline_minimal_outages": blockers, "repair": repair}, {
        "scenarios": examined, "affordable_repair_sets": affordable, "scenario_evaluations": evaluations,
    }


def verify(case, result):
    wall, cpu = perf_counter_ns(), process_time_ns()
    reference, counters = _reference(case)
    # Wire bytes distinguish booleans from integers and retain ordered witnesses.
    if canonical(result) != canonical(reference):
        raise ValueError("proposed blockers or least-cost repair differ from independent exhaustive replay")
    return {"verified": True, "result_sha256": sha256(canonical(result)), **counters,
            "review_wall_ns": perf_counter_ns() - wall, "review_cpu_ns": process_time_ns() - cpu,
            "production_authority": False, "scope": "availability in the supplied finite dependency model"}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = verify(read_case(args.input, args.expected_sha256), loads(read_bounded(args.result, 128 * 1024)))
    except (OSError, ValueError) as error:
        parser.exit(1, f"correlated readiness review: {error}\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
