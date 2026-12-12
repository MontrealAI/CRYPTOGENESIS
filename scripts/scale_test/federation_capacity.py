"""Read-only TEST resource guard for parallel, 100-operator pools.

The caller verifies current reservations and two complete same-build trials,
then supplies their fingerprints out of band. Never derive trusted pins from
the submitted manifest. A capacity pass is neither a dispatch nor proof of
independence, prior ladder stages, operation, or cross-site settlement.
"""

from hashlib import sha256
import json
from math import ceil, isfinite
from pathlib import Path
import re


LIVE_STAGE = "one site, group and administration, development stage only"
STAGES = (2, 4, 8, 10)
PLAN = json.loads(Path(__file__).with_name("stage-plan.json").read_bytes())
LIMITS = PLAN["limits"]
PROOF_BYTES = PLAN["runtime"]["public_proof_reservation_bytes"]
# Public h444 adverse prefix, 48885630624 / 16579454611, verified-local-stage.json
# SHA256 bceebb52f4d6b234451225bf2f8001a80d027528fd64a05935d8318f5d827cc7.
# Its observed peak is a conservative planning floor, never a qualifying run.
H444_GROWTH = 5_173_862_400
# 48896952666 / 16589056599, first-100. This is an adverse floor too.
H482_GROWTH = 5_669_150_720
# 48914196452 / 16595132191. Keep the higher observed peak even if a later run is smaller.
H516_GROWTH = 6_272_081_920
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


def _budget(count, growth, cpu=None):
    # Peak filesystem growth already includes retained pool files. Neither the
    # content reservation nor cumulative physical writes are a second volume.
    floor = LIMITS["minimum_workspace_free_bytes"]
    return {
        "pools": count, "operators": count * 100,
        "cpu_millicores": count * (round(LIMITS["max_average_cpu_cores"] * 1000) if cpu is None else cpu),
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
    return _budget(pool_count, max(H444_GROWTH, H482_GROWTH, H516_GROWTH, PROOF_BYTES, _integer(peak_workspace_growth_bytes)))


def _number(value):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError("invalid resource counter")
    return value


def _split(metrics, window, operators):
    split = metrics["duty_resource_cost"]
    first, peak, last = (_integer(split[k], 1) for k in ("first_ms", "peak_ms", "last_ms"))
    if (not _integer(window["start_utc_ms"], 1) <= first <= peak <= last <= _integer(window["end_utc_ms"], 1)
            or first == last or _integer(split["samples"], 2) > last - first + 1
            or _integer(split["loopback_rx_bytes"]) > _integer(metrics["loopback_bytes"])
            or _integer(split["operators"]["processes"]) != operators):
        raise ValueError("missing or shifted simultaneous samples")
    groups = [split[k] for k in ("operators", "driver_and_launcher")]
    io = metrics["disk_io_bytes_lower_bound"]
    _integer(io["read_bytes"])
    for group in groups:
        _integer(group["processes"], 1)
    if (sum(_integer(g["pss_kib_at_combined_peak"], 1) for g in groups)
            != _integer(split["peak_sampled_pss_kib"], 1)
            or split["peak_sampled_pss_kib"] > metrics["peak_pss_kib"]
            or sum(_integer(g["sampled_write_bytes"]) for g in groups) > _integer(io["write_bytes"])
            or sum(_number(g["sampled_cpu_seconds"]) for g in groups) > _number(metrics["cpu_seconds"]) + .001):
        raise ValueError("unreconciled operator and shared stack counters")


def worker_publication(trace, height):
    """Require both fresh observations and complete verification within one deadline."""
    fields = ("pid", "worker_pid", "indexed_verified", "open_inclusive_ns", "bind_ns", "verification_ns",
              "tip_observed_ns", "receipt_observed_ns", "receipt_write_ns", "receipt_read_ns",
              "publication_observed_ns", "publication_read_ns")
    if any(type(trace.get(k)) is not int or trace[k] <= 0 for k in fields):
        return False
    total = _integer(trace["start_to_visible_ms"], 1) * 1_000_000
    opening = trace["native_open_ns"] + trace["proof_load_ns"] + trace["round_install_ns"]
    return (total <= 100_000_000_000 and trace["pid"] == trace["worker_pid"]
            and trace["indexed_verified"] == height and _integer(trace["wallet_calls"]) == 0
            and trace["verification_ns"] <= trace["round_install_ns"]
            and trace["bind_ns"] <= trace["native_open_ns"]
            and opening == trace["open_inclusive_ns"] <= trace["tip_visible_ns"]
            and trace["tip_visible_ns"] <= trace["tip_observed_ns"] <= total
            and trace["tip_visible_ns"] + trace["receipt_write_ns"] <= trace["publication_observed_ns"] <= total
            and trace["receipt_read_ns"] <= trace["receipt_observed_ns"] <= trace["publication_observed_ns"]
            and trace["publication_read_ns"] <= trace["publication_observed_ns"]
            and re.fullmatch("[a-f0-9]{64}", trace["unchanged_history_sha256"]) is not None
            and trace["unchanged_history_sha256"] != "0" * 64)


def restart_verified(trace, audit, window, *, fault=False):
    try:
        h = window["end_height"]
        return (type(trace) is dict and trace["height"] == trace["discovered_height"] == trace["proof_count"] == h
                and trace["tip"] == audit["verified_elections"][-1]["tip"]
                and audit["exit_events"] == [[h + 1, trace["role"]]]
                and trace["active"] is False and trace["signing_keys_loaded"] is False and trace["store_reused"] is True
                and 0 < _integer(trace["start_to_visible_ms"]) <= 100000
                and 0 < sum(_integer(trace[k], 1) for k in ("native_open_ns", "discovery_ns", "proof_load_ns",
                                                            "round_install_ns")) <= _integer(trace["tip_visible_ns"])
                <= (trace["start_to_visible_ms"] + 1) * 1000000
                and _integer(trace["unchanged_journals"], 1) > 0
                and all(re.fullmatch("[a-f0-9]{64}", trace[k]) and trace[k] != "0" * 64
                        for k in ("journal_set_sha256", "retained_manifest_sha256"))
                and (not fault or (trace["stale_cache_refused"] is True
                                    and trace["unavailable_provider"] in audit["verified_elections"][-1]["incoming"])))
    except (KeyError, ValueError, TypeError, IndexError):
        return False


def _validate_stage(receipt, operators, epochs, start, votes, *, disjoint, paid_seven=False,
                    limits=LIMITS, proof_bytes=PROOF_BYTES):
    """Validate the producer's actual shape. Only _trial may supply admission."""
    checks = receipt["checks"]
    required = CHECKS if disjoint else CHECKS - {"disjoint_handoff"}
    if (receipt["gate_pass"] is not True or not required.issubset(checks)
            or not all(passed is True for passed in checks.values())):
        raise ValueError("incomplete trial")
    window, audit, metrics = receipt["duty_window"], receipt["duty_audit"], receipt["metrics"]
    width = 3 if paid_seven else 2
    end = start + width * (epochs - 2)
    heights = list(range(start + 1, end + 1))
    performers = window["performed"]
    checkpoint, duties = audit["checkpoint"], audit["counts"]
    if (type(performers) is not list or len(performers) != operators or performers != sorted(set(performers))
            or any(type(x) is not str or not x for x in performers)
            or window["without_verified_duty"] != []
            or any(window[k] != performers for k in ("common_synchronized", "scheduled"))
            or any(audit["duty_identities"][k] != window[k] for k in ("performed", "scheduled", "certificate_included"))
            or _integer(window["last_selection_epoch"]) != epochs or _integer(window["selection_epoch_limit"]) != epochs
            or _integer(window["start_after_height"]) != start or _integer(window["end_height"]) != end
            or _integer(audit["certified_duty_heights"]) != len(heights) or audit["observed_heights"] != heights
            or [h for h in receipt["certified_common_positions"] if start < h <= end] != heights
            or _integer(duties["without_matching_application_duty"]) != 0
            or _integer(duties["scheduled_duties"]) != votes or _integer(duties["performed_duties"]) != votes
            or _integer(checkpoint["height"]) != end + 3 or _integer(receipt["keyless_prefix_replay_height"]) != end + 3
            or type(checkpoint["tip"]) is not str or not checkpoint["tip"]):
        raise ValueError("unexpected TEST trial scope")
    draws = audit["verified_elections"]
    if (len(draws) != epochs or [d["epoch"] for d in draws] != list(range(1, epochs + 1))
            or [d["height"] for d in draws] != [start - 6, start - 3, *heights[width-1::width]]
            or any(d["incoming"] != n["outgoing"] for d, n in zip(draws, draws[1:]))
            or any(not roles or roles != sorted(set(roles)) or not set(roles).issubset(performers)
                   for draw in draws for roles in (draw["incoming"], draw["outgoing"]))
            or set().union(*(d["outgoing"] for d in draws[2:])) != set(performers)
            or width * sum(len(d["outgoing"]) for d in draws[2:]) != votes
            or audit["handoff"]["height"] != start - 3 or audit["queued_17_test"] != [start - 2]
            or audit["handoff"]["disjoint"] is not set(draws[1]["incoming"]).isdisjoint(draws[1]["outgoing"])
            or (disjoint and audit["handoff"]["disjoint"] is not True)):
        raise ValueError("wrong election, handoff or settlement")
    ((exit_height, retired),) = audit["exit_events"]
    ((key_height, rotated),) = audit["key_events"]
    if (retired not in performers or retired in draws[-1]["incoming"] or rotated not in draws[-1]["incoming"]
            or exit_height != end + 1 or key_height != end + 2
            or set(audit["successor_signed"]) != {rotated} or audit["successor_signed"][rotated] is not True):
        raise ValueError("wrong terminal lifecycle")
    if disjoint and (checks.get("parked_restart") is not True
                     or not restart_verified(receipt.get("parked_restart"), audit, window, fault=operators == 9)):
        raise ValueError("missing or stale parked restart")
    if operators >= 100 and not worker_publication(receipt["parked_restart"], window["end_height"]):
        raise ValueError("missing or stale worker publication")
    cpu = _number(metrics["mean_cpu_cores"])
    growth = _integer(metrics["peak_workspace_growth_bytes"], 1)
    retained = _integer(metrics["shared_pool_bytes"], 1)
    if (not 0 < cpu <= limits["max_average_cpu_cores"]
            or _integer(metrics["peak_pss_kib"], 1) > limits["peak_pss_kib"]
            or _integer(metrics["kernel_oom_kills"]) != limits["kernel_oom_kills"]
            or _integer(metrics["workspace_free_bytes_minimum_sampled"]) < limits["minimum_workspace_free_bytes"]
            or retained > min(growth, proof_bytes) or retained >= _integer(metrics["same_subsets_legacy_bytes"])
            or _number(metrics["bytes_per_checkpoint"]) != retained / (end + 3)
            or not 0 < _number(metrics["bytes_per_duty_rotation"]) <= retained
            or len(metrics["retirement_commands_us"]) != 3
            or any(_integer(t, 1) > limits["max_retirement_command_us"] for t in metrics["retirement_commands_us"])
            or _integer(metrics["cold_recovery_ms"]) > limits["max_cold_proof_recovery_ms"]
            or not _integer(metrics["p95_offer_to_retention_ms"]) <= _integer(metrics["p99_offer_to_retention_ms"])
            <= limits["max_offer_to_retention_ms"]):
        raise ValueError("trial exceeded resource limits")
    _split(metrics, window, operators)
    return checkpoint["tip"], growth


def check_100_structure(receipt):
    """Identical checks for offline and live evidence. No admission authority."""
    return _validate_stage(receipt, 100, 160, 200, 1578, disjoint=True)


def _trial(receipt):
    """Count only live producer evidence, even if a fixture fingerprint is supplied."""
    binding = receipt.get("campaign_export")
    if (receipt.get("scope") != LIVE_STAGE or type(binding) is not dict
            or binding.get("diagnostic") is not False
            or binding.get("checkpoint_sha256") != fingerprint(receipt["duty_audit"]["checkpoint"])
            or any(type(binding.get(k)) is not str or len(binding[k]) != width
                   or not re.fullmatch("[0-9a-f]+", binding[k]) or binding[k] == "0"*width
                   for k, width in (("source", 40), ("tree", 40), ("report_sha256", 64)))):
        raise ValueError("missing live TEST evidence binding")
    return check_100_structure(receipt)


def diagnostic_seven(receipt):
    """Only for the 7/12/6 installed fixture. Grants no admission or trial credit."""
    _validate_stage(receipt, 7, 12, 14, 116, disjoint=False)
    return {"diagnostic": True, "qualifying_trials": 0}


def diagnostic_paid_seven(receipt):
    """Only the 47-block, three-height smoke. Leave diagnostic_seven at 37."""
    _validate_stage(receipt, 7, 12, 14, 174, disjoint=False, paid_seven=True)
    audit, window = receipt["duty_audit"], receipt["duty_window"]
    trace, paid = receipt["parked_restart"], receipt["paid_seven"]
    draws = audit["verified_elections"]
    if (receipt["scope"] != LIVE_STAGE or receipt["campaign_export"]["diagnostic"] is not True
            or paid["schedule"] != "paid-seven-v1" or paid["retired"] != trace["role"]
            or receipt["checks"].get("paid_standby") is not True or receipt["checks"].get("parked_restart") is not True
            or not restart_verified(trace, audit, window) or not worker_publication(trace, 44)
            or [len(d["incoming"]) for d in draws] != [5, 4] + [6]*10 or len(draws[0]["outgoing"]) != 4):
        raise ValueError("incomplete paid standby diagnostic")
    rewards = dict.fromkeys(window["performed"], 0)
    for draw, total in [(draws[0], 60), (draws[1], 180)]:
        for role in draw["incoming"]:
            rewards[role] += total // len(draw["incoming"])
    for draw in draws[2:]:
        for role in draw["outgoing"]:
            rewards[role] += 60 // len(draw["outgoing"])
    terminal = {"alice": 23, "bob": 77, "fees": 0,
                **{"payee-"+r: value + (10 if r in draws[-1]["incoming"] else 0) for r, value in rewards.items()}}
    if (min(rewards.values()) <= 0 or paid["rewards_before_exit"] != rewards
            or paid["terminal_balances"] != terminal or sum(terminal.values()) != 1000):
        raise ValueError("wrong TEST fee or terminal balances")
    return {"diagnostic": True, "qualifying_trials": 0}


def diagnostic_nine(receipt):
    """Smallest disjoint 5-to-4 handoff. Never enters the 100-pool ladder."""
    _validate_stage(receipt, 9, 12, 18, 98, disjoint=True)
    return {"diagnostic": True, "qualifying_trials": 0}


def _host(envelope, pool_count):
    host_id, pools = envelope["host_id"], envelope["pool_ids"]
    if (type(host_id) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,127}", host_id)
            or envelope["existing_authorized"] is not True or _integer(envelope["incremental_spend_cents"]) != 0
            or _integer(envelope.get("pool_count", pool_count)) != pool_count
            or _integer(envelope.get("operators_per_pool", 100)) != 100
            or type(pools) is not list or not pools or len(set(pools)) != len(pools)
            or any(_integer(i) >= pool_count for i in pools)):
        raise ValueError("invalid host or pool allocation")
    if envelope["reserved"] is not True:
        raise ValueError("observation only")
    support = envelope["support_reserve"]
    if set(support) != {"relay", "witness", "archive"}:
        raise ValueError("missing operating workload")
    overhead = {k: sum(_integer(cost[k]) for cost in support.values()) for k in RESOURCES}
    if min(overhead.values()) <= 0 or any(cost["cpu_millicores"] <= 0 or cost["pss_kib"] <= 0
                                          for cost in support.values()):
        raise ValueError("unbudgeted operating workload")
    return host_id, set(pools), {k: _integer(envelope["available_" + k]) for k in RESOURCES}, overhead


def reservation_window(hosts, plan):
    """The externally pinned reservation must cover the entire declared run."""
    start, end = (_integer(plan[k], 1) for k in ("valid_from_ms", "expires_ms"))
    if start >= end:
        raise ValueError("empty run window")
    for host in hosts:
        if (host["run_id"] != plan["run_id"] or host["pool_count"] != plan["profile"]["pools"]
                or not _integer(host["measured_at_ms"], 1) <= start < _integer(host["measurement_valid_until_ms"], 1)
                or _integer(host["reserved_from_ms"], 1) > start or _integer(host["reserved_until_ms"], 1) < end):
            raise ValueError("host measurement or allocation does not cover this run")


def evaluate(pool_count, hosts, trials, *, verified_hosts, verified_trials):
    """Check non-overlapping net spare resources for this window, host by host.

    Host records contain host_id, pool_ids (zero-based), existing_authorized,
    incremental_spend_cents, reserved, support_reserve per relay/witness/archive
    and available_{cpu_millicores,pss_kib,workspace_bytes} net of prior workloads.
    The run-specific support reserve is deducted once per host here.
    External verification must ensure unique physical host and storage domains,
    subtract all existing commitments and bind current reservations to this stage.
    """
    required = requirements(pool_count)
    reasons, rows, tips, host_ids, allocated = [], [], set(), set(), set()
    growth = required["workspace_growth_bytes"] // pool_count
    observed_cpu = []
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
                m = trial["metrics"]
                duty = m["duty_resource_cost"]
                seconds = sum(duty[group]["sampled_cpu_seconds"] for group in ("driver_and_launcher", "operators"))
                duty_cores = seconds * 1000 / (duty["last_ms"] - duty["first_ms"])
                observed_cpu.append(ceil(1000 * max(m["mean_cpu_cores"], duty_cores)))
                tips.add(tip)
                growth = max(growth, measured)
            except (KeyError, TypeError, ValueError, OverflowError, AttributeError, IndexError):
                reasons.append("unverified_incomplete_or_duplicate_trial")
    # No missing measurement may silently become a zero or a 6.3-core minimum.
    cpu = max(observed_cpu) if len(tips) == 2 else None
    if type(hosts) not in (list, tuple) or not hosts:
        reasons.append("no_authenticated_allocations")
        hosts = []
    for envelope in hosts:
        try:
            if not isinstance(verified_hosts, (list, tuple, set, frozenset)) or fingerprint(envelope) not in verified_hosts:
                raise ValueError
            host, pools, available, overhead = _host(envelope, pool_count)
            if host in host_ids or pools & allocated:
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            reasons.append("unverified_invalid_duplicate_or_paid_allocation")
            continue
        host_ids.add(host)
        allocated.update(pools)
        needed = _budget(len(pools), growth, cpu)
        for k in RESOURCES:
            needed[k] += overhead[k]
        headroom = {k: available[k] - needed[k] for k in RESOURCES}
        if cpu is not None and min(headroom.values()) < 0:
            reasons.append("insufficient_host_capacity")
        rows.append({"host_id": host, "pool_ids": sorted(pools), "available": available,
                     "support_reserve": overhead, "required": needed,
                     "headroom": headroom if cpu is not None else None})
    missing = sorted(set(range(pool_count)) - allocated)
    if missing:
        reasons.append("unallocated_pools")
    total = _budget(pool_count, growth, cpu)
    for k in RESOURCES:
        total[k] += sum(r["support_reserve"][k] for r in rows)
    return {"capacity_pass": not reasons, "reasons": sorted(set(reasons)), "required": total,
            "measured_pool_cpu_millicores": cpu, "planning_only": cpu is None,
            "hosts": rows, "unallocated_pool_ids": missing, "accepted_trial_count": len(tips),
            "scope": "TEST resource arithmetic only. Host pins and trial provenance require external verification."}
