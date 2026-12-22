"""Orchestrate one authorized H4 return, with fail-closed provider cleanup.

No AWS/browser transport, wallet key or host execution is implemented here.
The caller must supply the authenticated, separately approved, existing Mac
provider adapter, isolated owner-local witness courier and guarded channels.
"""
from copy import deepcopy
from hashlib import sha256

from cryptogenesis.codec import loads
from cryptogenesis.submission import transaction_id
from payment_h4_controller import need, pin
from payment_h4_observed_sideband import candidate_marker
from payment_provider_gate import H3, SEATS, verify
from field_h34_payment_only import finish_current_payment


def run_payment_once(plan, funded, guarded, roster, renewed, backend, retained_pin, *,
                     clock, confirm_window, confirm_authority,
                     durable_run_claim, report_safari_ready, receive_edge,
                     stage_observed, witness_once, stop_then_readback):
    """Settle precisely one browser-local payment, or require reconciliation.

    All input callbacks run in their designated custody boundaries. The adapter
    supplying confirm_authority must verify independently approved exact-plan
    bytes and trusted provider identity, not accept readiness as authority.
    Once the run claim exists this function deliberately never retries.
    """
    plan=deepcopy(plan)
    auth=confirm_authority(plan)
    need(type(auth) is dict and set(auth)=={"run","decision","scope","scope_pin","plan"}
         and auth["run"]==plan["run"] and pin(auth["decision"]) and pin(auth["scope_pin"])
         and auth["scope"]["run"]==plan["run"] and auth["scope"]["h3_tip"]==H3
         and auth["scope"]["decision"]==auth["decision"] and auth["scope"]["stop"]==plan["stop"]["at"],
         "no independently authorized H4 runtime scope")
    from payment_provider_stdio import checked_scope
    from payment_provider_gate import inspect
    expected={'run':plan['run'],'decision':auth['decision'],'stop':plan['stop']['at'],
              'h3_tip':H3,'devices':{n:x['volume'] for n,x in plan['seats'].items()}}
    need(auth["plan"]==inspect(plan)["plan_sha"] and checked_scope(auth["scope"],auth["scope_pin"])==expected,
         "runtime authorization differs from the original five-host plan")
    deadline=plan["stop"]["at"]
    def window():
        now=int(clock())
        need(plan["approved_from"]<=now<deadline,"private decision window has closed")
        confirm_window(deepcopy(plan),deepcopy(auth),now)
    used=False
    saved_id=None
    def receive():
        nonlocal used,saved_id
        window()
        need(not used,"do not request a second browser payment")
        used=True
        response=receive_edge()
        need(type(response) is dict and set(response)=={"wire","observed","challenge","earliest"},
             "untrusted edge callback shape")
        wire=response["wire"]
        protected=candidate_marker(funded,auth["scope"],auth["scope_pin"],
                    response["observed"],wire,response["challenge"],response["earliest"],int(clock()))
        want="H4 OBSERVATION STAGED "+sha256(protected).hexdigest()
        saved_id=response["observed"]["payment_id"]
        window()
        confirmations=stage_observed(deepcopy(response),protected,deepcopy(auth))
        need(type(confirmations) is dict and set(confirmations)==set(SEATS)
             and all(confirmations[n]==want for n in SEATS),"not all original seats confirmed protected observation")
        need(transaction_id(loads(wire,max_bytes=funded["head"].round_envelope_budget))==saved_id,
             "browser stream and protected marker differ")
        window()
        return wire
    def witness(txid,seal,tip):
        window()
        need(saved_id is not None and txid==saved_id,"wrong owner witness payment")
        return witness_once(txid,seal,tip)
    result=None
    # The exact plan is authenticated above. A failed initial provider
    # readback or an ambiguous durable claim must not skip closeout.
    try:
        window()
        durable_run_claim(auth["run"],auth["decision"],auth["plan"])
        result=finish_current_payment(guarded,funded,roster,renewed,
            tip_pin=H3,retained_pin=retained_pin,backend=backend,verify_window=window,
            ready_for_safari=report_safari_ready,receive_payment_once=receive,witness_h4_once=witness)
    finally:
        # This callback must use the exact authorized five-host STOP/removal
        # and authenticated provider readback. An exception is not success.
        closed=stop_then_readback(deepcopy(plan),deepcopy(auth))
        need(type(closed) is dict and set(closed)=={"observation","challenge","earliest","now"},
             "private cleanup was not independently read back")
        verify(plan,closed["observation"],closed["challenge"],"closed",closed["earliest"],closed["now"])
    need(result is not None and saved_id is not None and result[2]["id"]==saved_id,
         "no independently witnessed payment receipt")
    return {"receipt":result[2],"parent":H3,"payment_id":saved_id,"cleanup":"five-stopped-and-baseline"}
