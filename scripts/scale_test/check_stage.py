"""Check an exact installed TEST stage against its preregistered duty and resource limits."""

import json
from qualification import committee_evidence
from math import ceil
from pathlib import Path
from federation_capacity import LIVE_STAGE, fingerprint, restart_verified
from window_checks import check_schedule
import paid_seven
import host_ladder
from stack_cost import split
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
declaration = read(stage.parent / "stage-plan.json")
limits = declaration["limits"]
epochs = int(sys.argv[3]) if len(sys.argv) > 3 else {7: 12, 100: 160}.get(required)
if required in (7, 100) and epochs != {7: 12, 100: 160}[required]:
    raise ValueError("declared stage epoch count changed")
if required > 100:
    host_ladder.validate(declaration, required, sys.argv[4], sys.argv[5])
    if epochs != declaration["stage"]["epochs"]:
        raise ValueError("wrong single-host epoch count")
profile = read(stage / "profile-summary.json")
audit = read(public / "keyless-duty-audit.json") if (public / "keyless-duty-audit.json").is_file() else None
exact = declaration.get("schema") == "docket-184-exact-v2"
if exact:
    import exact_io
    from exact_ladder import bind_genesis
    bind_genesis(read(public/"genesis.json"),declaration["stage"])
from contextlib import nullcontext
report = None
if (public / "report.json").is_file():
    with exact_io.report_scope(declaration["stage"]) if exact else nullcontext():
        report = committee_evidence.read(public / "report.json", identity=(sys.argv[4], sys.argv[5]),
                                     checkpoint=audit["checkpoint"], stdout_sha256=profile["campaign_stdout_sha256"])
    if report["peer_instances"] != required:
        raise ValueError("wrong TEST operator count")
window = read(public / "duty-coverage.json") if (public / "duty-coverage.json").is_file() else None
recovery = read(public / "cold-proof-recovery.json") if (public / "cold-proof-recovery.json").is_file() else None
if exact:
    from local_scale_evidence import RuntimeRows
    rows = RuntimeRows(public / "local-runtime-samples.jsonl", required)
else:
    rows = list(map(json.loads, (public / "local-runtime-samples.jsonl").read_bytes().splitlines()))
if report:
    for sample, block in zip(rows, report["blocks"], strict=True):
        if (any(block[k] != sample[k] for k in ("height", "operation", "submission_to_retention_ms"))
                or block["checkpoint"]["tip"] != sample["tip"]):
            raise ValueError("TEST report differs from raw runtime sample")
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
if exact and report:
    if profile["safety_stop"] is not None:
        raise ValueError("host safety stop")
    finality = exact_io.finality(public/"verified-finality.jsonl",report)
    metrics.update(p95_offer_to_verified_ms=nearest_rank(finality,.95),
                   p99_offer_to_verified_ms=nearest_rank(finality,.99))
reconciled = bool(window and audit and all(
    window[field] == audit["duty_identities"][field] for field in audit["duty_identities"]
))
checks = {"completed": profile["return_code"] == 0 and report is not None,
          "keyless_replay": bool(report and report["keyless_replay"] and audit and audit["checkpoint"] == report["checkpoint"]),
          "common_synchronized": bool(window and len(window["common_synchronized"]) == required and
              all(height in full_positions for height in range(window["start_after_height"] + 1, window["end_height"] + 1))),
          "all_scheduled_and_performed": bool(reconciled and len(window["scheduled"]) == len(window["performed"]) == required),
          "cpu": metrics["mean_cpu_cores"] <= limits["max_average_cpu_cores"],
          "memory": 0 < metrics["peak_pss_kib"] <= limits["peak_pss_kib"],
          "disk": not profile["workspace_disk_floor_hit"] and
                  metrics["workspace_free_bytes_minimum_sampled"] >= limits["minimum_workspace_free_bytes"],
          "no_kernel_oom": metrics["kernel_oom_kills"] == limits["kernel_oom_kills"],
          "retention": bool(durations and max(durations) <= limits["max_offer_to_retention_ms"]),
          "cold_recovery": metrics["cold_recovery_ms"] is not None and metrics["cold_recovery_ms"] <= limits["max_cold_proof_recovery_ms"]}
handoff = (audit or {}).get("handoff")
checks["exact_queued_payment"] = bool(handoff and audit["queued_17_test"] == [handoff["height"] + 1])
checks["proof_faults"] = bool(recovery and recovery["corrupt_proof_refused"] and recovery["refetched_seals"] == 2
                             and recovery["unavailable_provider"] != recovery["returning_role"])
checks["complete_application_votes"] = bool(audit and audit["counts"]["without_matching_application_duty"] == 0)
reconciled_path = public / "reconciliation.json"
if exact and reconciled_path.is_file():
    from exact_history import read as history
    terminal = history(reconciled_path, declaration["stage"]["terminal"])["terminal"]
else:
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
forecast = public / "rotation-preflight.json"
forecast = read(forecast) if forecast.is_file() else None
retention = public / "public-retention.json"
retention = read(retention) if retention.is_file() else None
paid = bool(report and "smoke_schedule" in report or forecast and "smoke_schedule" in forecast)
schedule = paid_seven.window_ok if paid else check_schedule
checks["full_preflight_window"] = bool(report and forecast and window and audit and
    schedule(forecast, window, audit, rows, required, epochs))
if retention and "reserved_bytes" in retention:
    metrics["shared_pool_bytes"] = retention["reserved_bytes"]
    metrics["same_subsets_legacy_bytes"] = retention["legacy_layout_bytes_for_same_manifests"]
    metrics["bytes_per_checkpoint"] = retention["reserved_bytes"] / len(retention["checkpoints"])
    metrics["bytes_per_duty_rotation"] = (
        sum(row[2] for row in retention["rotations"] if row[0] > 3) / max(1, len(retention["rotations"]) - 2))
checks["retained_public_bytes"] = bool(report and retention and retention.get("campaign_body_completed") is True
    and retention["chain_id"] == report["checkpoint"]["chain_id"] and retention["tip"] == report["checkpoint"]["tip"]
    and retention["capacity_bytes"] == declaration["runtime"]["public_proof_reservation_bytes"]
    and 0 < retention["reserved_bytes"] <= retention["capacity_bytes"]
    and retention["reserved_bytes"] < retention["legacy_layout_bytes_for_same_manifests"])
checks["rotation_and_fencing"] = bool(report and audit and window and report["retired_tls_leaf_fenced"]
    and report["prior_keys_refused_post_rotation"] and report["retirement_retained_paid_reward"] > 0
    and audit["exit_events"] == [[window["end_height"] + 1, report["permanently_exited"]]]
    and audit["key_events"] == [[window["end_height"] + 2, report["rotated_active_role"]]]
    and audit["successor_signed"] == {report["rotated_active_role"]: True}
    and all(refusals.get(label, {}).get("accepted") is False for label in (
        "retired TLS leaf", "replacement credentials as prior possession", "formerly certified credentials after cutover")))
if report and window:
    try:
        with (stage / "profile-samples.jsonl").open() as samples:
            metrics["duty_resource_cost"] = split(map(json.loads, samples), rows, window)
    except (ValueError, KeyError, TypeError, OSError) as error:
        metrics["unavailable_cost"] = str(error)
checks["resource_split"] = "duty_resource_cost" in metrics
parked = public / "parked-restart.json"
extra = {}
if paid:
    if not checks["full_preflight_window"]:
        raise ValueError("not the declared paid-seven-v1 schedule")
    extra["paid_seven"] = paid_seven.reconcile(public, report, forecast)
    checks["paid_standby"] = True
    extra["parked_restart"] = trace = read(parked)
    from federation_capacity import worker_publication
    checks["parked_restart"] = restart_verified(trace, audit, window) and worker_publication(trace, 44)
elif required >= 100 or (forecast and forecast["disjoint_required"]):
    trace = read(parked) if parked.is_file() else None
    extra["parked_restart"] = trace
    checks["parked_restart"] = restart_verified(trace, audit, window)
    checks["disjoint_handoff"] = bool(handoff and handoff["disjoint"])
scope = (committee_evidence.FIXTURE if report and report["scope"] == committee_evidence.FIXTURE
         else LIVE_STAGE)
if report:
    fixture = scope == committee_evidence.FIXTURE
    genesis_name = read(public / "genesis.json")["name"]
    if genesis_name != (committee_evidence.FIXTURE if fixture else "Isolated rotating committee native TEST"):
        raise ValueError("TEST report and chain scope disagree")
    extra["campaign_export"] = dict(source=report["source"], tree=report["tree"],
        diagnostic=fixture or required < 100, report_sha256=profile["campaign_stdout_sha256"],
        checkpoint_sha256=fingerprint(audit["checkpoint"]))
    if required > 100:
        if paid or fixture:
            raise ValueError("diagnostics cannot enter the single-host ladder")
        extra["campaign_export"].update(host_ladder.bind(declaration, report, forecast, audit))
print(json.dumps({"scope": scope, "gate_pass": all(checks.values()),
                  "checks": checks, "metrics": metrics, "certified_common_positions": full_positions,
                  "keyless_prefix_replay_height": audit["checkpoint"]["height"] if audit else None,
                  "duty_window": window, "duty_audit": audit, **extra}, indent=2))
