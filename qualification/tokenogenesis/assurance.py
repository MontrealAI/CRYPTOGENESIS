"""Exact discovery of funded procurement contracts under correlated outages."""

from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from itertools import chain, combinations, product
from json import dumps


@dataclass(frozen=True)
class Offer:
    name: str
    controller: str
    domain: str
    reserve: int
    call: int
    local_audit: int
    portable_audit: int


@dataclass(frozen=True)
class Scenario:
    name: str
    weight: int
    jobs: int
    domains_lost: frozenset[str] = frozenset()
    controllers_lost: frozenset[str] = frozenset()
    witness_available: bool = True


@dataclass(frozen=True)
class Mission:
    name: str
    offers: tuple[Offer, ...]
    paths: tuple[Scenario, ...]
    funding: int
    witness_fee: int
    value: int


FAMILIES = ("dedicated_verification", "portable_witness_with_fallback")


def validate(case):
    if not 1 <= len(case.offers) <= 8 or not 1 <= len(case.paths) <= 8:
        raise ValueError("the exact experiment needs one to eight offers and outage paths")
    if len({row.name for row in case.offers}) != len(case.offers) or len({path.name for path in case.paths}) != len(case.paths):
        raise ValueError("offer and path identifiers must be distinct")
    prices = (case.funding, case.witness_fee, case.value,
              *(value for row in case.offers for value in (row.reserve, row.call, row.local_audit, row.portable_audit)))
    if any(type(value) is not int or value < 0 for value in prices):
        raise ValueError("funding and positive obligations use exact nonnegative units")
    if (not any(path.jobs for path in case.paths) or sum(path.weight for path in case.paths) != 10_000 or
            any(type(path.weight) is not int or path.weight <= 0 or type(path.jobs) is not int
                or not 0 <= path.jobs <= len(case.offers) for path in case.paths)):
        raise ValueError("each modeled obligation and total probability mass must be explicit")


def subsets(rows):
    return chain.from_iterable(combinations(rows, size) for size in range(1, len(rows) + 1))


def dispatches(case, path, portable):
    survivors = [row for row in case.offers if row.domain not in path.domains_lost and row.controller not in path.controllers_lost]
    # A witness never substitutes for an independent service operator or its action receipt.
    for team in combinations(survivors, path.jobs):
        if len({row.controller for row in team}) != len(team) or len({row.domain for row in team}) != len(team):
            continue
        reuse = portable and path.witness_available
        cost = sum(row.call + (row.portable_audit if reuse else row.local_audit) for row in team)
        yield cost, tuple(row.name for row in team)


def evaluation(case, pool, plans, family):
    reserve = sum(row.reserve for row in pool) + (case.witness_fee if family == FAMILIES[1] else 0)
    expected = sum((Fraction(cost * path.weight, 10_000) for path, (cost, _) in zip(case.paths, plans, strict=True)),
                   Fraction(reserve))
    maximum = reserve + max(plan[0] for plan in plans)
    return {"family": family, "reservation": [row.name for row in pool], "fixed": reserve,
            "maximum_liability": maximum, "expected_cost": str(expected), "expected_surplus": str(case.value - expected),
            "eligible": maximum <= case.funding and expected < case.value,
            "paths": {path.name: {"operators": list(team), "operating_cost": cost,
                                  "uses_portable_witness": family == FAMILIES[1] and path.witness_available}
                      for path, (cost, team) in zip(case.paths, plans, strict=True)}}


def score(result):
    return (Fraction(result["expected_cost"]), result["maximum_liability"], result["family"], result["reservation"])


def construct(case, families=FAMILIES):
    """Enumerate reservation rights, then solve each contingent dispatch exactly."""
    validate(case)
    selected, unfunded = None, None
    tested = infeasible = 0
    for family in families:
        routes = [tuple(sorted(dispatches(case, path, family == FAMILIES[1]))) for path in case.paths]
        for pool in subsets(case.offers):
            tested += 1
            names = {row.name for row in pool}
            plans = [next((option for option in route if names.issuperset(option[1])), None) for route in routes]
            if None in plans:
                infeasible += 1
                continue
            result = evaluation(case, pool, plans, family)
            if result["eligible"] and (selected is None or score(result) < score(selected)):
                selected = result
            if not result["eligible"] and (unfunded is None or score(result) < score(unfunded)):
                unfunded = result
    return {"tested_reservations": tested, "failed_joint_service": infeasible,
            "selection": selected, "least_expected_cost_refusal": unfunded}


def conventional(case, families=FAMILIES):
    """Unrestricted enumeration over whole schedules, including both evidence arrangements."""
    best = None
    for family in families:
        choices = [tuple(dispatches(case, path, family == FAMILIES[1])) for path in case.paths]
        for plans in product(*choices):
            members = {operator for _, team in plans for operator in team}
            pool = tuple(row for row in case.offers if row.name in members)
            if not pool:
                continue
            result = evaluation(case, pool, plans, family)
            if result["eligible"] and (best is None or score(result) < score(best)):
                best = result
    return best


def compare(case):
    ordinary = construct(case, FAMILIES[:1])
    portable = construct(case, FAMILIES[1:])
    rebuilt = construct(case)
    reference = conventional(case)
    proposed = rebuilt["selection"]
    if (proposed is None) != (reference is None) or proposed is not None and score(proposed)[:3] != score(reference)[:3]:
        raise ValueError("the constructor and unrestricted comparator disagree")
    return {"fixed_scope": ordinary, "portable_only": portable, "constructed": rebuilt, "unrestricted": reference,
            "advantage_over_unrestricted": False}


def calibration():
    offers = (Offer("a-east", "operator-a", "east", 6, 20, 10, 2), Offer("a-west", "operator-a", "west", 4, 19, 10, 2),
              Offer("b-north", "operator-b", "north", 6, 21, 10, 2), Offer("c-west", "operator-c", "west", 7, 23, 10, 2),
              Offer("d-south", "operator-d", "south", 12, 30, 10, 2))
    paths = (Scenario("normal", 5000, 2), Scenario("lose-north", 2500, 2, frozenset({"north"})),
             Scenario("controller-a-exits", 1500, 2, controllers_lost=frozenset({"operator-a"})),
             Scenario("witness-loss", 1000, 2, witness_available=False))
    return Mission("checkpoint-recovery", offers, paths, 105, 7, 140)


def successor():
    """A new synthetic license-evidence service with variable workloads and joint outages."""
    offers = (Offer("notary-a", "licensor-a", "north", 7, 17, 14, 3), Offer("notary-b", "licensor-b", "coast", 4, 18, 13, 3),
              Offer("compliance-c", "coop-c", "inland", 5, 22, 12, 4), Offer("review-d", "coop-d", "south", 9, 21, 14, 2),
              Offer("proof-e", "licensor-a", "remote", 3, 16, 14, 3), Offer("auditor-f", "coop-f", "remote", 13, 24, 13, 4))
    paths = (Scenario("routine-license", 4000, 1), Scenario("portfolio-close", 3500, 3),
             Scenario("licensor-withdrawal", 1500, 2, controllers_lost=frozenset({"licensor-a"})),
             Scenario("joint-witness-and-coast-loss", 1000, 3, frozenset({"coast"}), witness_available=False))
    return Mission("transferable-license-evidence", offers, paths, 162, 11, 230)


def repeated_security_budget(opening, promised_maximum, verified_cost, inflows):
    """Give priority to the whole next enforceable liability over expected reimbursements."""
    if not 0 <= verified_cost <= promised_maximum or opening < 0 or any(inflow < 0 for inflow in inflows):
        raise ValueError("the cash exercise requires funded nonnegative costs and inflows")
    schedule = []
    cash = opening
    for period, inflow in enumerate(inflows, 1):
        cash += inflow
        can_enroll = cash >= promised_maximum
        schedule.append({"period": period, "cash_before_funding": cash, "may_enroll": can_enroll})
        if can_enroll:
            cash -= verified_cost
    return {"schedule": schedule, "closing_cash": cash}


def document(mission):
    return asdict(mission) | {"paths": [asdict(path) | {"domains_lost": sorted(path.domains_lost),
                           "controllers_lost": sorted(path.controllers_lost)} for path in mission.paths]}


def large_values(mission, expected):
    result = []
    for scale in (10**15, 10**18):
        offers = tuple(replace(row, reserve=row.reserve * scale, call=row.call * scale,
                               local_audit=row.local_audit * scale, portable_audit=row.portable_audit * scale)
                       for row in mission.offers)
        case = replace(mission, offers=offers, funding=mission.funding * scale,
                       witness_fee=mission.witness_fee * scale, value=mission.value * scale)
        actual = compare(case)["constructed"]["selection"]
        if (actual["reservation"] != expected["reservation"] or actual["family"] != expected["family"]
                or Fraction(actual["expected_cost"]) != Fraction(expected["expected_cost"]) * scale
                or actual["maximum_liability"] != expected["maximum_liability"] * scale):
            raise ValueError("large-value scaling changed exact selection or accounting")
        result.append({"units_per_original_credit": str(scale), "expected_cost": actual["expected_cost"],
                       "maximum_liability": str(actual["maximum_liability"]), "selected_family": actual["family"],
                       "scope": "off-chain exact arithmetic; native supply remains outside this model"})
    return result


def report():
    base, next_mission = calibration(), successor()
    controls = (
        replace(base, name="low-cash", funding=85),
        replace(base, name="higher-fixed-witness-cost", witness_fee=29),
        replace(base, name="correlated-exit", paths=(*base.paths[:3], replace(base.paths[-1],
                controllers_lost=frozenset({"operator-a", "operator-b", "operator-c"})))),
        next_mission,
    )
    comparisons = {case.name: {"assumptions": document(case), **compare(case)} for case in (base, *controls)}
    best = comparisons[base.name]["constructed"]["selection"]
    return {"schema": "tokenogenesis-assurance-research-v1", "scope": "hypothetical service quotes and outage paths",
            "experiments": comparisons,
            "funding_stress": repeated_security_budget(200, best["maximum_liability"], best["maximum_liability"],
                                                        (0, 0, 18, 0, 12, 50)),
            "large_value_readback": large_values(base, best),
            "seven_disciplines": {"think": "correlated ownership and failure domains", "learn": "joint exit and missing witness controls",
                "strategise": "fund the maximum enforceable liability", "design": "conditional dispatch and optional witness portability",
                "execute": "reuse a verified basis with independent service receipts", "reflect": "compare complete expected and peak costs",
                "evolve": "apply both mechanisms to a different synthetic license-evidence mission"},
            "successor_verdicts": {"useful_construction": "MODEL_ONLY", "useful_inheritance": "MODEL_ONLY",
                                   "constructor_advantage": "NONE_OBSERVED", "learning_improvement": "NOT_MEASURED"},
            "commercial_acceptance": "NOT_TESTED", "financial_activation": False}


def main():
    print(dumps(report(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
