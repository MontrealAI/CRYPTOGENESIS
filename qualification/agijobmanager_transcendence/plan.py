"""Freeze and stream a deterministic, bounded valueless benchmark workload."""

from hashlib import sha256
import json
import re


SCHEMA = "sovereign.agijobmanager-transcendence-plan.v1"
APPLICATION_COMMIT = "5d5670df9dbbc79da115e0a44b71989f34df58c1"
RC9_SOURCE = "055de3aea48d240a2f9cda152abfc3b7a31acbed"
MILESTONES = (1_000, 10_000, 100_000, 1_000_000)
EMPLOYER = "employer"
AGENT = "agent"
REVIEWERS = ("reviewer1", "reviewer2", "reviewer3")
PAYOUT_ORIGIN = 100_001
PAYOUT_CYCLE = 7
FIRST_JOB = 2
FIRST_TOKEN = 1
SUPPLY = 840_000_000
REVIEW_REWARD_PERCENT = 8
DETAILS = "Valueless matched workload"
RESOURCE_AMOUNTS = frozenset({
    "driver_heap_mib", "geth_cache_mib", "geth_minimum_free_disk_megabytes",
    "maximum_driver_rss_bytes", "minimum_available_memory_bytes",
    "minimum_free_bytes", "minimum_free_inodes", "wall_budget_seconds",
    "window_reserved_bytes", "window_reserved_inodes", "window_reserved_seconds",
})


def make_plan(population):
    if type(population) is not int or not 1 <= population <= MILESTONES[-1]:
        raise ValueError("population is outside the v1 qualification range")
    return {
        "schema": SCHEMA,
        "application_release": "v1.20.2",
        "application_commit": APPLICATION_COMMIT,
        "native_base": RC9_SOURCE,
        "population": population,
        "starting_next_job_id": FIRST_JOB,
        "starting_next_token_id": FIRST_TOKEN,
        "assignment_timeout_seconds": 3600,
        "validation_reward_percent": REVIEW_REWARD_PERCENT,
        "reviewers": list(REVIEWERS),
        "max_assigned_per_wave": 3,
        "details": DETAILS,
        "funding": {"payout_origin_micro_units": PAYOUT_ORIGIN, "payout_cycle": PAYOUT_CYCLE,
                    "zero_based_cancel_remainder": 3, "cancel_cycle": 4},
        "sequence": ["fund_all", "verify_funded_checkpoint", "cancel_unassigned",
                     "assign_submit_review_and_accept_by_wave", "verify_terminal_checkpoint"],
        "time_scope": "Explicit employer acceptance and cancellation. No automatic finalization or real-time claim.",
        "competitive_objectives": {"useful_throughput_min_ratio": "2.00", "p95_finality_max_ratio": "0.50",
                                   "complete_cost_max_ratio": "0.70"},
    }


def funded_only_plan(population):
    """Freeze the minimal mock capitalization for a distinct funded-only arm."""
    frozen = make_plan(population)
    escrow = escrow_required(population)
    employer_balance, employer_allowance = 399_999_999, 399_999_998
    mint = max(0, escrow - employer_balance)
    approval = max(0, escrow - employer_allowance)
    return {**frozen, "qualification_scope": "FUND_ONLY",
            "capitalization": {"additional_roles": [], "opening_supply_micro_units": SUPPLY,
                "opening_employer_balance_micro_units": employer_balance,
                "opening_employer_allowance_micro_units": employer_allowance,
                "required_escrow_micro_units": escrow, "governor_mint_to_employer_micro_units": mint,
                "employer_increase_manager_allowance_micro_units": approval,
                "expected_supply_micro_units": SUPPLY + mint,
                "maximum_new_authorization_transactions": int(bool(mint)) + int(bool(approval))},
            "sequence": ["original_46_receipt_opening", "authorize_and_verify_minimal_capitalization_and_allowance",
                         "fund_all", "verify_funded_checkpoint", "export_and_replay_from_empty_archive"],
            "time_scope": (f"Valueless developer chain. All {population:,} registered obligations remain funded at export. "
                           "No terminal or actual elapsed-time claim.")}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def guarded_funded_plan(population, resources):
    if (type(resources) is not dict or resources.keys() != RESOURCE_AMOUNTS | {"calibration_10k_sha256"}
            or any(type(resources[key]) is not int or not 0 < resources[key] < 2**53 for key in RESOURCE_AMOUNTS)):
        raise ValueError("invalid exact resource envelope")
    calibration = resources["calibration_10k_sha256"]
    if (type(calibration) is not str or re.fullmatch(r"[0-9a-f]{64}", calibration) is None
            or resources["minimum_free_bytes"] < 3 * 1024**3
            or not resources["window_reserved_seconds"] < resources["wall_budget_seconds"] <= 86_400):
        raise ValueError("invalid resource calibration, retained space or wall budget")
    return {**funded_only_plan(population), "checkpoint_layout": "FUNDED_NDJSON_V1",
            "derived_from_plan_sha256": sha256(encoded(make_plan(population))).hexdigest(),
            "resource_envelope": resources,
            "sequence": ["frozen_46_receipt_opening", "verify_exact_mock_capitalization_and_allowance",
                         "bounded_fund_all_no_settlement", "verify_one_streamed_funded_checkpoint",
                         "cold_replay_in_new_archive"],
            "time_scope": ("Valueless developer execution only. End-of-archive anchor holds all original funded "
                           "obligations. No terminal, finality, or elapsed-time claim.")}


def plan_bytes(population, *, funded_only=False, resources=None):
    if resources is not None:
        if not funded_only:
            raise ValueError("the streamed resource envelope applies to funded-only plans")
        return encoded(guarded_funded_plan(population, resources))
    return encoded(funded_only_plan(population) if funded_only else make_plan(population))


def load_plan(path):
    with path.open("rb") as source:
        raw = source.read(16_385)
    if len(raw) > 16_384:
        raise ValueError("plan exceeds the v1 descriptor size")
    value = json.loads(raw)
    if type(value) is not dict:
        raise ValueError("plan is outside the frozen canonical v1 workload")
    expected = plan_bytes(value.get("population"), funded_only=value.get("qualification_scope") == "FUND_ONLY",
                          resources=value.get("resource_envelope"))
    if raw != expected:
        raise ValueError("plan is outside the frozen canonical v1 workload")
    return value, sha256(raw).hexdigest()


def jobs(population):
    make_plan(population)
    for index in range(population):
        job_id = FIRST_JOB + index
        yield {"id": job_id, "payout_micro_units": PAYOUT_ORIGIN + index % PAYOUT_CYCLE,
               "spec": f"urn:sov:job:{job_id:07d}", "delivery": f"urn:sov:work:{job_id:07d}",
               "resolution": "cancelled" if index % 4 == 3 else "settled"}


def escrow_required(population):
    """Sum the payout schedule without materializing its Jobs."""
    if type(population) is not int or not 0 <= population <= MILESTONES[-1]:
        raise ValueError("invalid funded prefix")
    cycles, remainder = divmod(population, PAYOUT_CYCLE)
    variation = cycles * PAYOUT_CYCLE * (PAYOUT_CYCLE - 1) // 2 + remainder * (remainder - 1) // 2
    return population * PAYOUT_ORIGIN + variation
