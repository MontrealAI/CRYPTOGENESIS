"""Review a certified roster budget, unpaid reserve obligations, and dated funding."""

from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
from hmac import compare_digest
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, dynamic_sov_roster, founder_authority, reserve_mandates, roster_funding, wallet
from cryptogenesis.ledger import _object
from scripts.check_genesis_ownership import check_shared_funding, require_commitment
from scripts.review_sov_validator_economics import summarize
from sovereign_compute.proof_bundle import verified_history


FUNDING = "sovereign.sov-roster-external-funding-review.v1"
REPORT = "sovereign.sov-roster-economics-review.v1"


def review_funding(review, pin, checkpoint, budget):
    if review is None and pin is None:
        return {"status": "not-reviewed", "positions": 0}
    _object(review, {"schema", "checkpoint", "budget", "assessment", "funding", "funding_sources"},
            "separately reviewed roster funding")
    require_commitment(pin, "independently retained funding review")
    require_commitment(review["assessment"], "external funding assessment")
    if (review["schema"] != FUNDING or not compare_digest(codec.digest(FUNDING, review), pin)
            or review["checkpoint"] != checkpoint or review["budget"] != budget):
        raise ValueError("funding review differs from its retained commitment, checkpoint or roster budget")
    positions = review["funding"]
    if type(positions) is not list:
        raise ValueError("funding review must list its dated external positions")
    check_shared_funding(positions, review["funding_sources"])
    return {"status": "declared-positions-reconciled" if positions else "no-declared-positions",
            "positions": len(positions), "sources": len(review["funding_sources"]), "review": pin}


def payment_status(item, *, mandate, authority, height, capacity):
    due = item["due_height"]
    body = {"kind": "transfer", "actor": item["reserve"], "payload": {
        "to": item["recipient"], "amount": item["amount"], "fee": item["fee"],
        reserve_mandates.PAYMENT_FIELD: mandate["id"],
    }}
    effect = founder_authority._effect(body, reserve_profile=True)
    if authority["suspended"] or founder_authority._effect_id(effect) in authority["vetoes"]:
        return "authority-held"
    if mandate["revoked"] or not mandate["terms"]["from_height"] <= max(due, height + 1) <= mandate["terms"]["through_height"]:
        return "mandate-window"
    if not capacity:
        return "uncovered-mandate-or-balance"
    try:
        reserve_mandates.charge({**mandate}, body, max(due, height + 1))
    except ValueError:
        return "mandate-terms"
    return "past-due" if due <= height else "scheduled"


def current_reserve(state, budget, budget_pin, height):
    liabilities = state.get(roster_funding.FIELD)
    if liabilities is None:
        raise ValueError("certified history has no enrolled roster liability continuity")
    reserve = liabilities["reserve"]
    authority = state[founder_authority.FIELD]
    mandate = authority[reserve_mandates.FIELD][reserve]
    balance = state["accounts"][reserve]["balance"]
    remaining = mandate["terms"]["total_atoms"] - mandate["spent_atoms"]
    outstanding = liabilities["outstanding"].values()
    held = sum(item["amount"] + item["fee"] for item in outstanding)
    capacity = held <= min(balance, remaining)
    counts = Counter()
    scheduled = set()
    for item in outstanding:
        status = payment_status(item, mandate=mandate, authority=authority, height=height, capacity=capacity)
        counts[status] += 1
        if status == "scheduled" and item["budget"] == budget_pin:
            scheduled.add((item["due_height"], item["recipient"], item["amount"]))

    projection = deepcopy(budget)
    elapsed = [interval["interval"] for interval in projection["transition"]
               if interval["payment_height"] is not None and interval["payment_height"] <= height]
    projection["transition"] = [interval for interval in projection["transition"] if interval["interval"] not in elapsed]
    for interval in projection["transition"]:
        for seat, cost in interval["operators"].items():
            approved = (interval["payment_height"], state["validator_payees"][seat], int(cost["reserve_cap_atoms"]))
            if approved not in scheduled:
                cost["reserve_cap_atoms"] = "0"
    if mandate["revoked"] or authority["suspended"] or height >= mandate["terms"]["through_height"]:
        mandate_status = "held"
    elif height + 1 < mandate["terms"]["from_height"]:
        mandate_status = "pending"
    else:
        mandate_status = "operative"
    return projection, {
        "mandate": mandate["id"],
        "mandate_status": mandate_status,
        "balance_atoms": str(balance),
        "mandate_remaining_atoms": str(remaining),
        "outstanding_gross_atoms": str(held),
        "earlier_budget_obligations": sum(item["budget"] != budget_pin for item in outstanding),
        "past_due_unpaid": sum(item["due_height"] <= height for item in outstanding),
        "settled_obligations": liabilities["settled_count"],
        "outstanding_status": dict(counts),
        "elapsed_scheduled_intervals": elapsed,
    }


def verify(directory, checkpoint, budget, scenarios, *, funding=None, funding_pin=None):
    _object(checkpoint, {"chain_id", "height", "block_id", "state_root"}, "independently retained checkpoint")
    require_commitment(checkpoint["state_root"], "independently retained state root")
    history = verified_history(directory, {"chain_id": checkpoint["chain_id"], "height": checkpoint["height"],
                                           "tip": checkpoint["block_id"], "root": checkpoint["state_root"]})
    try:
        chain = history.ledger
        state = chain.state
        scope = state.get("validator_roster_scope")
        budget_pin = dynamic_sov_roster._budget_commitment({"budget": budget})
        if scope is None or not compare_digest(scope["budget"], budget_pin):
            raise ValueError("budget differs from the certified current roster scope")
        projection, reserve = current_reserve(state, budget, budget_pin, chain.height)
        stress = summarize({"validators": state["validators"], "validator_economics": chain.genesis["validator_economics"]},
                           projection, chain.quorum, scenarios)
        return {**stress, "schema": REPORT, "checkpoint": checkpoint, "roster_scope": scope, "native_reserve": reserve,
                "scenario_review": codec.digest(scenarios["schema"], scenarios),
                "external_funding": review_funding(funding, funding_pin, checkpoint, budget_pin),
                "fee_coverage_basis": "scenario-projection", "actual_revenue_verified": False}
    finally:
        history.close()


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("budget", type=Path)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("--funding-review", type=Path)
    parser.add_argument("--funding-pin")
    args = parser.parse_args(argv)
    try:
        reviewed = None if args.funding_review is None else wallet.read_json(args.funding_review)
        report = verify(args.history, wallet.read_json(args.checkpoint), wallet.read_json(args.budget),
                        wallet.read_json(args.scenarios), funding=reviewed, funding_pin=args.funding_pin)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, "Roster economics review did not verify. Inspect the protected inputs locally.\n")
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
