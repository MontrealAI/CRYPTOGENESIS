"""Compare viable procurement decisions under priced, incomplete evidence."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product
from json import dumps
from math import prod

from .assurance import compare, successor


R4 = "bb74cdfa2ebcb01d2bc23e08827de341ef8f8b09"
FACTS = ("funded_demand", "independent_capacity", "dedicated_funded", "portable_rights", "fallback_funded")
WORLDS = tuple(row for row in product((False, True), repeat=len(FACTS)) if row[2] or not row[4])
CALIBRATION = (42, 52, 70, 80, 76)


def decision(world):
    buyers, domains, dedicated, rights, fallback = world
    if not (buyers and domains and dedicated):
        return "ABSTAIN"
    return "PORTABLE" if rights and fallback else "DEDICATED"


def probabilities(rates):
    return tuple(prod(rate if state else 100 - rate for state, rate in zip(world, rates, strict=True)) for world in WORLDS)


def parts(rows, test):
    return tuple(i for i in rows if not WORLDS[i][test]), tuple(i for i in rows if WORLDS[i][test])


def common_decision(rows):
    result = {decision(WORLDS[index]) for index in rows}
    return next(iter(result)) if len(result) == 1 else None


def adaptive(costs, beliefs):
    """Prioritize evidence by the reduction in decision error per acquisition credit."""
    def error(rows):
        counts = Counter()
        for i in rows:
            counts[decision(WORLDS[i])] += beliefs[i]
        return sum(counts.values()) - max(counts.values())

    @lru_cache(maxsize=None)
    def choose(rows):
        options = []
        for i, cost in enumerate(costs):
            no, yes = parts(rows, i)
            if no and yes:
                gain = error(rows) - error(no) - error(yes)
                options.append((-Fraction(gain, cost), cost, i))
        return min(options)[-1]
    return choose


def exact_conventional(costs, probabilities_of_outcomes):
    """Find the least-cost decision tree with the same facts, inputs and forecast."""
    @lru_cache(maxsize=None)
    def solve(rows):
        if common_decision(rows):
            return 0, None
        mass = sum(probabilities_of_outcomes[i] for i in rows)
        candidates = []
        for i, cost in enumerate(costs):
            no, yes = parts(rows, i)
            if no and yes:
                candidates.append((cost * mass + solve(no)[0] + solve(yes)[0], i))
        return min(candidates)
    return lambda rows: solve(rows)[1]


def specialist_order(rows):
    # Begin with purchaser commitment, then verify independence and affordability.
    return next(i for i in range(len(FACTS)) if all(parts(rows, i)))


def evaluate(costs, weights, choose):
    plans, weighted, worst, maximum_questions = [], 0, 0, 0
    for index, world in enumerate(WORLDS):
        remaining = tuple(range(len(WORLDS)))
        tests, spent = [], 0
        while common_decision(remaining) is None:
            test = choose(remaining)
            if test is None or not all(parts(remaining, test)):
                raise ValueError("the procedure failed to acquire informative evidence")
            tests.append(FACTS[test])
            spent += costs[test]
            remaining = parts(remaining, test)[world[test]]
        conclusion = common_decision(remaining)
        if conclusion != decision(world):
            raise ValueError("an evidence shortcut changed economic eligibility")
        weighted += spent * weights[index]
        worst = max(worst, spent)
        maximum_questions = max(maximum_questions, len(tests))
        plans.append({"observations": dict(zip(FACTS, world, strict=True)), "evidence": tests, "cost": spent,
                      "world_weight": weights[index], "decision": conclusion})
    return {"expected_evidence_cost": str(Fraction(weighted, sum(weights))), "peak_evidence_cost": worst,
            "max_observations": maximum_questions, "valid_decisions": len(plans), "paths": plans}


def retained():
    case = compare(successor())
    return {"revision": R4,
            "dedicated_maximum": case["fixed_scope"]["selection"]["maximum_liability"],
            "portable_maximum": case["portable_only"]["selection"]["maximum_liability"],
            "rights": "reuse requires authorization; falling back still requires independent providers",
            "calibration_rates": dict(zip(FACTS, CALIBRATION, strict=True))}


def assess(case, costs, fresh_rates):
    actual = probabilities(fresh_rates)
    uniform = (1,) * len(WORLDS)
    prior = probabilities(CALIBRATION)
    forecasts = (uniform, prior, actual)
    arms = {
        "fresh_fixed_prior": evaluate(costs, actual, adaptive(costs, forecasts[0])),
        "transferred_calibration": evaluate(costs, actual, adaptive(costs, forecasts[1])),
        "specified_specialist_order": evaluate(costs, actual, specialist_order),
        "equal_content_conventional": evaluate(costs, actual, exact_conventional(costs, forecasts[1])),
        "best_with_heldout_distribution": evaluate(costs, actual, exact_conventional(costs, forecasts[2])),
    }
    values = {name: Fraction(arm["expected_evidence_cost"]) for name, arm in arms.items()}
    if values["best_with_heldout_distribution"] != min(values.values()):
        raise ValueError("the independent lower bound was violated")
    return {"case": case, "observation_costs": dict(zip(FACTS, costs, strict=True)),
            "heldout_rates": dict(zip(FACTS, fresh_rates, strict=True)), "arms": arms,
            "calibrated_minus_untrained_cost": str(values["transferred_calibration"] - values["fresh_fixed_prior"]),
            "calibrated_minus_matched_optimizer_cost": str(values["transferred_calibration"] - values["equal_content_conventional"])}


def report():
    trials = (
        assess("regional-equipment-audit", (4, 8, 3, 8, 6), (35, 50, 72, 81, 78)),
        assess("shared-robotics-license", (12, 4, 7, 4, 3), (92, 73, 51, 47, 31)),
        assess("power-provider-exit-wave", (8, 5, 6, 11, 9), (84, 17, 83, 77, 70)),
    )
    signs = [Fraction(trial["calibrated_minus_untrained_cost"]) for trial in trials]
    against_conventional = [Fraction(trial["calibrated_minus_matched_optimizer_cost"]) for trial in trials]
    return {"schema": "tokenogenesis-inventor-evidence-acquisition-v1", "scope": "authored synthetic scenarios and priced verification",
            "retained": retained(), "trials": list(trials),
            "verdicts": {"useful_decision_construction": "EXACT_IN_MODEL", "useful_inheritance": "CONDITIONAL_IN_MODEL",
                         "constructor_advantage": "NONE_OBSERVED" if all(value >= 0 for value in against_conventional) else "MIXED",
                         "learning_improvement": {"better": sum(value < 0 for value in signs), "equal": signs.count(0),
                                                  "worse": sum(value > 0 for value in signs)}},
            "human_specialists": "NOT_RUN", "external_commercial_acceptance": "NOT_RUN", "financial_activation": False}


if __name__ == "__main__":
    print(dumps(report(), sort_keys=True, indent=2))
