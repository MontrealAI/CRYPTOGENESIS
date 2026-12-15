"""Offline developer and operator review against replayed native state. No signing endpoints."""
from cryptogenesis import certified_time, ledger
from sovereign_compute import native_jobs, native_sdk


def review_job(current, actor, action, inputs):
    """Build only an unsigned native proposal, with native fee and state validation."""
    if action not in native_jobs.ACTIONS:
        raise ValueError("unknown Job operation")
    offer = native_sdk.proposal(current, actor, action, inputs)
    payload = native_sdk.read_proposal(current, actor, offer)
    body = current.transaction("compute", actor, payload)
    preview = native_sdk.simulate(current, body)
    if preview["execution"]["status"] != "committed":
        raise ValueError("Job preview refused")
    return {"unsigned": offer, "preview": preview, "settled": False}


def review_replacement(current, outgoing, incoming, incoming_policy):
    body = current.transaction("replace_validator", "governance",
        dict(outgoing=outgoing, incoming=incoming, policy=incoming_policy), valid_for=1)
    terms = current.governance_requirements(body)
    return {"unsigned": body, "tip": current.tip, "role": terms.get("approval_role", "validator"),
            "quorum": terms["quorum"], "possession": terms["possession_policy"]}


def check_approval(current, review, envelope):
    """Preview only a fully assembled public envelope for this exact transition."""
    if (current.tip != review["tip"] or review["unsigned"] != envelope["body"]
            or envelope["body"]["kind"] != "replace_validator"):
        raise ValueError("changed handover or stale review")
    current.governance_requirements(envelope["body"])
    certified_time.preview_at_head(current, [envelope])
    return {"eligible_for_submission": True, "finalized": False}


def coverage(current):
    """Ask the native policy engine which optional features this chain admits."""
    refusals = {}
    if not current.compute_config():
        try:
            review_job(current, next(iter(current.state["accounts"])), "job_commission", {})
        except ledger.LedgerError as e:
            refusals["job_commission"] = str(e)
    for kind, field in (("advance_profile", "valueless_profile_progression"),
                        ("admit_capability", "evolution_registry")):
        if field not in current.genesis:
            try:
                current.governance_requirements(current.transaction(kind, "governance", {}))
            except ledger.LedgerError as e:
                refusals[kind] = str(e)
    return refusals
