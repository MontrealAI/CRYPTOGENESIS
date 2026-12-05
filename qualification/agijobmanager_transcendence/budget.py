"""Compute finite mock-token spending authority for the frozen workload."""

from . import audit, plan


BOND_FIELDS = frozenset({"basis_points", "minimum", "maximum"})
ALLOWANCE_ROLES = (plan.EMPLOYER, plan.AGENT, *plan.REVIEWERS)


def bond(payout, terms, *, assignment_seconds=None, duration_limit=0):
    audit.fields(terms, BOND_FIELDS, "bond terms")
    bps = audit.quantity(terms["basis_points"], "bond basis points")
    minimum = audit.quantity(terms["minimum"], "minimum bond")
    maximum = audit.quantity(terms["maximum"], "maximum bond")
    if not (bps or minimum or maximum):
        return 0
    reserved = max(payout * bps // 10_000, minimum)
    if assignment_seconds is None:
        return min(reserved, maximum, payout)
    if duration_limit:
        reserved += reserved * assignment_seconds // duration_limit
    return min(reserved, maximum, payout) if maximum else min(reserved, payout)


def allowance_envelope(frozen, pin, terms):
    """Model cumulative ERC-20 spending over the unchanged v1 operation order."""
    audit.fields(terms, {"checkpoint", "allowances", "agent_terms", "reviewer_terms", "duration_limit"},
                 "opening allowance capture")
    if type(terms["checkpoint"]) is not str or not terms["checkpoint"]:
        raise ValueError("bind bond terms and allowances to the verified opening checkpoint")
    available = audit.amounts(terms["allowances"], set(ALLOWANCE_ROLES), "opening allowance")
    duration_limit = audit.quantity(terms["duration_limit"], "Job duration limit")
    duration = frozen["assignment_timeout_seconds"]
    totals = dict.fromkeys(ALLOWANCE_ROLES, 0)
    peak_bonds = dict.fromkeys(ALLOWANCE_ROLES, 0)
    first_shortfall = {}
    for job in plan.jobs(frozen["population"]):
        payout = job["payout_micro_units"]
        costs = {plan.EMPLOYER: payout}
        if job["resolution"] == "settled" and frozen.get("qualification_scope") != "FUND_ONLY":
            costs[plan.AGENT] = bond(payout, terms["agent_terms"], assignment_seconds=duration,
                                     duration_limit=duration_limit)
            costs.update(dict.fromkeys(plan.REVIEWERS, bond(payout, terms["reviewer_terms"])))
        for role, debit in costs.items():
            if role not in first_shortfall and totals[role] + debit > available[role]:
                first_shortfall[role] = {"job_id": job["id"], "required_micro_units": debit,
                                         "remaining_micro_units": available[role] - totals[role]}
            totals[role] += debit
            if role != plan.EMPLOYER:
                peak_bonds[role] = max(peak_bonds[role], debit)
    return {"schema": "sovereign.agijobmanager-transcendence-allowance.v1", "plan_sha256": pin,
            "opening_checkpoint": terms["checkpoint"], "available_micro_units": available,
            "required_cumulative_micro_units": totals, "largest_single_bond_micro_units": peak_bonds,
            "first_shortfall_by_role": first_shortfall,
            "allowance_status": "FAIL" if first_shortfall else "PASS",
            "scope": "Opening ERC-20 authority for the frozen workload. Recovery approvals require fresh remaining obligations."}
