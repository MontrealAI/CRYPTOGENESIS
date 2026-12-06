"""Reconcile a frozen Job schedule with a separately retained live storage layout."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis import evm_storage, state_pages
from . import native_adapter, plan


def inspect(plan_file, layout_file, *, plan_sha256, layout_sha256):
    workload, observed_plan = plan.load_plan(plan_file)
    raw_layout = layout_file.read_bytes()
    if observed_plan != plan_sha256 or sha256(raw_layout).hexdigest() != layout_sha256:
        raise ValueError("workload or compiled layout differs from its retained pin")
    layout = json.loads(raw_layout)
    population = workload["population"]
    if (layout["population"] != population or layout["manager_source"] != workload["application_commit"]
            or layout["evm_reserve_bytes_per_word"] != evm_storage.WORD_RESERVE):
        raise ValueError("the retained layout does not cover the enrolled workload and resource profile")
    storage = layout["rc12_storage_profile"]
    state_pages.validate_storage(storage)
    cohort = list(plan.jobs(population))
    if sum(job["payout_micro_units"] for job in cohort) != plan.escrow_required(population):
        raise ValueError("funding disagrees with the canonical plan")
    shortfall = plan.funded_only_plan(population)["capitalization"]
    operations = Counter(phase for phase, *_ in native_adapter.normal_schedule(cohort))
    words = layout["lower_bound_words_at_fund_all"]
    if words != layout["distinct_fund_all_job_slots"]:
        raise ValueError("the compiled layout contains inconsistent word bounds")
    needed = words * evm_storage.WORD_RESERVE
    reserved = storage["reserved_bytes"]
    try:
        native_adapter.jobs_at(population)
    except ValueError as error:
        native_driver = str(error)
    else:
        native_driver = "descriptor population accepted"
    outcome = "RESOURCE_REFUSED_BEFORE_SIGNING" if needed > reserved else "LOWER_BOUND_WITHIN_RESERVATION"
    return {"schema": "sovereign.job-state-preflight.v1", "status": outcome,
            "plan_sha256": plan_sha256, "layout_sha256": layout_sha256, "population": population,
            "lifecycle_operations": dict(operations), "planned_lifecycle_total": sum(operations.values()),
            "terminal_dispositions": dict(Counter(job["resolution"] for job in cohort)),
            "funded_escrow_micro_units": plan.escrow_required(population),
            "minimum_valueless_balance_top_up": shortfall["governor_mint_to_employer_micro_units"],
            "minimum_valueless_allowance_increase": shortfall["employer_increase_manager_allowance_micro_units"],
            "funded_storage_words_lower_bound": words, "funded_reserve_bytes_lower_bound": needed,
            "observed_signed_reserve_bytes": reserved, "maximum_words_before_other_state": reserved // evm_storage.WORD_RESERVE,
            "native_driver_preflight": native_driver,
            "scope": "Read-only workload arithmetic and a layout lower bound. Full-state and terminal-write qualification are separate."}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("layout", type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--layout-sha256", required=True)
    options = parser.parse_args()
    result = inspect(options.plan, options.layout, plan_sha256=options.plan_sha256, layout_sha256=options.layout_sha256)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] == "RESOURCE_REFUSED_BEFORE_SIGNING":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
