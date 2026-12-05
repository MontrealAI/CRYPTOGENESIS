#!/usr/bin/env python3
"""Compare exact warm and calibrated portable R18 evidence over an explicit lifecycle."""

import argparse
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path
import sys


GIB = Decimal(2**30)
NANOSECONDS = Decimal(10**9)
FIELDS = ("reader_wire_bytes", "source_ingest_bytes", "cpu_ns", "storage_byte_months")


@dataclass(frozen=True)
class Resources:
    reader_wire_bytes: int = 0
    source_ingest_bytes: int = 0
    cpu_ns: int = 0
    storage_byte_months: Decimal = Decimal(0)

    def __add__(self, other):
        return Resources(*(getattr(self, name) + getattr(other, name) for name in FIELDS))

    def __sub__(self, other):
        return Resources(*(getattr(self, name) - getattr(other, name) for name in FIELDS))

    def __mul__(self, count):
        return Resources(*(getattr(self, name) * count for name in FIELDS))


@dataclass(frozen=True)
class Workload:
    revisions: int = 2
    fresh_per_revision: int = 0
    warm_readers: int = 1
    warm_batches: int = 1
    months_per_revision: Decimal = Decimal(1)
    catalogue_extra_bytes: int = 0
    request_bytes: int = 0
    catalogue_auth_cpu_ns: int = 0
    warm_refresh_cpu_ns: int = 0
    warm_lookup_cpu_ns: int = 0
    successor_persist_cpu_ns: int = 0
    exact_reply_encode_cpu_ns: int = 0
    portable_reply_encode_cpu_ns: int = 0
    warm_cache: str = "compressed"
    cache_same_reply: bool = False


@dataclass(frozen=True)
class Rates:
    reader_wire_per_gib: Decimal = Decimal(0)
    source_ingest_per_gib: Decimal = Decimal(0)
    cpu_per_second: Decimal = Decimal(0)
    storage_per_gib_month: Decimal = Decimal(0)
    portable_other_minus_exact: Decimal = Decimal(0)


def comparison(data, workload, fresh):
    fixed = data["measured_calibration"]
    transition = data["ordinary_warm_transition"]
    exact, portable, common = {}, {}, {}
    for phase, count in (("initial", 1), ("successor", workload.revisions - 1)):
        if count == 0:
            continue
        stage = data["phases"][phase]
        first = phase == "initial"
        warm = workload.warm_readers
        replies = fresh + warm * workload.warm_batches
        readers = fresh + warm
        proof_constructions = min(1, replies) if workload.cache_same_reply else replies
        cold = stage["cold_reply"]
        measured = stage["measured_query"]
        direct_auth = measured["direct_receiver_verification"]["cpu_ns"]
        exact_refresh = cold["whole_sources"] if first else transition["needed_compressed_bytes"]
        warm_auth = direct_auth if first else workload.warm_refresh_cpu_ns
        exact_replies = fresh + warm * bool(exact_refresh)
        exact_build_count = exact_replies
        if workload.cache_same_reply:
            exact_build_count = min(1, exact_replies) if first else min(1, fresh) + min(1, warm * bool(exact_refresh))
        initial_calibrate = fixed["initial_calibration"]["cpu_ns"] + fixed["retain"]["cpu_ns"]
        incremental_calibrate = (fixed["restore"]["cpu_ns"] + fixed["incremental_successor_calibration"]["cpu_ns"]
                                 + workload.successor_persist_cpu_ns)
        warm_store = stage[f"requested_{workload.warm_cache}_bytes"]

        common[phase] = Resources(
            reader_wire_bytes=(stage["catalogue_payload_bytes"] + workload.catalogue_extra_bytes) * readers,
            source_ingest_bytes=stage["authority_raw_bytes"] if first else transition["all_changed_raw_bytes"],
            cpu_ns=workload.catalogue_auth_cpu_ns * readers
                   + (0 if first else fixed["incremental_successor_fetch"]["cpu_ns"]),
            storage_byte_months=stage["authority_raw_bytes"] * workload.months_per_revision,
        ) * count
        exact[phase] = Resources(
            reader_wire_bytes=fresh * cold["whole_sources"] + warm * exact_refresh
                              + exact_replies * workload.request_bytes,
            cpu_ns=(fresh * direct_auth + warm * (warm_auth + workload.warm_batches * workload.warm_lookup_cpu_ns)
                    + exact_build_count * workload.exact_reply_encode_cpu_ns),
            storage_byte_months=warm_store * warm * workload.months_per_revision,
        ) * count
        portable[phase] = Resources(
            reader_wire_bytes=replies * (cold["proof_and_snapshot"] + workload.request_bytes),
            cpu_ns=((initial_calibrate if first else incremental_calibrate)
                    + proof_constructions * (measured["construction"]["cpu_ns"] + workload.portable_reply_encode_cpu_ns)
                    + replies * measured["receiver_verification"]["cpu_ns"]),
            storage_byte_months=(stage["authority_index_bytes"] + stage["snapshot_bytes"]) * workload.months_per_revision,
        ) * count
    return {"ordinary_exact": exact, "calibrated_portable": portable, "shared": common}


def total(groups, key):
    return sum(groups[key].values(), Resources())


def marginal(groups):
    return total(groups, "calibrated_portable") - total(groups, "ordinary_exact")


def price(resources, rates):
    return (resources.reader_wire_bytes * rates.reader_wire_per_gib / GIB
            + resources.source_ingest_bytes * rates.source_ingest_per_gib / GIB
            + resources.cpu_ns * rates.cpu_per_second / NANOSECONDS
            + resources.storage_byte_months * rates.storage_per_gib_month / GIB)


def crossover(fixed, slope, start):
    """Return an integer interval of fresh counts where fixed + slope*n is negative."""
    if slope == 0:
        return {"min_fresh": start, "max_fresh": None} if fixed < 0 else None
    threshold = -Fraction(fixed) / Fraction(slope)
    if slope < 0:
        return {"min_fresh": max(start, floor(threshold) + 1), "max_fresh": None}
    upper = ceil(threshold) - 1
    return {"min_fresh": start, "max_fresh": upper} if upper >= start else None


def priced_scenario(rates, at, at_zero, at_one, at_two):
    shared = price(total(at, "shared"), rates)
    ordinary = shared + price(total(at, "ordinary_exact"), rates)
    portable = shared + price(total(at, "calibrated_portable"), rates)
    known_delta = price(marginal(at), rates)
    zero = price(marginal(at_zero), rates) + rates.portable_other_minus_exact
    one = price(marginal(at_one), rates) + rates.portable_other_minus_exact
    further = price(marginal(at_two) - marginal(at_one), rates)
    # Cached producer encoding can make the first receiver discontinuous. Beyond
    # one receiver, the configured constant-demand workload is affine.
    positive_counts = crossover(one - further, further, 1)
    if zero < 0:
        separate_zero = {"min_fresh": 0, "max_fresh": 0}
        if positive_counts and positive_counts["min_fresh"] == 1:
            positive_counts["min_fresh"] = 0
            intervals = [positive_counts]
        else:
            intervals = [separate_zero] + ([positive_counts] if positive_counts else [])
    else:
        intervals = [positive_counts] if positive_counts else []
    return {"rates": asdict(rates), "priced_shared_cost": shared, "priced_ordinary_cost": ordinary,
            "priced_portable_cost_before_other_delta": portable,
            "portable_minus_ordinary_after_other_delta": known_delta + rates.portable_other_minus_exact,
            "portable_other_minus_exact_required_below": -known_delta,
            "portable_strictly_cheaper_fresh_per_revision_intervals": intervals}


def evaluate(data, workload, supplied_rates=None):
    if data["schema"] != "sovereign.r19.lifecycle-measurements.v1":
        raise ValueError("unrecognized pinned lifecycle input")
    at = comparison(data, workload, workload.fresh_per_revision)
    benchmark = [comparison(data, workload, fresh) for fresh in (0, 1, 2)]
    scenarios = {"wire_only_units_per_gib": Rates(reader_wire_per_gib=Decimal(1)),
                 "cpu_only_units_per_second": Rates(cpu_per_second=Decimal(1)),
                 "storage_only_units_per_gib_month": Rates(storage_per_gib_month=Decimal(1))}
    if supplied_rates is not None:
        scenarios["user_supplied_rate_scenario"] = supplied_rates
    fixed = data["measured_calibration"]
    return {
        "schema": "sovereign.r19.lifecycle-comparison.v1", "workload": asdict(workload),
        "input_pins": data["pins"], "r18_frozen_source_sha256": data["r18_freeze_sha256"],
        "resources_by_phase": {key: {phase: asdict(item) for phase, item in group.items()} for key, group in at.items()},
        "portable_minus_ordinary_resources": asdict(marginal(at)),
        "one_more_fresh_reader_per_revision_resources": asdict(marginal(benchmark[2]) - marginal(benchmark[1])),
        "measured_r18": {"calibration": fixed, "cold_evidence": {
            phase: {"reply": item["cold_reply"], "timing": item["measured_query"]} for phase, item in data["phases"].items()},
            "restore_plus_incremental_cpu_ns": fixed["restore"]["cpu_ns"] + fixed["incremental_successor_calibration"]["cpu_ns"],
            "ordinary_warm_change_only_reconstructed": data["ordinary_warm_transition"]},
        "scenarios": {name: priced_scenario(rates, at, *benchmark) for name, rates in scenarios.items()},
        "limitations": [
            "Unit-only sensitivities are arithmetic normalizations, not market prices or actual spend.",
            "A lifecycle beyond two revisions repeats the observed R18 successor profile as a sensitivity.",
            "Warm ordinary readers share exact scope and receive only required changed/new source files. Their cache may store compressed bytes.",
            "Portable readers receive the matched proof and snapshot per distinct batch. Already verified identical repeat requests can be reused locally by either arm.",
            "The source publisher retains the exact raw catalogue in both arms; the portable operator also retains calibrated rows and the current snapshot.",
            "The shared catalogue is distributed per receiver and revision. Extra envelope bytes, request sizes and catalogue authentication CPU are configurable, unmeasured by R18.",
            "Warm reader refresh/lookup, successor index persistence, compression CPU, and sender/reader storage behavior beyond the stated cache model were not measured for the matched lifecycle. Zero-valued knobs exclude these costs unless supplied.",
            "The R18 six-source warm authentication measure is preserved separately. It is not charged silently to the optimized four-source ordinary end reader.",
            "File-read bytes and timing are not network observations. No provider bill, personnel cost, electricity, authenticated transport tariffs, archival policy, operational service level or external assurance cost was measured.",
            "The fixed scopes do not rank portable proofs against every ordinary authenticated index or more advanced delta codec.",
        ],
        "complete_cost_established": False, "production_authority": False,
    }


def select_portfolio(data, workload, rates, allowances):
    """Choose only when one admissible delivery plan wins across supplied cost bounds."""
    names = {"ordinary_exact", "calibrated_portable", "cold_portable_warm_exact"}
    if rates is None or set(allowances) != names:
        raise ValueError("selection requires rates and an explicit allowance for each plan")
    complete = comparison(data, workload, workload.fresh_per_revision)
    common = total(complete, "shared")
    warm_only = comparison(data, replace(workload, fresh_per_revision=0), 0)
    cold_only = comparison(data, replace(workload, warm_readers=0), workload.fresh_per_revision)
    resources = {
        "ordinary_exact": common + total(complete, "ordinary_exact"),
        "calibrated_portable": common + total(complete, "calibrated_portable"),
        "cold_portable_warm_exact": common + total(warm_only, "ordinary_exact")
                                          + total(cold_only, "calibrated_portable"),
    }
    intervals = {}
    for name, allowance in sorted(allowances.items()):
        if allowance is None:
            continue
        if type(allowance) is not list or len(allowance) != 2:
            raise ValueError("each eligible plan requires a lower and upper additional cost")
        low, high = map(number, allowance)
        if low < 0 or high < low:
            raise ValueError("invalid additional cost bounds")
        cost = price(resources[name], rates)
        intervals[name] = {"low": cost + low, "high": cost + high,
                           "resources": asdict(resources[name])}
    winners = [
        name for name, estimate in intervals.items()
        if all(name == other or estimate["high"] < competing["low"]
               for other, competing in intervals.items())
    ]
    return {
        "decision": winners[0] if winners else "ABSTAIN",
        "eligible_cost_intervals": intervals,
        "scope": "Conditional model only. External eligibility must already cover exact delivery scope, "
                 "current evidence and trust. Additional cost bounds include all omitted costs per plan. "
                 "The comparison baseline's signed delta is replaced by these per-plan bounds.",
        "execution_authority": False,
    }


def nonnegative(value):
    result = int(value)
    if result < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative integer")
    return result


def number(value):
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("scenario inputs must be finite")
    return result


def read_rates(path):
    definitions = json.loads(path.read_bytes(), parse_float=Decimal)
    fields = asdict(Rates()).keys()
    if set(definitions) != fields:
        raise ValueError("rate file must supply all five documented fields")
    values = {key: number(value) for key, value in definitions.items()}
    if any(value < 0 for key, value in values.items() if key != "portable_other_minus_exact"):
        raise ValueError("unit rates must be nonnegative")
    return Rates(**values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measurements", type=Path, default=Path(__file__).with_name("measurements.json"))
    parser.add_argument("--measurements-sha256", help="Verify an independently retained measurement-file digest.")
    parser.add_argument("--rates", type=Path, help="Explicit user-supplied scenario unit rates in JSON.")
    parser.add_argument("--portfolio", type=Path,
                        help="Eligible plans and explicit per-plan omitted cost intervals in JSON.")
    numeric = ("revisions", "fresh-per-revision", "warm-readers", "warm-batches", "catalogue-extra-bytes",
               "request-bytes", "catalogue-auth-cpu-ns", "warm-refresh-cpu-ns", "warm-lookup-cpu-ns",
               "successor-persist-cpu-ns", "exact-reply-encode-cpu-ns", "portable-reply-encode-cpu-ns")
    defaults = Workload()
    for option in numeric:
        parser.add_argument(f"--{option}", type=nonnegative, default=getattr(defaults, option.replace("-", "_")))
    parser.add_argument("--months-per-revision", type=number, default=defaults.months_per_revision)
    parser.add_argument("--warm-cache", choices=("compressed", "raw"), default=defaults.warm_cache)
    parser.add_argument("--cache-same-reply", action="store_true", help="Amortize server work for identical wire replies.")
    values = vars(parser.parse_args())
    measurements, rates_path = values.pop("measurements"), values.pop("rates")
    measurement_pin = values.pop("measurements_sha256")
    portfolio = values.pop("portfolio")
    workload = Workload(**values)
    if workload.revisions < 1 or workload.warm_batches < 1 or workload.months_per_revision < 0:
        parser.error("require at least one revision, one warm batch, and nonnegative retained months")
    try:
        supplied = read_rates(rates_path) if rates_path else None
        raw = measurements.read_bytes()
        observed_pin = sha256(raw).hexdigest()
        if measurement_pin is not None and measurement_pin != observed_pin:
            raise ValueError("lifecycle measurement digest differs")
        data = json.loads(raw)
        result = evaluate(data, workload, supplied)
        if portfolio is not None:
            allowances = json.loads(portfolio.read_bytes(), parse_float=Decimal)
            if type(allowances) is not dict:
                raise ValueError("portfolio must be an object keyed by plan")
            result["conditional_portfolio"] = select_portfolio(data, workload, supplied, allowances)
        result["measurements_sha256"] = observed_pin
    except (OSError, KeyError, ValueError, ArithmeticError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
