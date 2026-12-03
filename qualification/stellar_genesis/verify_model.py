"""Independently reconstruct the dimensional results and exercise declared boundary cases."""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from decimal import ROUND_CEILING, getcontext
from decimal import Decimal as D
from pathlib import Path

import model

getcontext().prec = 65
T = D(86400)
UNITS = {"km": D(1000), "au": D(149597870700), "ly": D(299792458) * D(31557600)}


def number(x):
    fields = str(x).split("/")
    return D(fields[0]) if len(fields) == 1 else D(fields[0]) / D(fields[1])


def same(actual, expected):
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            same(a, b) for a, b in zip(actual, expected)
        )
    if expected is None or isinstance(expected, bool):
        return actual is expected
    return abs(number(actual) - expected) <= max(D(1), abs(expected)) * D("1e-40")


def reconstruct(p):
    q = lambda key: D(str(p[key]))
    count_day = (
        q("participant_count")
        * q("events_per_active_participant_day")
        * q("active_percent")
        / 100
    )
    foreign_day = count_day * q("cross_domain_percent") / 100
    payload_day = foreign_day * q("wire_bytes_per_cross_round")
    throughput = q("link_megabit_per_second") * 125000
    provided_day = throughput * q("contact_percent") * T / 100
    flight = q("path_distance") * UNITS[p["distance_unit"]] / 299792458
    cycle = flight * 2 + q("wire_bytes_per_cross_round") / throughput
    inflight = payload_day * q("outage_hours") / 24
    slots = (foreign_day * q("outage_hours") / 24).to_integral_value(
        rounding=ROUND_CEILING
    )
    surplus = provided_day - payload_day
    full = count_day * q("event_bytes")
    copies = full * q("retention_replicas")
    busy = min(D(1), q("hot_domain_to_mean") / q("domains"))
    proof_headers = count_day * q("commitment_bytes") / q("events_per_batch")
    rounds_per_day = provided_day / q("wire_bytes_per_cross_round")
    return {
        "economic_events_s": count_day / T,
        "cross_operations_s": foreign_day / T,
        "mean_local_events_s": count_day / T / q("domains"),
        "peak_busiest_domain_events_s": count_day * busy * q("peak_to_mean") / T,
        "one_way_vacuum_s": flight,
        "round_trip_floor_s": cycle,
        "one_outstanding_rounds_s": min(rounds_per_day, T / cycle) / T,
        "pipelined_rounds_s": min(rounds_per_day, q("pipeline_window") * T / cycle) / T,
        "wire_arrival_Bps": payload_day / T,
        "duty_adjusted_service_Bps": provided_day / T,
        "outage_backlog_bytes": inflight,
        "steady_ingress_whole_round_slots": slots,
        "steady_ingress_whole_round_buffer_bytes": slots
        * q("wire_bytes_per_cross_round"),
        "catchup_s": D(0)
        if inflight == 0
        else (inflight * T / surplus if surplus > 0 else None),
        "stable_continuous_ingress": surplus >= 0,
        "headroom_to_drain": surplus > 0,
        "raw_bytes_per_global_full_copy_day": full,
        "raw_bytes_all_retention_replicas_day": copies,
        "amortized_commitment_bytes_day": proof_headers,
        "cross_receipts_bytes_day": payload_day,
        "coordinator_summary_bytes_day": proof_headers + payload_day,
        "busiest_domain_raw_bytes_day": full * busy,
        "archive_read_floor_for_one_raw_day_s": full / (q("archive_read_MBps") * 10**6),
        "illustrative_one_day_replica_storage_CAD_month": copies
        * q("illustrative_storage_CAD_per_GB_month")
        / 10**9,
        "scientific_payload_bytes_day": q("science_recording_percent")
        / 100
        * T
        * q("instrument_bytes_per_second")
        * q("scientific_instruments_per_domain")
        * q("domains"),
    }


def physical(record, e):
    f, t = number(record["captured_fraction"]), number(record["temperature_K"])
    sun = D("3.828e26")
    r = number(e["collector_radius_au"]) * UNITS["au"]
    pi = D("3.1415926535897932384626433832795028841971693993751")
    incident = sun / (4 * pi * r * r)
    input_power = sun * f
    area = input_power / incident
    output = input_power * number(e["delivery_efficiency"])
    waste = output * number(e["waste_fraction_of_delivered"])
    flux = (
        number(e["emissivity"])
        * D("5.670374419e-8")
        * (t**4 - number(e["background_kelvin"]) ** 4)
    )
    mass = area * number(e["illustrative_collector_kg_per_projected_m2"])
    return {
        "captured_fraction": f,
        "temperature_K": t,
        "intercepted_W": input_power,
        "delivered_W": output,
        "delivered_J_per_Julian_year": output * 36525 * 864,
        "waste_heat_W": waste,
        "projected_collector_m2": area,
        "one_sided_radiator_m2": waste / flux,
        "illustrative_collector_mass_kg": mass,
        "assembly_kg_per_year": mass / number(e["illustrative_deployment_years"]),
        "conditional_compute_ops_s": [
            output * number(e["compute_share_of_delivered"]) * number(x)
            for x in e["illustrative_operations_per_joule"]
        ],
    }


def checked(spec, result):
    assert len(result["workloads"]) == 14 and len(result["energy"]) == 8
    fields = 0
    for case in result["workloads"]:
        expected = reconstruct(case["inputs"])
        got = case["outputs"]
        assert set(got) == set(expected)
        for key, value in expected.items():
            assert same(got[key], value), (
                case["horizon"],
                case["case"],
                key,
                got[key],
                value,
            )
            fields += 1
    for row in result["energy"]:
        expected = physical(row, spec["energy"])
        assert set(row) == set(expected)
        for key, value in expected.items():
            assert same(row[key], value), (key, row[key], value)
            fields += 1
    assert (
        498 < model.link_delay(1, "au") < 500 and model.link_delay(1, "ly") == 31557600
    )
    assert D("1.27") < number(model.link_delay(384400, "km")) < D("1.29")
    other = deepcopy(spec)
    other["energy"]["delivery_efficiency"] = 0.6
    changed = model.evaluate(other)
    assert changed["workloads"] == result["workloads"]
    assert number(changed["energy"][0]["delivered_W"]) == 2 * number(
        result["energy"][0]["delivered_W"]
    )
    p = deepcopy(result["workloads"][0]["inputs"])
    orig = model.workload(p)
    p["participant_count"] = 2 * int(p["participant_count"])
    double = model.workload(p)
    assert (
        double["economic_events_s"] == 2 * orig["economic_events_s"]
        and double["one_way_vacuum_s"] == orig["one_way_vacuum_s"]
    )
    # Exactly one 100-byte round/second against exactly 100 B/s of duty-adjusted service.
    p.update(
        participant_count=86400,
        active_percent=100,
        events_per_active_participant_day=1,
        cross_domain_percent=100,
        wire_bytes_per_cross_round=100,
        link_megabit_per_second="0.0008",
        contact_percent=100,
        outage_hours=1,
    )
    equal = model.workload(p)
    assert (
        equal["outage_backlog_bytes"] == 360000
        and equal["catchup_s"] is None
        and not equal["headroom_to_drain"]
    )
    p["contact_percent"] = 50
    assert (
        model.workload(p)["catchup_s"] is None
        and not model.workload(p)["stable_continuous_ingress"]
    )
    p["contact_percent"] = 0
    assert model.workload(p)["pipelined_rounds_s"] == 0
    p["link_megabit_per_second"] = "0.0016"
    p["contact_percent"] = 100
    assert model.workload(p)["catchup_s"] == 3600
    p["cross_domain_percent"] = 0
    assert model.workload(p)["catchup_s"] == 0
    negatives = [
        lambda: model.link_delay(1, "parsec-guess"),
        lambda: model.link_delay(-1, "km"),
        lambda: model.link_delay("nan", "au"),
        lambda: model.percentage(100.1),
        lambda: model.percentage(-1),
        lambda: model.integer("2.5"),
        lambda: model.integer(True),
        lambda: model.fraction("1e999999"),
        lambda: model.fraction("1e-999999"),
        lambda: model.fraction("9" * 200),
        lambda: model.radiation(spec["energy"], 1.01, 300),
        lambda: model.radiation(spec["energy"], 1, 3),
    ]
    for trial in negatives:
        try:
            trial()
        except (ValueError, TypeError):
            continue
        raise AssertionError("invalid input unexpectedly accepted")
    return {
        "workloads": 14,
        "energy_cases": 8,
        "checked_output_fields": fields,
        "adverse_inputs_refused": len(negatives),
        "boundary_checks": [
            "AU light time",
            "mean lunar light time",
            "Julian light-year",
            "economic demand independent of watts",
            "economic demand scales with actors",
            "positive backlog at saturation",
            "overload",
            "no contacts",
            "exact catch-up",
            "no cross traffic",
        ],
        "scope": "Separate exact-rational and decimal calculations; both read the same declared assumptions. No external reviewer or hardware measurement is attested.",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("result", type=Path)
    p.add_argument(
        "--assumptions", type=Path, default=Path(__file__).with_name("scenarios.json")
    )
    a = p.parse_args()
    spec = json.loads(a.assumptions.read_bytes())
    result = json.loads(a.result.read_bytes())
    fact = checked(spec, result)
    fact["assumptions_sha256"] = hashlib.sha256(a.assumptions.read_bytes()).hexdigest()
    assert fact["assumptions_sha256"] == result["assumptions_sha256"]
    fact["result_sha256"] = hashlib.sha256(a.result.read_bytes()).hexdigest()
    print(json.dumps(fact, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
