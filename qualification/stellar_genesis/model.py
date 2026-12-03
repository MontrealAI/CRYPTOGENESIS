"""Dimensioned workload, propagation and power scenarios. Run from any directory."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = 299_792_458
AU = 149_597_870_700
DAY = 86_400
JULIAN_YEAR = 31_557_600
LIGHT_YEAR = C * JULIAN_YEAR
L_SUN = Decimal("3.828e26")
SIGMA = Decimal("5.670374419e-8")
PI = Decimal("3.1415926535897932384626433832795028841971693993751")
DISTANCE = {"km": 1_000, "au": AU, "ly": LIGHT_YEAR}
HORIZONS = [
    "GENESIS",
    "PLANETARY",
    "CIVILIZATIONAL",
    "ORBITAL",
    "INTERPLANETARY",
    "STELLAR",
    "BEYOND",
]


def fraction(value, *, positive=False):
    if isinstance(value, bool):
        raise TypeError("boolean in numeric input")
    literal = str(value)
    if len(literal) > 96:
        raise ValueError("scenario number exceeds the parser's precision budget")
    try:
        numeric = Decimal(literal)
    except InvalidOperation as exc:
        raise ValueError(f"invalid finite number {value!r}") from exc
    if (
        not numeric.is_finite()
        or abs(numeric.as_tuple().exponent) > 80
        or abs(numeric.adjusted()) > 80
    ):
        raise ValueError("scenario number outside the supported decimal range")
    number = Fraction(numeric)
    if number < 0 or (positive and number == 0):
        raise ValueError("input outside nonnegative or positive physical range")
    return number


def percentage(value):
    number = fraction(value)
    if number > 100:
        raise ValueError("percentage must lie between zero and 100")
    return number / 100


def integer(value):
    result = fraction(value, positive=True)
    if result.denominator != 1:
        raise ValueError("count must be a positive integer")
    return int(result)


def link_delay(distance, unit):
    if unit not in DISTANCE:
        raise ValueError(f"unknown distance unit {unit!r}")
    return fraction(distance) * DISTANCE[unit] / C


def workload(p):
    actors = integer(p["participant_count"])
    domains = integer(p["domains"])
    demand = (
        actors
        * percentage(p["active_percent"])
        * fraction(p["events_per_active_participant_day"])
        / DAY
    )
    cross = demand * percentage(p["cross_domain_percent"])
    raw = demand * DAY * integer(p["event_bytes"])
    replicas = integer(p["retention_replicas"])
    batch = integer(p["events_per_batch"])
    # Amortized commitment rate assumes full batches. An idle domain can wait or flush a partial batch.
    roots = demand * DAY / batch * integer(p["commitment_bytes"])
    wire = integer(p["wire_bytes_per_cross_round"])
    shared_receipts = cross * DAY * wire
    link_Bps = fraction(p["link_megabit_per_second"], positive=True) * 10**6 / 8
    active = percentage(p["contact_percent"])
    arrival = cross * wire
    service = link_Bps * active
    outage = fraction(p["outage_hours"]) * 3600
    backlog = arrival * outage
    packet_slots = math.ceil(cross * outage)
    one_way = link_delay(p["path_distance"], p["distance_unit"])
    best_round = 2 * one_way + wire / link_Bps
    window = integer(p["pipeline_window"])
    hot_share = min(
        Fraction(1), fraction(p["hot_domain_to_mean"], positive=True) / domains
    )
    hottest = demand * fraction(p["peak_to_mean"], positive=True) * hot_share
    science = (
        domains
        * integer(p["scientific_instruments_per_domain"])
        * fraction(p["instrument_bytes_per_second"])
        * percentage(p["science_recording_percent"])
        * DAY
    )
    read_Bps = fraction(p["archive_read_MBps"], positive=True) * 10**6
    return {
        "economic_events_s": demand,
        "cross_operations_s": cross,
        "mean_local_events_s": demand / domains,
        "peak_busiest_domain_events_s": hottest,
        "one_way_vacuum_s": one_way,
        "round_trip_floor_s": best_round,
        "one_outstanding_rounds_s": min(service / wire, 1 / best_round),
        "pipelined_rounds_s": min(service / wire, window / best_round),
        "wire_arrival_Bps": arrival,
        "duty_adjusted_service_Bps": service,
        "outage_backlog_bytes": backlog,
        "steady_ingress_whole_round_slots": packet_slots,
        "steady_ingress_whole_round_buffer_bytes": packet_slots * wire,
        "catchup_s": 0
        if backlog == 0
        else (backlog / (service - arrival) if service > arrival else None),
        "stable_continuous_ingress": service >= arrival,
        "headroom_to_drain": service > arrival,
        "raw_bytes_per_global_full_copy_day": raw,
        "raw_bytes_all_retention_replicas_day": raw * replicas,
        "amortized_commitment_bytes_day": roots,
        "cross_receipts_bytes_day": shared_receipts,
        "coordinator_summary_bytes_day": roots + shared_receipts,
        "busiest_domain_raw_bytes_day": raw * hot_share,
        "archive_read_floor_for_one_raw_day_s": raw / read_Bps,
        "illustrative_one_day_replica_storage_CAD_month": raw
        * replicas
        / 10**9
        * fraction(p["illustrative_storage_CAD_per_GB_month"]),
        "scientific_payload_bytes_day": science,
    }


def decimal(value):
    num = fraction(value)
    return Decimal(num.numerator) / Decimal(num.denominator)


def unit_share(value):
    number = decimal(value)
    if number > 1:
        raise ValueError("fraction must be at most one")
    return number


def radiation(p, captured, temperature):
    with localcontext() as ctx:
        ctx.prec = 45
        area_fraction = unit_share(captured)
        radius = decimal(p["collector_radius_au"]) * AU
        efficiency, emissivity = (
            unit_share(p["delivery_efficiency"]),
            unit_share(p["emissivity"]),
        )
        temp, background = decimal(temperature), decimal(p["background_kelvin"])
        years = decimal(p["illustrative_deployment_years"])
        if radius <= 0 or temp <= background or emissivity <= 0 or years <= 0:
            raise ValueError(
                "invalid radius, radiating temperature, emissivity or assembly timescale"
            )
        intercepted = L_SUN * area_fraction
        delivered = intercepted * efficiency
        load = delivered * unit_share(p["waste_fraction_of_delivered"])
        surface = 4 * PI * radius**2 * area_fraction
        radiator = load / (emissivity * SIGMA * (temp**4 - background**4))
        mass = surface * decimal(p["illustrative_collector_kg_per_projected_m2"])
        compute = delivered * unit_share(p["compute_share_of_delivered"])
        return {
            "captured_fraction": area_fraction,
            "temperature_K": temp,
            "intercepted_W": intercepted,
            "delivered_W": delivered,
            "delivered_J_per_Julian_year": delivered * JULIAN_YEAR,
            "waste_heat_W": load,
            "projected_collector_m2": surface,
            "one_sided_radiator_m2": radiator,
            "illustrative_collector_mass_kg": mass,
            "assembly_kg_per_year": mass / years,
            "conditional_compute_ops_s": [
                compute * decimal(v) for v in p["illustrative_operations_per_joule"]
            ],
        }


def encoded(v):
    if isinstance(v, Fraction):
        return str(v)
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, dict):
        return {k: encoded(x) for k, x in v.items()}
    if isinstance(v, list):
        return [encoded(x) for x in v]
    return v


def columns(scenario, common, index):
    result = {"distance_unit": scenario["distance_unit"]}
    for key, pair in {**common, **scenario}.items():
        if key in ("horizon", "distance_unit"):
            continue
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"{key} needs two scenario values")
        result[key] = pair[index]
    return result


def evaluate(spec):
    if [row["horizon"] for row in spec["horizons"]] != HORIZONS or len(
        spec["case_names"]
    ) != 2:
        raise ValueError(
            "expected seven distinct named horizons and two workload cases"
        )
    cases = []
    for row in spec["horizons"]:
        for j, label in enumerate(spec["case_names"]):
            args = columns(row, spec["common"], j)
            cases.append(
                {
                    "horizon": row["horizon"],
                    "case": label,
                    "inputs": args,
                    "outputs": workload(args),
                }
            )
    energy = spec["energy"]
    thermal = [
        radiation(energy, f, t)
        for f in energy["captured_fraction_of_nominal_star"]
        for t in energy["radiator_kelvin"]
    ]
    return encoded(
        {
            "schema": "stellar-genesis.capacity-and-physics.v1",
            "classification": "calculated scenarios, no production observations",
            "arithmetic": "Non-integral workload values are exact rational strings; energy quantities use decimal precision of 45 digits with stated rounded constants.",
            "workloads": cases,
            "energy": thermal,
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assumptions", type=Path, default=HERE / "scenarios.json")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    raw = args.assumptions.read_bytes()
    res = evaluate(json.loads(raw))
    res["assumptions_sha256"] = hashlib.sha256(raw).hexdigest()
    if args.csv:
        rows = [
            {"horizon": c["horizon"], "case": c["case"], **c["outputs"]}
            for c in res["workloads"]
        ]
        with args.csv.open("w", encoding="utf-8", newline="") as out:
            w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    content = json.dumps(res, indent=2, sort_keys=True) + "\n"
    if args.json:
        args.json.write_text(content, encoding="utf-8")
    else:
        print(content, end="")


if __name__ == "__main__":
    main()
