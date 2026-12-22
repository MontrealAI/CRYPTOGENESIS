"""Validate a disposable-test handoff between placement and payment authority.

Do not derive authority from a placement receipt. Hashes of both observations
and decision bytes must be supplied by independent trusted readers. This
module owns no provider transport and issues no approval.
"""
from copy import deepcopy

from payment_h4_controller import h, need, pin, shape
from payment_provider_gate import inspect, H3
from payment_provider_stdio import checked_scope
from payment_boot_delivery import decode
from payment_h4_tls_probe import exact_ip


def require_ready_payment_handoff(proposal_raw, proposal_pin, proof_pin,
                                  authority, expected_decision, *, now):
    """Refuse partial, stale or mixed handoffs; never mint a decision."""
    plan, auth = _authenticate_handoff(
        proposal_raw, proposal_pin, proof_pin, authority, expected_decision)
    need(type(now) is int and plan["approved_from"] <= now < plan["stop"]["at"],
         "final private plan differs or window is closed")
    return plan, auth


def _authenticate_handoff(proposal_raw, proposal_pin, proof_pin, authority, expected_decision):
    """Check binding only. The caller owns the window and any closeout."""
    need(type(proposal_raw) is bytes and 0 < len(proposal_raw) <= 65536
         and pin(proposal_pin) and h(proposal_raw) == proposal_pin,
         "placement proposal is not independently pinned")
    proposal = shape(decode(proposal_raw),
        "plan plan_sha origin placement can_activate private_mac_route_proof")
    need(proposal["can_activate"] is False and pin(proposal["placement"])
         and pin(proof_pin) and proposal["private_mac_route_proof"] == proof_pin,
         "missing independently verified private Mac readiness")
    plan = proposal["plan"]
    plan_pin = inspect(plan)["plan_sha"]
    need(proposal["plan_sha"] == plan_pin, "final private plan differs")
    origin = proposal["origin"]
    need(type(origin) is str and origin.startswith("https://")
         and origin == "https://" + exact_ip(origin.removeprefix("https://")),
         "wrong private origin")
    auth = shape(authority, "run decision scope scope_pin plan")
    need(pin(expected_decision) and auth["decision"] == expected_decision
         and expected_decision != proposal["placement"] and auth["plan"] == plan_pin
         and auth["run"] == plan["run"],
         "no separate exact final-plan authority")
    scope = checked_scope(auth["scope"], auth["scope_pin"])
    expected = {"run":plan["run"],"decision":expected_decision,
                "stop":plan["stop"]["at"],"h3_tip":H3,
                "devices":{n:x["volume"] for n,x in plan["seats"].items()}}
    need(scope == expected, "authority scope differs from original seats")
    return deepcopy(plan), deepcopy(auth)


def run_bound_payment_once(proposal_raw, proposal_pin, proof_pin, expected_decision,
                           funded, guarded, roster, renewed, backend, retained_pin, *,
                           clock, confirm_authority, receive_edge, **callbacks):
    """Compose independently verified inputs and a single observed origin.

    No transport or credentials. The caller authenticates pins independently.
    Only the coordinator owns the durable claim and authenticated closeout.
    """
    from payment_h4_coordinator import run_payment_once
    need(type(proposal_raw) is bytes and 0 < len(proposal_raw) <= 65536
         and pin(proposal_pin) and h(proposal_raw) == proposal_pin,
         "placement proposal is not independently pinned")
    proposal = decode(proposal_raw)
    authority = confirm_authority(deepcopy(proposal["plan"]))
    # Once exact authority is authenticated, even the first clock read must
    # be inside run_payment_once's try/finally. Never claim a closed window.
    plan, auth = _authenticate_handoff(
        proposal_raw, proposal_pin, proof_pin, authority, expected_decision)

    def observed_once():
        response = deepcopy(receive_edge())
        observation = response["observed"]
        need(observation["origin"] == proposal["origin"]
             and type(observation["observed_at"]) is int
             and observation["observed_at"] >= plan["approved_from"],
             "observation outside approved route or window")
        return response

    return run_payment_once(plan, funded, guarded, roster, renewed, backend, retained_pin,
                            clock=clock, confirm_authority=lambda _: auth,
                            receive_edge=observed_once, **callbacks)
