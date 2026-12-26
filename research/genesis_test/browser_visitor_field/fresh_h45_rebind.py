"""Bind the post-renewal browser build without changing the original ledger.
Uses separate independently approved preflight and settlement digests.
Requires byte-for-byte browser reconstruction outside the hosted gateway.
No action, signature, write or change to stock verification rules.
"""
from copy import deepcopy
from hashlib import sha256
from cryptogenesis.codec import canonical
from fresh_h45_binding import bind_active
from fresh_h45_provider import inspect, digest, H3, GENESIS, pin
from fresh_h45_receipts import need,check_floor,scope
from h3_payment_readback import verified_h3_renewal
from payment_boot_delivery import decode


def transition(funded,old_plan,old_decision,prior_pin,rows,prior_raw,
               renewed,backend,rebuilt,independent_raw,now):
    _,before=bind_active(old_plan,old_decision,prior_pin,rows,now)
    head=check_floor(funded)
    retained=digest(funded["retained"])
    need(retained==old_decision["retained"])
    verified_h3_renewal(head,funded["retained"],renewed,tip_pin=H3,retained_pin=retained,
        witness_policy=funded["profile"]["policy"],witness_pin=funded["profile"]["pin"],
        backend=backend,now=now,stop=old_plan["stop"]["at"])
    need(type(prior_raw) is type(rebuilt) is type(independent_raw) is bytes
         and 0<len(prior_raw)<=16384 and 0<len(rebuilt)<=16384 and rebuilt==independent_raw)
    need(sha256(prior_raw).hexdigest()==old_plan["gateway_build"])
    old=decode(prior_raw)
    new=decode(rebuilt)
    need(set(old)==set(new)=={"schema","profile","files","guidedEndsAt"}
         and new["schema"]==old["schema"]=="omega-private-field-public-1"
         and type(new["guidedEndsAt"]) is int and new["guidedEndsAt"]==old["guidedEndsAt"]==old_plan["stop"]["at"]
         and set(old["files"])==set(new["files"]) and len(new["files"])==22
         and all(pin(x) for x in new["files"].values()))
    p=deepcopy(old["profile"])
    floor=p["walletFloor"]
    need(p["genesisSha256"]==GENESIS and p["recipient"]=="alice"
         and digest(scope(funded,p["sponsorTTLBlocks"]))==old_plan["sponsor_scope"]
         and floor["chain"]==head.chain_id and floor["height"]==3
         and floor["tip"]==H3 and floor["head"]==retained)
    floor["head"]=digest(renewed)
    need(canonical(p)==canonical(new["profile"]))
    plan=deepcopy(old_plan)
    plan["gateway_build"]=sha256(rebuilt).hexdigest()
    need(plan["gateway_build"]!=old_plan["gateway_build"])
    decision=dict(old_decision,plan=inspect(plan)["plan_sha"])
    need(decision["reports"]==old_decision["reports"] and decision["run"]==before["run"])
    return plan,decision


def verify_transition(proposal,independent_pin,rows,now):
    plan,decision=proposal
    need(digest(decision)==independent_pin)
    live,barrier=bind_active(plan,decision,independent_pin,rows,now)
    return live,barrier


def advance_local(owner,proposal,approval,rows,confirm,claim):
    """Installed only by the attended owner after the separate live approval."""
    from fresh_h45_owner import Owner
    need(isinstance(owner,Owner) and owner.phase=="sponsor")
    owner.window()
    plan,decision=proposal
    _same_window(owner.plan,owner.authority,owner.reports,plan,decision,approval)
    verify_transition(proposal,approval,rows,int(owner.clock()))
    need(confirm(approval,owner.reports,owner.run,owner.stop) is True)
    owner.phase="hold"
    owner.plan,owner.authority=deepcopy(plan),approval
    owner.confirm,owner.claim=confirm,claim
    owner.window()
    owner.phase="sponsor"


def _same_window(old,previous,reports,new,decision,approval):
    need(old["gateway_build"]!=new["gateway_build"] and approval!=previous
         and canonical(new)==canonical(dict(old,gateway_build=new["gateway_build"]))
         and decision["reports"]==reports and digest(decision)==approval
         and decision["plan"]==inspect(new)["plan_sha"])


def advance_remote(remote,bridge,previous_plan,previous_decision,proposal,approval,rows,now):
    """Never resend the H3 renewal when connecting the final browser build."""
    from fresh_h45_exchange import RemoteOwner
    from fresh_h45_handoff import OrderedBridge
    need(isinstance(remote,RemoteOwner) and isinstance(bridge,OrderedBridge)
         and remote.exchange==bridge.exchange and remote.cursor==bridge.cursor==1
         and remote.run==bridge.run==previous_plan["run"]
         and remote.stop==bridge.stop==previous_plan["stop"]["at"]
         and remote.decision==bridge.decision==digest(previous_decision))
    plan,decision=proposal
    _same_window(previous_plan,remote.decision,previous_decision["reports"],plan,decision,approval)
    verify_transition(proposal,approval,rows,now)
    bridge.decision=remote.decision=approval
