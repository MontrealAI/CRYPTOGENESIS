"""Paired, preregistered cost comparisons of equivalent accepted services.

Every reported pair is evaluated. A result describes the supplied measurements,
not operator independence, live Ethereum compatibility or production readiness.
The CLI's external registration pin covers the canonical plan, including all cells.
"""
from hashlib import sha256
from itertools import product
from random import Random
from statistics import median_low

from cryptogenesis import codec
from cryptogenesis.research_storage import HEX

ARMS = ("baseline", "candidate")
COSTS = ("delivery", "operations", "failures", "recovery", "review", "support")
SCALE = 1_000_000
RESAMPLES = 2048


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return sha256(codec.canonical(value)).hexdigest()


def fields(value, names):
    require(type(value) is dict and set(value) == set(names), "unexpected comparison record")


def number(value, low=0, high=10**15):
    require(type(value) is int and low <= value <= high, "comparison count out of range")
    return value


def identifiers(values, low, high):
    require(type(values) is list and low <= len(values) <= high and
            all(type(v) is str and 0 < len(v) <= 96 and v.isprintable() and v.strip() == v for v in values)
            and len(set(values)) == len(values), "invalid or repeated identifiers")


def order(seed, site, workload, index):
    # Derive order from the registered block. No result-dependent exclusions.
    return ARMS[int(digest([seed, site, workload, index])[:2], 16) % 2]


def schedule(plan):
    fields(plan, {"schema", "profile", "arms", "seed", "sites", "workloads", "blocks",
                  "cost_unit", "minimum_gain_ppm", "maximum_p95_regression_ppm", "conditions"})
    require(plan["schema"] == "sovereign.paired-plan.v1" and
            plan["profile"] in ("execution", "settlement", "product"), "unknown paired plan")
    fields(plan["arms"], ARMS)
    identifiers(list(plan["arms"].values()), 2, 2)
    identifiers([plan["cost_unit"]], 1, 1)
    identifiers(plan["sites"], 2, 8)
    identifiers(plan["workloads"], 1, 8)
    number(plan["seed"])
    number(plan["blocks"], 4, 64)
    number(plan["minimum_gain_ppm"], 1, SCALE)
    number(plan["maximum_p95_regression_ppm"], 0, SCALE)
    fields(plan["conditions"], {"semantics", "finality", "trust", "availability", "limits",
                               "environment", "cost_schedule", "oracle"})
    require(all(type(h) is str and HEX.fullmatch(h) for h in plan["conditions"].values()),
            "missing comparison contract digest")
    require(len(plan["sites"]) * len(plan["workloads"]) * plan["blocks"] <= 128,
            "too many pairs for one comparison")
    return list(product(plan["sites"], plan["workloads"], range(plan["blocks"])))


def _interval(points, seed):
    """Lower median, nonparametric 95% paired percentile interval, in ppm."""
    rng = Random(seed)
    samples = sorted(median_low(rng.choices(points, k=len(points))) for _ in range(RESAMPLES))
    return samples[RESAMPLES // 40], median_low(points), samples[-1 - RESAMPLES // 40]


def _read_arm(plan, name, record, traces):
    fields(record, {"version", "conditions_sha256", "effects_sha256", "trace_sha256",
                    "offered", "accepted", "refunded", "refused", "pending", "p95_ms",
                    "timeouts", "costs", "oracle_passed", "cold_recovery"})
    require(record["version"] == plan["arms"][name], "unexpected comparator version")
    for key in ("conditions_sha256", "effects_sha256", "trace_sha256"):
        require(type(record[key]) is str and HEX.fullmatch(record[key]), "missing measurement digest")
    require(record["trace_sha256"] not in traces, "measurement reused in another arm or block")
    traces.add(record["trace_sha256"])
    offered = number(record["offered"], 1)
    require(sum(number(record[key]) for key in ("accepted", "refunded", "refused", "pending")) == offered,
            "unaccounted work")
    number(record["timeouts"], 0, offered)
    number(record["p95_ms"], 1)
    fields(record["costs"], COSTS)
    total = sum(number(v) for v in record["costs"].values())
    require(total > 0, "missing measurement cost")
    require(all(type(record[f]) is bool for f in ("oracle_passed", "cold_recovery")), "unknown service result")
    return total


def assess(plan, retained_plan_sha256, pairs):
    """Use a pre-retained, separately supplied plan pin. Each site and workload must clear."""
    require(digest(plan) == retained_plan_sha256, "registration differs from retained plan")
    expected = schedule(plan)
    require(type(pairs) is list and len(pairs) <= len(expected), "unexpected trial count")
    by_id, traces = {}, set()
    for pair in pairs:
        fields(pair, {"site", "workload", "block", "first", "candidate", "baseline"})
        number(pair["block"])
        key = pair["site"], pair["workload"], pair["block"]
        require(key in expected and key not in by_id, "unregistered or duplicate block")
        require(pair["first"] == order(plan["seed"], *key), "arm order differs from registration")
        by_id[key] = pair
    missing = [list(k) for k in expected if k not in by_id]
    differences, failures, unequal = {}, [], []
    totals = {name: {"cost": 0, "offered": 0, "accepted": 0, "refunded": 0, "refused": 0,
                     "pending": 0, "timeouts": 0} for name in ARMS}
    for key in expected:
        if key not in by_id:
            continue
        pair = by_id[key]
        base, candidate = (pair[name] for name in ARMS)
        prices = {}
        for name in ARMS:
            row = pair[name]
            prices[name] = _read_arm(plan, name, row, traces)
            totals[name]["cost"] += prices[name]
            for metric in totals[name].keys() - {"cost"}:
                totals[name][metric] += row[metric]
        if any(pair[n]["conditions_sha256"] != digest(plan["conditions"]) for n in ARMS):
            unequal.append(list(key))
            continue
        if (any(base[k] != candidate[k] for k in ("effects_sha256", "offered", "accepted", "refunded", "refused"))
                or any(not pair[n]["oracle_passed"] or not pair[n]["cold_recovery"] or
                       not pair[n]["accepted"] or pair[n]["pending"] or pair[n]["timeouts"] for n in ARMS)
                or candidate["p95_ms"] * SCALE > base["p95_ms"] * (SCALE + plan["maximum_p95_regression_ppm"])):
            failures.append(list(key))
            continue
        numerator = prices["candidate"] * base["accepted"]
        denominator = prices["baseline"] * candidate["accepted"]
        # Round savings down to avoid promoting a marginal result by rounding.
        ppm = (denominator - numerator) * SCALE // denominator
        differences.setdefault(key[:2], []).append(ppm)
    cells = []
    for (site, workload), values in sorted(differences.items()):
        if len(values) != plan["blocks"]:
            continue
        low, estimate, high = _interval(values, digest([plan["seed"], site, workload]))
        cells.append({"site": site, "workload": workload, "savings_ppm": str(estimate),
                      "lower_ppm": str(low), "upper_ppm": str(high)})
    if failures:
        decision = "FAIL"
    elif missing:
        decision = "BLOCKED"
    elif unequal:
        decision = "ABSTAIN"
    elif any(int(row["upper_ppm"]) < plan["minimum_gain_ppm"] for row in cells):
        decision = "FAIL"
    elif all(int(row["lower_ppm"]) >= plan["minimum_gain_ppm"] for row in cells):
        decision = "PASS"
    else:
        decision = "ABSTAIN"
    return {"schema": "sovereign.paired-result.v1", "plan_sha256": retained_plan_sha256,
            "measurements_sha256": digest(pairs), "profile": plan["profile"],
            "cost_unit": plan["cost_unit"], "totals": totals, "missing": missing, "failures": failures,
            "incomparable": unequal, "strata": cells, "decision": decision,
            "statistic": "paired lower median, 95% percentile interval per stratum, 2048 resamples",
            "scope": "Reported measurements only. Trace content, administration and origin require external review.",
            "independence_verified": False, "overall_superiority": False, "production_authorized": False}


def example():
    """Generate synthetic paired inputs for the CLI. Retain one losing site."""
    plan = {"schema": "sovereign.paired-plan.v1", "profile": "product",
            "arms": {"candidate": "synthetic-a", "baseline": "synthetic-b"}, "seed": 33,
            "sites": ["fixture-east", "fixture-west"], "workloads": ["job-refund"], "blocks": 8,
            "cost_unit": "illustrative", "minimum_gain_ppm": 100_000, "maximum_p95_regression_ppm": 100_000,
            "conditions": {k: digest(["fixture", k]) for k in ("semantics", "finality", "trust", "availability",
                                                                "limits", "environment", "cost_schedule", "oracle")}}
    pairs = []
    for site, workload, block in schedule(plan):
        pair = {"site": site, "workload": workload, "block": block,
                "first": order(plan["seed"], site, workload, block)}
        for name in ARMS:
            delivery = 95 if name == "baseline" else (75 if site == "fixture-east" else 110)
            pair[name] = {"version": plan["arms"][name], "conditions_sha256": digest(plan["conditions"]),
                          "effects_sha256": digest({"source": 70, "recipient": 30, "escrow": 0}),
                          "trace_sha256": digest([site, workload, block, name]), "offered": 3, "accepted": 1,
                          "refunded": 1, "refused": 1, "pending": 0, "timeouts": 0, "p95_ms": 40,
                          "costs": {field: delivery if field == "delivery" else 1 for field in COSTS},
                          "oracle_passed": True, "cold_recovery": True}
        pairs.append(pair)
    return {"plan": plan, "pairs": pairs}
