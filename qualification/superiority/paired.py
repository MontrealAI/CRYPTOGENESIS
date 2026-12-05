"""Assess preregistered paired workloads from hash-bound observer traces."""

from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re

from cryptogenesis.codec import MAX_BYTES, canonical, loads


ARMS = ("candidate", "reference")
LANES = {"execution", "l1-service", "l2-service", "productive-service"}
OUTCOMES = ("finalized", "included", "refused", "failed", "timed_out")
STATES = {"PASS", "FAIL", "BLOCKED", "NOT RUN", "ABSTAIN"}
INVARIANTS = ("authorization", "conservation", "exactly_once", "state_integrity",
              "finality_safety", "availability", "recovery")
COSTS = ("compute", "energy", "storage", "network", "verification_recovery", "labor",
         "capital_security", "external")
RESOURCES = ("cpu_ns", "peak_resident_bytes", "persistent_end_bytes", "persistent_bytes_written",
             "network_tx_bytes", "network_rx_bytes", "energy_millijoules", "operator_seconds")
CONDITIONS = ("prospective_registration", "equivalent_service", "matched_budget", "independent_reproduction")
TARGETS = {"throughput": (Fraction(2), "higher"), "p95_finality": (Fraction(1, 2), "lower"),
           "complete_cost": (Fraction(7, 10), "lower")}
TRACE_LINE_LIMIT = 4096


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, names, label):
    require(type(value) is dict and value.keys() == set(names), f"invalid {label} fields")


def digest(value, label):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, f"invalid {label} SHA-256")


def number(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"invalid {label}")
    return value


def text(value, label):
    require(type(value) is str and bool(value.strip()), f"missing {label}")


def read_pin(path, pin):
    digest(pin, str(path))
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES and sha256(raw).hexdigest() == pin, f"document exceeds limit or differs from pin: {path}")
    return loads(raw)


def indexed(items, key, label):
    require(type(items) is list, f"invalid {label} list")
    rows = {}
    for item in items:
        require(type(item) is dict and key in item, f"missing {label} key")
        text(item[key], label)
        require(item[key] not in rows, f"duplicate {label} {item[key]}")
        rows[item[key]] = item
    return rows


def read_plan(plan):
    fields(plan, ("schema", "lane", "comparison_budget", "service_sha256", "budget_sha256", "oracle_sha256",
                  "cost_unit", "prices_sha256", "implementations", "cases"), "plan")
    require(plan["schema"] == "sovereign.paired-measurement-plan.v1" and plan["lane"] in LANES, "unknown comparison lane")
    require(plan["comparison_budget"] in ("equal-resources", "equal-cost"), "declare a matched budget method")
    for key in ("service_sha256", "budget_sha256", "oracle_sha256", "prices_sha256"):
        digest(plan[key], key)
    text(plan["cost_unit"], "cost unit")
    fields(plan["implementations"], ARMS, "implementations")
    for arm in plan["implementations"].values():
        fields(arm, ("name", "version", "config_sha256", "artifact_sha256"), "implementation")
        text(arm["name"], "name")
        text(arm["version"], "version")
        digest(arm["config_sha256"], "configuration")
        digest(arm["artifact_sha256"], "implementation")
    cases = indexed(plan["cases"], "id", "case")
    for case in cases.values():
        fields(case, ("id", "split", "workload_sha256", "schedule_sha256", "offer_count", "window_start_ns",
                      "window_end_ns", "drain_end_ns", "trials"), "case")
        require(case["split"] in ("primary", "held-out"), "invalid workload split")
        digest(case["workload_sha256"], "workload")
        digest(case["schedule_sha256"], "offer schedule")
        number(case["offer_count"], "offer count", 1)
        start, end, drain = (number(case[key], key) for key in ("window_start_ns", "window_end_ns", "drain_end_ns"))
        require(start < end <= drain, "invalid measurement and drain windows")
        trials = indexed(case["trials"], "id", "trial")
        for trial in trials.values():
            fields(trial, ("id", "seed", "first"), "trial registration")
            number(trial["seed"], "seed")
            require(trial["first"] in ARMS, "invalid paired execution order")
        require(trials and len({row["seed"] for row in trials.values()}) == len(trials), "paired trial seeds must be distinct")
    require({case["split"] for case in cases.values()} == {"primary", "held-out"}, "primary and held-out cases are required")
    require(len({case["workload_sha256"] for case in cases.values()}) == len(cases), "workload reused across cases")
    return cases


def quantities(values):
    values.sort()
    return {**{f"p{pct}": values[(pct * len(values) + 99) // 100 - 1] if values else None for pct in (50, 95, 99)},
            "max": values[-1] if values else None}


def trace_summary(directory, run, case):
    name = run["trace"]
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.jsonl", name) is not None, "invalid trace name")
    path = (directory / name).resolve(strict=True)
    require(path.parent == directory.resolve() and path.is_file(), "trace escapes the regular evidence directory")
    digest(run["trace_sha256"], "trace")
    trace_hash, schedule_hash = sha256(), sha256()
    bounds = case["window_start_ns"], case["window_end_ns"], case["drain_end_ns"]
    start, end, cutoff = bounds
    counts = Counter(dict.fromkeys(OUTCOMES, 0))
    seen, latencies, admission = set(), [], []
    previous = expected = finalized = within_window = failures = unchecked = 0
    with path.open("rb") as stream:
        for _ in range(case["offer_count"]):
            raw = stream.readline(TRACE_LINE_LIMIT + 1)
            require(0 < len(raw) <= TRACE_LINE_LIMIT, "missing or oversized offer record")
            trace_hash.update(raw)
            row = loads(raw)
            fields(row, ("id", "offer_ns", "expect", "admitted_ns", "result_ns", "outcome", "proof_sha256", "oracle"), "offer")
            identity, offer = row["id"], number(row["offer_ns"], "offer time")
            text(identity, "offer identity")
            require(identity not in seen and previous <= offer < end, "duplicate identity or unscheduled offer")
            seen.add(identity)
            previous = offer
            expect, outcome, oracle = row["expect"], row["outcome"], row["oracle"]
            require(expect in ("accept", "refuse") and outcome in OUTCOMES and oracle in STATES, "invalid offer verdict")
            schedule_hash.update(canonical([identity, offer, expect]) + b"\n")
            admitted, result = row["admitted_ns"], row["result_ns"]
            if admitted is not None:
                require(offer <= number(admitted, "admission time") <= cutoff, "admission outside observation interval")
            if outcome == "timed_out":
                require(result is None, "a timeout cannot have a result time")
            else:
                require((offer if admitted is None else admitted) <= number(result, "result time") <= cutoff,
                        "result outside observation interval")
            if outcome in ("finalized", "refused") or row["proof_sha256"] is not None:
                digest(row["proof_sha256"], "outcome proof")
            require(outcome != "finalized" or admitted is not None, "finality requires observed admission")
            counts[outcome] += 1
            failures += oracle == "FAIL" or (expect == "refuse" and outcome != "refused")
            unchecked += oracle not in ("PASS", "FAIL")
            correct = expect == "accept" and outcome == "finalized" and oracle == "PASS"
            finalized += correct
            within_window += correct and start <= result < end
            if expect == "accept" and offer >= start:
                expected += 1
                if admitted is not None:
                    admission.append(admitted - offer)
                if correct:
                    latencies.append(result - offer)
        require(not stream.read(1), "trace contains unregistered offers")
    require(trace_hash.hexdigest() == run["trace_sha256"], "trace differs from pinned bytes")
    require(schedule_hash.hexdigest() == case["schedule_sha256"], "offers differ from the common registered schedule")
    return {"outcomes": dict(counts), "verified_finalized_total": finalized, "verified_finalized_in_window": within_window,
            "expected_economic_offers_in_window": expected, "economic_offers_without_verified_finality": expected - len(latencies),
            "outcome_oracle_failures": failures, "unchecked_outcomes": unchecked, "observed_admission_delay_ns": quantities(admission),
            "observed_finalized_latency_ns": quantities(latencies)}


def arm_summary(plan, case, directory, arm, data):
    fields(data, ("trace", "trace_sha256", "artifact_sha256", "config_sha256", "raw_evidence_sha256", "finality_kind",
                  "invariants", "conformance", "resources", "costs"), "arm")
    for key in ("artifact_sha256", "config_sha256"):
        require(data[key] == plan["implementations"][arm][key], f"{arm} changed its registered implementation")
    digest(data["raw_evidence_sha256"], "raw evidence")
    require(data["finality_kind"] in ("consensus", "settlement", "inclusion", "execution"), "unknown finality kind")
    fields(data["invariants"], INVARIANTS, "invariant verdicts")
    require(all(value in STATES for value in data["invariants"].values()), "unknown invariant verdict")
    coverage = data["conformance"]
    fields(coverage, ("applicable", "passed", "coverage_sha256"), "conformance")
    total, passed = number(coverage["applicable"], "applicable cases", 1), number(coverage["passed"], "passing cases")
    require(passed <= total, "conformance numerator exceeds denominator")
    digest(coverage["coverage_sha256"], "coverage and exclusions")
    fields(data["resources"], RESOURCES, "resource counters")
    for counter, amount in data["resources"].items():
        if amount is not None:
            number(amount, counter)
    costs = data["costs"]
    fields(costs, ("unit", "prices_sha256", "categories"), "cost")
    require(costs["unit"] == plan["cost_unit"] and costs["prices_sha256"] == plan["prices_sha256"], "cost units or price basis differ")
    fields(costs["categories"], COSTS, "cost categories")
    for category, amount in costs["categories"].items():
        if amount is not None:
            number(amount, category)
    result = trace_summary(directory, data, case)
    observations = list(data["invariants"].values())
    integrity = "PASS"
    if "FAIL" in observations or result["outcome_oracle_failures"]:
        integrity = "FAIL"
    elif any(value != "PASS" for value in observations) or result["unchecked_outcomes"]:
        integrity = "BLOCKED"
    cost_values = costs["categories"].values()
    amount = sum(cost_values) if None not in cost_values else None
    accepted = result["verified_finalized_total"]
    window = case["window_end_ns"] - case["window_start_ns"]
    return {**result, **data, "conformance_decision": "PASS" if passed == total else "FAIL",
            "integrity_decision": integrity, "complete_cost_in_registered_units": amount,
            "verified_finalized_per_second": str(Fraction(result["verified_finalized_in_window"] * 10**9, window)),
            "complete_cost_per_verified_finalized": str(Fraction(amount, accepted)) if amount is not None and accepted else None}


def median_interval(samples):
    """Distribution-free central interval for the paired median, conditional on independent pairs."""
    n = len(samples)
    ordered = sorted(samples)
    tail = 0
    interval = None
    for k in range(1, (n + 1) // 2 + 1):
        tail += comb(n, k - 1)
        coverage = 1 - Fraction(2 * tail, 2 ** n)
        if coverage < Fraction(95, 100):
            break
        interval = ordered[k - 1], ordered[n - k], coverage
    return interval


def measure(arm, metric):
    if metric == "throughput":
        return arm["verified_finalized_in_window"]
    if metric == "p95_finality":
        if arm["economic_offers_without_verified_finality"] == 0:
            return arm["observed_finalized_latency_ns"]["p95"]
        return None
    amount, accepted = arm["complete_cost_in_registered_units"], arm["verified_finalized_total"]
    return Fraction(amount, accepted) if amount is not None and accepted else None


def metric_verdict(metric, pairs, blocker):
    target, direction = TARGETS[metric]
    base = {"target": str(target), "direction": direction, "ratio": "candidate/reference"}
    if blocker:
        return {**base, **blocker}
    values = [(measure(pair["candidate"], metric), measure(pair["reference"], metric)) for pair in pairs]
    if any(left is None or right is None or right == 0 for left, right in values):
        return {**base, "status": "BLOCKED", "reason": "incomplete metric, censored finality or zero reference denominator"}
    ratios = [Fraction(left) / Fraction(right) for left, right in values]
    interval = median_interval(ratios)
    if interval is None:
        return {**base, "status": "ABSTAIN", "reason": "too few independent pairs for a 95% median interval",
                "paired_ratios": list(map(str, ratios))}
    low, high, coverage = interval
    passes = low >= target if direction == "higher" else high <= target
    fails = high < target if direction == "higher" else low > target
    return {**base, "status": "PASS" if passes else "FAIL" if fails else "ABSTAIN", "paired_ratios": list(map(str, ratios)),
            "median_interval": [str(low), str(high)], "interval_coverage_lower_bound": str(coverage)}


def evaluate(plan, observations, directory, *, plan_pin, observations_pin, review=None, review_pin=None):
    """Evaluate already hash-checked plan, observation and optional review documents."""
    digest(plan_pin, "plan")
    digest(observations_pin, "observations")
    require((review is None) == (review_pin is None), "review and retained review pin must be supplied together")
    cases = read_plan(plan)
    fields(observations, ("schema", "plan_sha256", "cases"), "observations")
    require(observations["schema"] == "sovereign.paired-observations.v1" and observations["plan_sha256"] == plan_pin,
            "observations use a different plan")
    evidence = indexed(observations["cases"], "id", "observed case")
    require(evidence.keys() <= cases.keys(), "unregistered cases in observations")
    reviewed = False
    if review is not None:
        digest(review_pin, "review")
        fields(review, ("schema", "plan_sha256", "observations_sha256", "conditions", "review_evidence_sha256"), "review")
        require(review["schema"] == "sovereign.paired-comparability-review.v1" and review["plan_sha256"] == plan_pin
                and review["observations_sha256"] == observations_pin, "review refers to other evidence")
        digest(review["review_evidence_sha256"], "review evidence")
        fields(review["conditions"], CONDITIONS, "review conditions")
        require(all(value in STATES for value in review["conditions"].values()), "unknown review verdict")
        reviewed = all(value == "PASS" for value in review["conditions"].values())
    results, seen_evidence = [], set()
    for identity, case in cases.items():
        enrolled = indexed(case["trials"], "id", "trial")
        observed = evidence.get(identity, {"id": identity, "trials": []})
        fields(observed, ("id", "trials"), "observed case")
        observations_by_id = indexed(observed["trials"], "id", "observed trial")
        require(observations_by_id.keys() <= enrolled.keys(), "unregistered observations in case")
        pairs = []
        for key in enrolled:
            if key not in observations_by_id:
                continue
            trial = observations_by_id[key]
            fields(trial, ("id", "seed", "first", "arms"), "trial evidence")
            require({name: trial[name] for name in ("id", "seed", "first")} == enrolled[key], "paired seed or order changed")
            fields(trial["arms"], ARMS, "paired arms")
            pairs.append({"trial": key, **{arm: arm_summary(plan, case, directory, arm, trial["arms"][arm]) for arm in ARMS}})
        arms = [pair[arm] for pair in pairs for arm in ARMS]
        for row in arms:
            evidence_pin = row["raw_evidence_sha256"]
            require(evidence_pin not in seen_evidence, "paired observations reuse raw evidence")
            seen_evidence.add(evidence_pin)
        missing = sorted(enrolled.keys() - observations_by_id.keys())
        blocker = None
        if not pairs:
            blocker = {"status": "NOT RUN", "reason": "no paired observations"}
        elif missing:
            blocker = {"status": "BLOCKED", "reason": "missing registered pairs"}
        elif any(row["conformance_decision"] != "PASS" or row["integrity_decision"] != "PASS" for row in arms):
            blocker = {"status": "BLOCKED", "reason": "conformance or essential integrity did not pass"}
        elif not reviewed:
            blocker = {"status": "BLOCKED", "reason": "eligible independent registration and comparability review unavailable"}
        elif plan["lane"] == "execution":
            blocker = {"status": "ABSTAIN", "reason": "execution lane does not measure finalized economic service"}
        elif any(row["finality_kind"] != ("consensus" if plan["lane"] == "l1-service" else "settlement") for row in arms):
            blocker = {"status": "BLOCKED", "reason": "observers lack the registered service finality boundary"}
        results.append({"id": identity, "split": case["split"], "workload_sha256": case["workload_sha256"],
                        "window_ns": case["window_end_ns"] - case["window_start_ns"], "missing_trials": missing,
                        "metrics": {key: metric_verdict(key, pairs, blocker) for key in TARGETS}, "observed_trials": pairs})
    return {"schema": "sovereign.paired-measurement-report.v1", "lane": plan["lane"], "comparison_budget": plan["comparison_budget"],
            "implementations": plan["implementations"], "plan_sha256": plan_pin, "observations_sha256": observations_pin,
            "review_sha256": review_pin, "review": review, "cases": results}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--observations-sha256", required=True)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--review-sha256")
    args = parser.parse_args()
    if bool(args.review) != bool(args.review_sha256):
        parser.error("--review and --review-sha256 must be supplied together")
    try:
        plan, observations = read_pin(args.plan, args.plan_sha256), read_pin(args.observations, args.observations_sha256)
        review = read_pin(args.review, args.review_sha256) if args.review else None
        report = evaluate(plan, observations, args.observations.parent, plan_pin=args.plan_sha256,
                          observations_pin=args.observations_sha256, review=review, review_pin=args.review_sha256)
    except (ValueError, OSError, TypeError) as error:
        parser.exit(1, f"paired measurement: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
