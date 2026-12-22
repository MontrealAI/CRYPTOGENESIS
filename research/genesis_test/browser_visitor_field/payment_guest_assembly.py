"""Concrete Linux H3 guest assembly for the reviewed private provider bootstrap.

No CLI or remote discovery. The caller must authenticate the exact configuration
and independently staged operator files and establish the original provider
fence. This module only runs the measured stock executable on the fixed device.
"""
import os
import time
from pathlib import Path
from hashlib import sha256

from cryptogenesis.codec import canonical, loads, MAX_BYTES
from field_driver import Pipe, RESPONSE_LIMIT
from guarded_h2_round import ensure, decode_stock_poll
from reconcile_guest import RUNTIME
from h3_payment_readback import verified_h3_renewal
from payment_provider_stdio import Guest, checked_scope, digest, pin
from payment_seat_mount import PaymentMount
from seat_preflight_h3 import inspect_h3


class FixedStock:
    def __init__(self, kit, state, seat, runtime, binding, approval, budget, *, pipe_factory=Pipe):
        self.budget=budget
        self.pipe=pipe_factory([str(kit/"python/bin/python3.12"),"-ISB",
                                str(kit/"candidate/service.py"),runtime,seat,binding,approval],state)
    def call(self,op,*args,remaining):
        stop=time.monotonic()+remaining
        self.pipe.write(canonical([op,*args],max_bytes=self.budget+MAX_BYTES+128)+b"\n",stop)
        raw=self.pipe.response(stop,RESPONSE_LIMIT)
        if op=="poll":
            return decode_stock_poll(raw,self.budget,RESPONSE_LIMIT)
        return loads(raw[:-1],max_bytes=self.budget+MAX_BYTES+128)
    def close(self):
        self.pipe.close()
        ensure(self.pipe.p.poll()==0,"stock guest did not close cleanly; retain the volume fence")


def startup_context(cfg, config_pin, authenticated_provider, now):
    required={"seat","scope","scope_pin","volume","root_volume","node","mount",
              "kit","control","lock_root","claim_root","readback_plan_pin","approval_pin",
              "binding","retained_pin","frame_bytes","not_before"}
    ensure(set(cfg)==required and digest(cfg)==config_pin,"guest bootstrap bytes differ")
    scope=checked_scope(cfg["scope"],cfg["scope_pin"])
    seat=cfg["seat"]
    ensure(seat in scope["devices"] and digest({"volume":cfg["volume"]})==scope["devices"][seat]
           and cfg["volume"]!=cfg["root_volume"]
           and all(pin(cfg[k]) for k in ("readback_plan_pin","approval_pin","binding","retained_pin"))
           and type(cfg["frame_bytes"]) is type(cfg["not_before"]) is int
           and 0 < cfg["frame_bytes"] <= 0xffffffff and cfg["not_before"]<=now<scope["stop"],
           "guest device pin or authorized window differs")
    ensure(authenticated_provider=={"decision":scope["decision"],"scope":cfg["scope_pin"],
       "seat":seat,"device":scope["devices"][seat],"stop":scope["stop"],
       "independent_stop_verified":True},"externally verified STOP and original device required")
    return scope


def serve_original(config, config_pin, funded, renewed, roster, backend, *,
                   authenticated_provider, confirm_provider, confirm_package,
                   read_operator_barrier, read_observed_payment, claim_once):
    """Only callable from a reviewed, preauthorized private provider bootstrap.

    The callback that confirms provider authority and STOP is independent of
    stdin. Barriers and observed payment IDs arrive via protected staging, not
    arbitrary frames. Use the existing scope-specific no-network signer path.
    """
    from pending_recovery_guest import physical_device, physical_lease
    from pending_kernel_mount import MountSession
    from pending_remote import Frames
    from pending_two_phase import private
    from pinned_stock_bootstrap import attach_stock_baseline
    ensure(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino,
           "reviewed private mount namespace required")
    cfg=loads(canonical(config,max_bytes=MAX_BYTES),max_bytes=MAX_BYTES)
    scope=startup_context(cfg,config_pin,authenticated_provider,int(time.time()))
    seat=cfg["seat"]
    physical_pin=scope["devices"][seat]
    mount=private(Path(cfg["mount"]))
    for key in ("kit","control","lock_root","claim_root"):
        p=Path(cfg[key]).resolve(strict=True)
        ensure(p!=mount and mount not in p.parents,"staging escaped onto original ledger volume")
    kit,_=attach_stock_baseline(cfg["kit"])
    confirm_package(cfg)
    observed=physical_device(cfg)
    prof=funded["profile"]
    ensure(funded["head"].tip==scope["h3_tip"] and funded["head"].height==3,"wrong certified floor")

    def window():
        startup_context(cfg,config_pin,confirm_provider(),int(time.time()))

    def witness():
        window()
        verified_h3_renewal(funded["head"],funded["retained"],renewed,
            tip_pin=scope["h3_tip"],retained_pin=cfg["retained_pin"],witness_policy=prof["policy"],
            witness_pin=prof["pin"],backend=backend,now=int(time.time()),stop=scope["stop"])

    def attest():
        row=inspect_h3(str(kit),str(mount),seat,cfg["control"],cfg["readback_plan_pin"])
        ensure(row["tip"]==scope["h3_tip"] and row["chain"]==prof["chain"]
               and row["state"]==funded["head"].state_commitment()
               and row["stored_floor"]==cfg["retained_pin"],"readback does not match certified H3")
        return row

    def fixed_open(approval):
        return FixedStock(kit,mount/"community-00001-live",seat,RUNTIME,cfg["binding"],
                           approval,funded["head"].round_envelope_budget)

    def physical_fence():
        window()
        ensure(physical_device(cfg)==observed,"provider state volume mapping changed")

    def lookup_id():
        window()
        observed_payment=read_observed_payment()
        ensure(set(observed_payment)=={"run","scope","payment_id"}
               and observed_payment["run"]==scope["run"] and observed_payment["scope"]==cfg["scope_pin"]
               and pin(observed_payment["payment_id"]),"missing independently observed Safari payment")
        return observed_payment["payment_id"]

    def auth_barrier():
        window()
        barrier=read_operator_barrier()
        ensure(set(barrier)=={"scope","run","reports"} and barrier["scope"]==cfg["scope_pin"]
               and barrier["run"]==scope["run"] and pin(barrier["reports"]),"unbound RO barrier")
        return barrier["reports"]

    witness()
    with physical_lease(cfg["lock_root"],physical_pin) as held:
        m=MountSession(cfg["node"],mount,observed,physical_pin,identity=lambda:physical_pin,
                       provider_fence=physical_fence,lease=held)
        try:
            m.diagnostic_readonly()
            b=PaymentMount(seat,m,attest,fixed_open,device_pin=physical_pin,approval_pin=cfg["approval_pin"],
                          approved_binding=cfg["binding"],verify_window=window)
            g=Guest(seat,b,scope,cfg["scope_pin"],independent_pin=auth_barrier,
                consume_claim=claim_once,verify_window=window,attach_inputs=dict(check_renewal=witness,
                stock_restore=(roster,{"retained":funded["retained"],"renewed":renewed}),
                funded_wallet=funded["grant_account"],chain=prof["chain"],payment_id_lookup=lookup_id))
            g.serve(Frames(0,1,max_frame=cfg["frame_bytes"],stop=scope["stop"]))
        except BaseException:
            # No force unmount. If normal close could not be established,
            # fence the original drive until independent provider STOP.
            while m.fd is not None and time.time()<scope["stop"]:
                time.sleep(min(.25,max(0,scope["stop"]-time.time())))
            raise


def readonly_with_lease(mount_session, attest, expected, check_window):
    """Read only, close, and return public-safe observations; never unlock."""
    check_window()
    mount_session.diagnostic_readonly()
    try:
        dev=expected["device"]
        ensure(mount_session.observe()=={"device":dev,"mode":"ro"},"not the authenticated original volume")
        row=attest()
        ensure(all(row.get(k)==expected[k] for k in ("seat","tip","chain","state","stored_floor","approval_sha256","binding"))
               and row["height"]==3 and row["authority"] is False and row["mount_read_only"] is True
               and row["pending"]==[] and row["active_round"] is False,
               "wrong original Block 3 return readback")
        check_window()
        ensure(mount_session.observe()=={"device":dev,"mode":"ro"},"original read-only lease changed")
        return {"device":dev,"report":row}
    finally:
        mount_session.close()


def read_original_preflight(config, config_pin, funded, *, authenticated_provider,
                            confirm_provider, confirm_package):
    """Original-guest diagnostic, separate from owner wake and RW activation."""
    from pending_recovery_guest import physical_device, physical_lease
    from pending_kernel_mount import MountSession
    from pending_two_phase import private
    from pinned_stock_bootstrap import attach_stock_baseline
    ensure(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino,
           "reviewed private mount namespace required")
    cfg=loads(canonical(config,max_bytes=MAX_BYTES),max_bytes=MAX_BYTES)
    scope=startup_context(cfg,config_pin,authenticated_provider,int(time.time()))
    mount=private(Path(cfg["mount"]))
    for key in ("kit","control","lock_root","claim_root"):
        p=Path(cfg[key]).resolve(strict=True)
        ensure(p!=mount and mount not in p.parents,"staging escaped onto original ledger volume")
    kit,_=attach_stock_baseline(cfg["kit"])
    confirm_package(cfg)
    observed=physical_device(cfg)
    seat=cfg["seat"]; dev=scope["devices"][seat]
    ensure(funded["head"].height==3 and funded["head"].tip==scope["h3_tip"],"unexpected certified floor")
    def window():
        startup_context(cfg,config_pin,confirm_provider(),int(time.time()))
    def fence():
        window()
        ensure(physical_device(cfg)==observed,"provider state volume mapping changed")
    expected=dict(seat=seat,device=dev,tip=scope["h3_tip"],chain=funded["head"].chain_id,
                  state=funded["head"].state_commitment(),stored_floor=cfg["retained_pin"],
                  approval_sha256=cfg["approval_pin"],binding=cfg["binding"])
    def attest():
        return inspect_h3(str(kit),str(mount),seat,cfg["control"],cfg["readback_plan_pin"])
    with physical_lease(cfg["lock_root"],dev) as held:
        m=MountSession(cfg["node"],mount,observed,dev,identity=lambda:dev,provider_fence=fence,lease=held)
        try:
            return readonly_with_lease(m,attest,expected,window)
        except BaseException:
            while m.fd is not None and time.time()<scope["stop"]:
                time.sleep(min(.25,max(0,scope["stop"]-time.time())))
            raise
