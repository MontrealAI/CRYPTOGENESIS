"""Evaluate matched local component stages without making an acceptance claim."""

import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path


COMPARISON_METRICS = ("cpu_s", "average_cores", "peak_pss_kib", "local_network_bytes",
                      "last_incarnation_peer_requests", "p95_offer_to_retention_ms",
                      "resume_to_review_upper_bound_ms", "bytes_retained_by_peers")


def read(path):
    return json.loads(path.read_bytes())


def measure(folder, cpu_source):
    report = read(folder / "native" / "report.json")
    profile = read(folder / "profile-summary.json")
    genesis = read(folder / "native" / "genesis.json")
    if genesis.get("native_asset", {}).get("symbol") != "TEST" or profile["return_code"] != 0:
        raise ValueError("a finished valueless TEST stage is required")
    phases = []
    latencies = []
    for block in report["blocks"]:
        if block["accounts"] + block["escrow"] != report["test_supply"]:
            raise ValueError("unreconciled TEST supply")
        phases.append(block["phase"])
        latencies.append(block["offer_to_retained_ms"])
    if phases != ["admit", "fund", "deliver", "review", "accept", "settle", "retire", "continued"]:
        raise ValueError("unexpected workload schedule")
    terminal = report["blocks"][-1]
    peer_metrics = Counter()
    for values in report["peer_last_reported_transport"].values():
        peer_metrics.update(values)
    disk = profile.get("sampled_disk_io_bytes_lower_bound")
    if cpu_source == "campaign":
        elapsed_s = report["wall_ms"] / 1000
        cpu_s = (report["children_cpu_ms"] + report["observer_cpu_ms"]) / 1000
    else:
        elapsed_s = profile["elapsed_s"]
        cpu_s = profile["child_cpu_seconds"]
    return {
        "source": report["source"], "tree": report["tree"], "chain_id": report["checkpoint"]["chain_id"],
        "transport": report["transport"], "polling": report.get("polling"),
        "provider": report["libcrypto_sha256"], "peer_processes": report["peer_processes"],
        "hosts": report["physical_hosts"], "administrators": report["administrative_domains"],
        "workload": phases, "quorum_halt_ms": report["quorum_halt_ms"],
        "available_below_quorum": report["below_quorum_peers"], "required_quorum": report["blocks"][3]["quorum"],
        "replacement_round": report["blocks"][2]["round"],
        "p95_offer_to_retention_ms": sorted(latencies)[ceil(.95 * len(latencies)) - 1],
        "resume_to_review_upper_bound_ms": max(0, latencies[3] - report["quorum_halt_ms"]),
        "terminal_escrow": terminal["escrow"], "terminal_job_status": terminal["job_status"],
        "elapsed_s": elapsed_s, "cpu_s": cpu_s, "average_cores": cpu_s / elapsed_s,
        "outer_profile_cpu_s": profile["child_cpu_seconds"],
        "peak_pss_kib": profile["peak_sampled_process_pss_kib"], "sampled_disk_io_bytes_lower_bound": disk,
        "bytes_retained_by_peers": sum(report["unique_local_file_bytes"].values()),
        "local_network_bytes": profile["loopback_delta"]["rx_bytes"],
        "last_incarnation_peer_requests": peer_metrics["requests"],
        "inventory_reads": peer_metrics["inventory_reads"],
        "omitted_request_for_known_inventory_content": peer_metrics["inventory_duplicates"],
        "missed_duties": None,
    }


def limits(metrics, plan):
    bound = plan["limits"]
    if metrics["peer_processes"] != plan["target_distinct_processes"]:
        raise ValueError("the recorded validator population differs from the stage plan")
    return {
        "headroom": metrics["average_cores"] <= bound["max_child_cpu_cores_average"],
        "p95": metrics["p95_offer_to_retention_ms"] <= bound["p95_offer_to_retention_ms_including_faults"],
        "recovery": metrics["resume_to_review_upper_bound_ms"] <= bound["quorum_resume_to_review_retention_ms"],
        "memory": metrics["peak_pss_kib"] <= bound["peak_sampled_process_pss_kib"],
        "settlement": metrics["terminal_escrow"] == bound["terminal_escrow"]
                      and metrics["terminal_job_status"] == "settled",
        "quorum": metrics["quorum_halt_ms"] >= 5000
                  and metrics["available_below_quorum"] < metrics["required_quorum"]
                  and metrics["replacement_round"] >= 1,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("candidate", type=Path)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--cpu-source", choices=("profile", "campaign"), default="profile",
                    help="use the outer process profile or the campaign's start/end CPU counters")
    ap.add_argument("--improve", choices=COMPARISON_METRICS, help="require an improvement on this matched metric")
    ap.add_argument("--minimum-improvement-pct", type=float, default=0)
    args = ap.parse_args()
    if args.improve and not args.reference:
        ap.error("--improve requires --reference")
    if not 0 <= args.minimum_improvement_pct <= 100:
        ap.error("minimum improvement must be between zero and 100 percent")
    result = measure(args.candidate, args.cpu_source)
    checks = limits(result, read(args.plan))
    out = {"scope": "single-executor bounded TEST resource regression", "cpu_source": args.cpu_source,
           "metrics": result, "limits": checks}
    if args.reference:
        ref = measure(args.reference, args.cpu_source)
        for field in ("provider", "hosts", "administrators", "peer_processes", "transport", "workload",
                      "available_below_quorum", "required_quorum"):
            if ref[field] != result[field]:
                raise ValueError(f"different baseline {field}")
        deltas = {
            key: round(100 * (result[key] / ref[key] - 1), 3)
            for key in COMPARISON_METRICS if ref[key]
        }
        out["candidate_vs_reference_pct"] = deltas
        if args.improve:
            change = deltas.get(args.improve)
            checks["measured_improvement"] = change is not None and change < 0 and -change >= args.minimum_improvement_pct
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
