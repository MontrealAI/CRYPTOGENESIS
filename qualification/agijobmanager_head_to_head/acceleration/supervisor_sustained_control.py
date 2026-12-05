"""Offer bounded concurrent authenticated writes to a local two-slot pool."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
import os
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from time import perf_counter_ns, sleep
from unittest.mock import patch

from sovereign_compute import prague_state_execution as execution
from sovereign_compute.isolated_vm import WorkerUnavailable
from tests.test_prague_worker_supervisor import _OWNER, _TARGET, _fixture, _pool


_DURATION_NS = 20_000_000_000
_MAX_PER_CALLER = 3_000
_OFFERERS = 8
_SLOTS = 2
_ZERO = "0" * 64


def _summary(values):
    ordered = sorted(values)
    return {f"p{percent}": ordered[ceil(len(ordered) * percent / 100) - 1] for percent in (50, 95, 99)}


def _check(word, executed):
    response, accounts, slots = executed
    receipt = response["receipt"]
    expected = f"{word + 1:064x}"
    if (accounts != {_OWNER, _TARGET} or slots != {(_TARGET, _ZERO)}
            or receipt["outcome"] != "success" or receipt["output"] != expected
            or response["balances"] != {} or set(response["records"]) != {_TARGET}
            or response["records"][_TARGET]["slots"] != {_ZERO: expected}):
        raise ValueError("accepted exchange returned the wrong independent update")


def _offers(caller, deadline):
    accepted = []
    refused = []
    for offer in range(_MAX_PER_CALLER):
        start = perf_counter_ns()
        if start >= deadline:
            return accepted, refused
        word = caller * _MAX_PER_CALLER + offer + 1
        try:
            _check(word, _fixture(word, transition=True))
        except WorkerUnavailable as error:
            if str(error.__cause__) != "Prague supervisor capacity unavailable":
                raise
            refused.append(perf_counter_ns() - start)
        else:
            accepted.append(perf_counter_ns() - start)
        sleep(0.01)
    raise ValueError("sustained control reached its offer limit")


def _cpu_seconds(usage):
    return usage.ru_utime + usage.ru_stime


def exercise():
    baseline = _fixture(41, transition=True)
    _check(41, baseline)
    before, child_before = getrusage(RUSAGE_SELF), getrusage(RUSAGE_CHILDREN)
    with _pool(_SLOTS) as pool, patch.object(execution, "Popen", pool.start_guest):
        with ThreadPoolExecutor(_OFFERERS) as executor:
            start = perf_counter_ns()
            futures = [executor.submit(_offers, caller, start + _DURATION_NS) for caller in range(_OFFERERS)]
            accepted = []
            refused = []
            for future in futures:
                successes, denials = future.result()
                accepted.extend(successes)
                refused.extend(denials)
            end = perf_counter_ns()
        if _fixture(41, transition=True) != baseline:
            raise ValueError("post-pressure update differs from the stock worker")
    if not accepted or not refused:
        raise ValueError("expected both successful writes and capacity refusals")
    after, child_after = getrusage(RUSAGE_SELF), getrusage(RUSAGE_CHILDREN)
    return {
        "schema": "sovereign.prague-supervisor-sustained-control/v1",
        "scope": "local isolated authenticated V5 exchanges, no consensus or certificate generation",
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "configured_slots": _SLOTS, "concurrent_offerers": _OFFERERS,
        "scheduled_duration_ns": _DURATION_NS, "observed_duration_ns": end - start,
        "offers": len(accepted) + len(refused), "exact_updates": len(accepted),
        "capacity_refusals": len(refused), "other_failures": 0,
        "accepted_latency_ns": _summary(accepted), "refusal_latency_ns": _summary(refused),
        "broker_cpu_seconds": _cpu_seconds(after) - _cpu_seconds(before),
        "child_cpu_seconds": _cpu_seconds(child_after) - _cpu_seconds(child_before),
        "broker_peak_rss_kib": after.ru_maxrss, "children_peak_rss_kib": child_after.ru_maxrss,
        "followup_matches_stock": True,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    evidence = exercise()
    with args.output.open("x") as output:
        json.dump(evidence, output, indent=2)
        output.write("\n")
    print(json.dumps(evidence))


if __name__ == "__main__":
    main()
