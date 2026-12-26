"""Bind independently observed H3 diagnostics to the subsequent H4/H5 run."""
from copy import deepcopy
from fresh_h45_provider import H3, SEATS, inspect, pin
from fresh_h45_receipts import need, check_floor, scope as sponsor
from payment_provider_stdio import digest, checked_scope
from payment_h4_report_barrier import bind_reports


def read_floor(plan, funded, ttl, preflight, preflight_pin, reports, expected, now):
    """Preflight is separately authorized before the seat observations exist."""
    plan_id=inspect(plan)["plan_sha"]
    head=check_floor(funded)
    need(sponsor(funded,ttl)["first_nonce"]==1
         and digest(sponsor(funded,ttl))==plan["sponsor_scope"])
    need(plan["approved_from"]<=now<plan["stop"]["at"] and pin(preflight_pin))
    scope=checked_scope(preflight,preflight_pin)
    devices={n:plan["seats"][n]["volume"] for n in SEATS}
    need(scope["run"]==plan["run"] and scope["stop"]==plan["stop"]["at"]
         and scope["h3_tip"]==H3 and scope["devices"]==devices)
    retained=digest(funded["retained"])
    state=head.state_commitment()
    for n in SEATS:
        row=expected[n]
        need(row["chain"]==head.chain_id and row["state"]==state and row["stored_floor"]==retained
             and row["binding"]==plan["seats"][n]["binding"]
             and row["approval_sha256"]==plan["seats"][n]["approval"])
    verified,_=bind_reports(scope,preflight_pin,reports,expected,now=now)
    # Commit to the four observed rows, not to a hash containing its own future decision.
    rows=deepcopy(verified["seats"])
    intent=dict(schema="community-00001-private-fresh-h45/1",run=scope["run"],
                plan=plan_id,retained=retained,reports=digest(rows),channel=plan["owner_channel"])
    return intent,rows


def bind_active(plan, intent, approved_pin, rows, now):
    """Consumes an independently authenticated pin. Does not create approval."""
    need(pin(approved_pin) and digest(intent)==approved_pin and intent["plan"]==inspect(plan)["plan_sha"])
    need(set(intent)=={"schema","run","plan","retained","reports","channel"}
         and intent["schema"]=="community-00001-private-fresh-h45/1"
         and intent["channel"]==plan["owner_channel"] and intent["run"]==plan["run"]
         and set(rows)==set(SEATS) and digest(rows)==intent["reports"]
         and type(now) is int and plan["approved_from"]<=now<plan["stop"]["at"])
    scope=dict(run=plan["run"],stop=plan["stop"]["at"],decision=approved_pin,
               h3_tip=H3,devices={s:plan["seats"][s]["volume"] for s in SEATS})
    sp=digest(scope)
    checked_scope(scope,sp)
    for n in SEATS:
        row=rows[n]["report"]
        need(rows[n]["device"]==scope["devices"][n] and row["seat"]==n and row["tip"]==H3
             and row["stored_floor"]==intent["retained"] and row["pending"]==[]
             and row["active_round"] is False and row["mount_read_only"] is True)
    return scope, dict(scope=sp,run=scope["run"],reports=digest(dict(scope=sp,seats=rows)))


def phase_packet(scope,seat,height,record):
    need(seat in SEATS and type(height) is int and height in (4,5))
    need(set(record)==({"parent","txid","grant_id"} if height==4 else {"parent","txid"}))
    need(pin(record["txid"]) and ((height==4 and pin(record["grant_id"]) and record["parent"]==H3)
         or (height==5 and isinstance(record["parent"],str) and record["parent"]!=H3)))
    return dict(scope=digest(scope),run=scope["run"],seat=seat,height=height,record=deepcopy(record))


def consume_phase(scope,seat,height,packet):
    need(packet==phase_packet(scope,seat,height,packet["record"]))
    return deepcopy(packet["record"])
