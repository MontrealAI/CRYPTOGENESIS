"""Read-only TEST resource guard for parallel, 100-operator pools.

The caller verifies current reservations and two complete same-build trials,
then supplies their fingerprints out of band. Never derive trusted pins from
the submitted manifest. A capacity pass is neither a dispatch nor proof of
independence, prior ladder stages, operation, or cross-site settlement.
"""

from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re


STAGES = (2, 4, 8, 10)
PLAN = json.loads(Path(__file__).with_name("stage-plan.json").read_bytes())
LIMITS = PLAN["limits"]
PROOF_BYTES = PLAN["runtime"]["public_proof_reservation_bytes"]
# Public h444 adverse prefix, 48885630624 / 16579454611, verified-local-stage.json
# SHA256 bceebb52f4d6b234451225bf2f8001a80d027528fd64a05935d8318f5d827cc7.
# Its observed peak is a conservative planning floor, never a qualifying run.
H444_GROWTH = 5_173_862_400
INSTALLED_MINIMUM = 4_294_967_296
RESOURCES = ("cpu_millicores", "pss_kib", "workspace_bytes")
CHECKS = frozenset("""
completed keyless_replay common_synchronized all_scheduled_and_performed cpu memory disk
no_kernel_oom retention cold_recovery exact_queued_payment proof_faults complete_application_votes
terminal_reconciliation offline_commands durable_retirement full_preflight_window retained_public_bytes
rotation_and_fencing resource_split disjoint_handoff
""".split())


def fingerprint(obj):
    """SHA-256 of compact sorted Python JSON, distinct from an archive digest."""
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("invalid integer resource measurement")
    return value


def _budget(count, growth):
    # Peak filesystem growth already includes retained pool files. Neither the
    # content reservation nor cumulative physical writes are a second volume.
    floor = LIMITS["minimum_workspace_free_bytes"]
    return {
        "pools": count, "operators": count * 100,
        "cpu_millicores": count * round(LIMITS["max_average_cpu_cores"] * 1000),
        "pss_kib": count * LIMITS["peak_pss_kib"],
        "workspace_growth_bytes": count * growth,
        "proof_reservation_within_growth_bytes": count * PROOF_BYTES,
        "free_floor_bytes": count * floor,
        "workspace_bytes": count * max(INSTALLED_MINIMUM, growth + floor),
    }


def requirements(pool_count, peak_workspace_growth_bytes=0):
    """Planning envelope only. No qualified trial or spare host is implied."""
    if _integer(pool_count) not in STAGES:
        raise ValueError("expected a federation stage of 2, 4, 8 or 10 pools of 100")
    return _budget(pool_count, max(H444_GROWTH, PROOF_BYTES, _integer(peak_workspace_growth_bytes)))


def _trial(receipt):
    checks = receipt["checks"]
    if (receipt["gate_pass"] is not True or not CHECKS.issubset(checks)
            or not all(passed is True for passed in checks.values())):
        raise ValueError("incomplete trial")
    window, audit, metrics = receipt["duty_window"], receipt["duty_audit"], receipt["metrics"]
    performers = window["performed"]
    checkpoint = audit["checkpoint"]
    start = _integer(window["start_after_height"])
    end = _integer(window["end_height"])
    duties = audit["counts"]
    if (not isinstance(performers, list) or len(performers) != 100 or performers != sorted(set(performers))
            or any(type(x) is not str or not x for x in performers)
            or window["common_synchronized"] != performers or window["scheduled"] != performers
            or window["last_selection_epoch"] != 160 or window["selection_epoch_limit"] != 160
            or end - start != 316 or audit["certified_duty_heights"] != 316
            or duties["without_matching_application_duty"] != 0
            or _integer(duties["scheduled_duties"], 100) != _integer(duties["performed_duties"])
            or checkpoint["height"] != receipt["keyless_prefix_replay_height"] or checkpoint["height"] != end + 3
            or type(checkpoint["tip"]) is not str or not checkpoint["tip"]):
        raise ValueError("unexpected TEST trial scope")
    cpu = metrics["mean_cpu_cores"]
    growth = _integer(metrics["peak_workspace_growth_bytes"], 1)
    if (type(cpu) not in (int, float) or not isfinite(cpu) or not 0 < cpu <= LIMITS["max_average_cpu_cores"]
            or _integer(metrics["peak_pss_kib"], 1) > LIMITS["peak_pss_kib"]
            or _integer(metrics["kernel_oom_kills"]) != LIMITS["kernel_oom_kills"]
            or _integer(metrics["workspace_free_bytes_minimum_sampled"]) < LIMITS["minimum_workspace_free_bytes"]
            or _integer(metrics["shared_pool_bytes"], 1) > min(growth, PROOF_BYTES)
            or _integer(metrics["duty_resource_cost"]["operators"]["processes"]) != 100
            or _integer(metrics["duty_resource_cost"]["samples"]) < 2
            or len(metrics["retirement_commands_us"]) != 3
            or any(_integer(t, 1) > LIMITS["max_retirement_command_us"] for t in metrics["retirement_commands_us"])
            or _integer(metrics["cold_recovery_ms"]) > LIMITS["max_cold_proof_recovery_ms"]
            or _integer(metrics["p99_offer_to_retention_ms"]) > LIMITS["max_offer_to_retention_ms"]):
        raise ValueError("trial exceeded resource limits")
    return checkpoint["tip"], growth


def _host(envelope, pool_count):
    host_id, pools = envelope["host_id"], envelope["pool_ids"]
    if (type(host_id) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,127}", host_id)
            or envelope["existing_authorized"] is not True or _integer(envelope["incremental_spend_cents"]) != 0
            or _integer(envelope.get("pool_count", pool_count)) != pool_count
            or _integer(envelope.get("operators_per_pool", 100)) != 100
            or type(pools) is not list or not pools or len(set(pools)) != len(pools)
            or any(_integer(i) >= pool_count for i in pools)):
        raise ValueError("invalid host or pool allocation")
    return host_id, set(pools), {k: _integer(envelope["available_" + k]) for k in RESOURCES}


def evaluate(pool_count, hosts, trials, *, verified_hosts, verified_trials):
    """Check non-overlapping net spare resources for this window, host by host.

    Host records contain host_id, pool_ids (zero-based), existing_authorized,
    incremental_spend_cents and available_{cpu_millicores,pss_kib,workspace_bytes}.
    External verification must ensure unique physical host and storage domains,
    subtract all existing commitments and bind current reservations to this stage.
    """
    required = requirements(pool_count)
    reasons, rows, tips, host_ids, allocated = [], [], set(), set(), set()
    growth = required["workspace_growth_bytes"] // pool_count
    if type(trials) not in (list, tuple) or len(trials) != 2:
        reasons.append("two_complete_100_trials_required")
    else:
        for trial in trials:
            try:
                if not isinstance(verified_trials, (list, tuple, set, frozenset)) or fingerprint(trial) not in verified_trials:
                    raise ValueError
                tip, measured = _trial(trial)
                if tip in tips:
                    raise ValueError
                tips.add(tip)
                growth = max(growth, measured)
            except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
                reasons.append("unverified_incomplete_or_duplicate_trial")
    if type(hosts) not in (list, tuple) or not hosts:
        reasons.append("no_authenticated_allocations")
        hosts = []
    for envelope in hosts:
        try:
            if not isinstance(verified_hosts, (list, tuple, set, frozenset)) or fingerprint(envelope) not in verified_hosts:
                raise ValueError
            host, pools, available = _host(envelope, pool_count)
            if host in host_ids or pools & allocated:
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            reasons.append("unverified_invalid_duplicate_or_paid_allocation")
            continue
        host_ids.add(host)
        allocated.update(pools)
        needed = _budget(len(pools), growth)
        headroom = {k: available[k] - needed[k] for k in RESOURCES}
        if min(headroom.values()) < 0:
            reasons.append("insufficient_host_capacity")
        rows.append({"host_id": host, "pool_ids": sorted(pools), "available": available,
                     "required": needed, "headroom": headroom})
    missing = sorted(set(range(pool_count)) - allocated)
    if missing:
        reasons.append("unallocated_pools")
    return {"capacity_pass": not reasons, "reasons": sorted(set(reasons)), "required": _budget(pool_count, growth),
            "hosts": rows, "unallocated_pool_ids": missing, "accepted_trial_count": len(tips),
            "scope": "TEST resource arithmetic only. Host pins and trial provenance require external verification."}
