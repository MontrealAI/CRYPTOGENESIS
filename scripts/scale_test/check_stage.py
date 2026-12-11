"""Check an exact installed TEST stage against its preregistered duty and resource limits."""

import json
from math import ceil
from pathlib import Path
import sys


def read(path):
    return json.loads(path.read_bytes())


def nearest_rank(values, percentile):
    return sorted(values)[ceil(len(values) * percentile) - 1] if values else None


def oom_kills(path):
    for line in path.read_text().splitlines():
        parts = line.split()
        if parts and parts[0] == "oom_kill":
            return int(parts[1])
    return None


stage, required = Path(sys.argv[1]), int(sys.argv[2])
public = stage / "native"
limits = read(stage.parent / "stage-plan.json")["limits"]
profile = read(stage / "profile-summary.json")
report = read(public / "report.json") if (public / "report.json").is_file() else None
audit = read(public / "keyless-duty-audit.json") if (public / "keyless-duty-audit.json").is_file() else None
window = read(public / "duty-coverage.json") if (public / "duty-coverage.json").is_file() else None
recovery = read(public / "cold-proof-recovery.json") if (public / "cold-proof-recovery.json").is_file() else None
rows = list(map(json.loads, (public / "local-runtime-samples.jsonl").read_bytes().splitlines()))
full_positions = [row["height"] for row in rows if len(row["runtimes"]) == required and all(
    node["height"] == row["height"] and node["tip"] == row["tip"] for node in row["runtimes"].values())
    and len({node["pid"] for node in row["runtimes"].values()}) == required]
before, after = (oom_kills(stage / f"kernel-{cut}.txt") for cut in ("start", "end"))
durations = ([block["submission_to_retention_ms"] for block in report["blocks"]] if report else
             [row["submission_to_retention_ms"] for row in rows if "submission_to_retention_ms" in row])
metrics = {"cpu_seconds": profile["child_cpu_seconds"],
           "mean_cpu_cores": profile["child_cpu_seconds"] / profile["elapsed_s"],
           "peak_pss_kib": profile["peak_sampled_process_pss_kib"],
           "loopback_bytes": profile["loopback_delta"]["rx_bytes"],
           "p95_offer_to_retention_ms": nearest_rank(durations, .95),
           "p99_offer_to_retention_ms": nearest_rank(durations, .99),
           "cold_recovery_ms": recovery["recovery_ms"] if recovery else None,
           "disk_io_bytes_lower_bound": profile.get("sampled_disk_io_bytes_lower_bound"),
           "peak_workspace_growth_bytes": profile.get("peak_sampled_workspace_growth_bytes"),
           "workspace_free_bytes_minimum_sampled": profile.get("workspace_free_bytes_minimum_sampled"),
           "kernel_oom_kills": after - before if None not in (before, after) else None}
reconciled = bool(window and audit and all(
    window[field] == audit["duty_identities"][field] for field in audit["duty_identities"]
))
checks = {"completed": profile["return_code"] == 0 and report is not None,
          "keyless_replay": bool(report and report["keyless_replay"] and audit and audit["checkpoint"] == report["checkpoint"]),
          "common_synchronized": bool(window and len(window["common_synchronized"]) == required and
              all(height in full_positions for height in range(window["start_after_height"] + 1, window["end_height"] + 1))),
          "all_scheduled_and_performed": bool(reconciled and len(window["scheduled"]) == len(window["performed"]) == required),
          "cpu": metrics["mean_cpu_cores"] <= limits["max_average_cpu_cores"],
          "memory": metrics["peak_pss_kib"] <= limits["peak_pss_kib"],
          "disk": not profile["workspace_disk_floor_hit"],
          "no_kernel_oom": metrics["kernel_oom_kills"] == limits["kernel_oom_kills"],
          "retention": bool(durations and max(durations) <= limits["max_offer_to_retention_ms"]),
          "cold_recovery": metrics["cold_recovery_ms"] is not None and metrics["cold_recovery_ms"] <= limits["max_cold_proof_recovery_ms"]}
handoff = (audit or {}).get("handoff")
checks["exact_queued_payment"] = bool(handoff and audit["queued_17_test"] == [handoff["height"] + 1])
checks["proof_faults"] = bool(recovery and recovery["corrupt_proof_refused"] and recovery["refetched_seals"] == 2
                             and recovery["unavailable_provider"] != recovery["returning_role"])
checks["complete_application_votes"] = bool(audit and audit["counts"]["without_matching_application_duty"] == 0)
reconciled_path = public / "reconciliation.json"
terminal = read(reconciled_path)["terminal"] if reconciled_path.is_file() else None
if terminal:
    terminal["tip"] = terminal.pop("block_id")
checks["terminal_reconciliation"] = bool(report and terminal == report["checkpoint"])
commands = public / "retirement-commands.json"
commands = read(commands) if commands.is_file() else []
refusals = public / "observed-refusals.json"
refusals = read(refusals) if refusals.is_file() else {}
checks["offline_commands"] = (len(commands) == len({item["pid"] for item in commands}) == 3 and
    all(item["exit_code"] == 1 and type(item["elapsed_us"]) is int
        and 0 < item["elapsed_us"] <= limits["max_retirement_command_us"] for item in commands))
metrics["retirement_commands_us"] = [item["elapsed_us"] for item in commands]
expected_refusals = {
    "unrelated offline retirement proof": "different profile, role, or certified parent",
    "offline retirement imported": "certified retirement",
    "restart after durable retirement": "certified retirement",
    "full cold replay after OFFLINE exit": "certified retirement",
}
checks["durable_retirement"] = all(
    refusals.get(label, {}).get("exit_code") == 1 and reason in refusals[label].get("diagnostic", "")
    for label, reason in expected_refusals.items())
if required >= 100:
    checks["disjoint_handoff"] = bool(handoff and handoff["disjoint"])
print(json.dumps({"scope": "one site, group and administration, development stage only", "gate_pass": all(checks.values()),
                  "checks": checks, "metrics": metrics, "certified_common_positions": full_positions,
                  "keyless_prefix_replay_height": audit["checkpoint"]["height"] if audit else None,
                  "duty_window": window, "duty_audit": audit}, indent=2))
