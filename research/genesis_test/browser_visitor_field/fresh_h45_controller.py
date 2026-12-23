"""Single-run private coordinator. No implicit trust in HTTP or browser status.

Use a separately pinned approved decision, an authenticated read-only four-seat
barrier and independently authenticated owner/Safari channels. Provider owns
actual starts and shutdown; this entry point requires an already protected
private window. It always requests closeout, including on interruption.
"""
from copy import deepcopy
from secrets import token_hex
from cryptogenesis import history
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from fresh_h45_provider import inspect, verify, digest, pin, SEATS
from fresh_h45_receipts import check_floor, check_intent, need, scope
from fresh_h45_round import FreshRound
from h3_payment_readback import verified_h3_renewal


def run_once(plan, decision, decision_pin, funded, ttl, backend, roster, rounds, io, clock):
    """io supplies only authenticated operations; every claim must be durable."""
    plan,decision = deepcopy(plan),deepcopy(decision)
    plan_id = inspect(plan)["plan_sha"]
    floor = check_floor(funded)
    bank = scope(funded,ttl)
    profile = funded["profile"]
    stop = plan["stop"]["at"]
    run = plan["run"]
    need(digest(bank)==plan["sponsor_scope"] and pin(decision_pin) and digest(decision)==decision_pin)
    need(decision==dict(schema="community-00001-private-fresh-h45/1",run=run,plan=plan_id,
                        retained=digest(funded["retained"]),reports=decision["reports"],
                        channel=plan["owner_channel"]) and pin(decision["reports"]))
    need(isinstance(rounds,FreshRound) and rounds.deadline==stop)

    def read_phase(phase):
        start = int(clock())
        challenge = token_hex(32)
        obs = io.provider_observation(phase,challenge)
        verify(plan,obs,challenge,phase,start,int(clock()))

    def window():
        read_phase("gateway-ready")
        need(io.bound_channels(run,plan["phone_route"],plan["owner_channel"],
                               decision_pin,decision["reports"]) is True)
        need(plan["approved_from"]<=int(clock())<stop)

    def claim(phase, ref):
        window()
        need(io.claim(run,phase,ref) is True)
        window()

    def observe(kind, expected):
        window()
        challenge = token_hex(32)
        start = int(clock())
        seen = io.owner_observation(kind,challenge,stop)
        need(seen==dict(run=run,decision=decision_pin,kind=kind,challenge=challenge,
                        id=expected,at=seen["at"]) and type(seen["at"]) is int
             and start<=seen["at"]<=int(clock())<stop)
        window()

    def finish(parent, anchor, keys, wire, txid, visitor):
        height = parent.height+1
        claim("admit-"+str(height),txid)
        record = dict(parent=parent.tip,txid=txid)
        if height==4:
            record["grant_id"]=grant_id
        acks = io.stage_phase(run,height,deepcopy(record),stop)
        need(acks=={seat:digest(dict(run=run,height=height,seat=seat,record=record)) for seat in SEATS})
        window()
        candidate,seal = rounds.offer_exact(parent,wire,txid,visitor,keys)
        window()
        response = io.owner_witness(height,deepcopy(seal),txid,stop)
        window()
        head,advanced,receipt = rounds.accept_witnessed(parent,seal,response,profile["policy"],
                                                       profile["pin"],anchor,backend,txid)
        need(head.tip==candidate.tip and receipt["supply"]==10000 and receipt["height"]==height
             and receipt["persisted"]==list(SEATS) and receipt["id"]==txid)
        cp = response["checkpoint"]
        check,next_keys = history.authenticate(profile["policy"],profile["pin"],cp,
            at_unix=int(clock()),minimum_height=height,previous=anchor,backend=backend)
        need(check==advanced)
        window()
        need(io.publish_verified(height,seal,response,receipt,stop) is True)
        window()
        return head,advanced,next_keys,receipt

    try:
        claim("run",decision_pin)
        renewed = io.renewal(run,stop)
        anchor,keys = verified_h3_renewal(floor,funded["retained"],renewed,
            tip_pin=floor.tip,retained_pin=decision["retained"],witness_policy=profile["policy"],
            witness_pin=profile["pin"],backend=backend,now=int(clock()),stop=stop)
        window()
        rounds.restore_h3_payment_floor(floor,roster,funded["retained"],renewed,
            tip_pin=floor.tip,retained_pin=decision["retained"],witness_policy=profile["policy"],
            witness_pin=profile["pin"],backend=backend)
        window()
        need(io.ready(floor.tip,stop) is True)
        grant = deepcopy(io.read_grant(stop))
        need(set(grant)=={"id","body","proof"})
        grant_id = grant.pop("id")
        observe("grant",grant_id)
        visitor = check_intent(funded,grant,grant_id,ttl)
        rounds.bind_fresh(funded,ttl,grant_id)
        claim("sponsor",grant_id)
        signed = deepcopy(io.owner_sponsor(deepcopy(grant),grant_id,stop))
        need(canonical(dict(body=signed["body"],proof=signed["proof"]))==canonical(grant))
        txid = transaction_id(signed)
        four,anchor,keys,registration = finish(floor,anchor,keys,canonical(signed),txid,visitor)
        observe("registration-verified",grant_id)
        wire = io.read_payment(stop)
        need(type(wire) is bytes and 0<len(wire)<=four.round_envelope_budget)
        item = loads(wire,max_bytes=four.round_envelope_budget)
        need(wire==canonical(item))
        paid = transaction_id(item)
        observe("payment",paid)
        five,_,_,payment = finish(four,anchor,keys,wire,paid,visitor)
        observe("receipt-verified",paid)
        return dict(registration=registration,payment=payment,tip=five.tip)
    finally:
        try:
            io.close_channels()
        finally:
            io.stop_and_reconcile(run)
            read_phase("closed")
