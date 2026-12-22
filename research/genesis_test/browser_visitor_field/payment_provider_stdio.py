"""Authenticated stdio binding for the private H3 payment path.

The caller supplies existing provider-authenticated channels, private operator
pins staged independently from stdio, original device leases and STOP readback.
There is no SSH command runner, startup, gateway activation, or authority here.
"""
import re
import time
from hashlib import sha256
from cryptogenesis.codec import canonical, loads
from guarded_h2_round import SEATS, ensure, GuardedChannelHalt
from payment_seat_mount import OPS

CONTROL={"report","prepare","attach","close",*OPS}
CAP=3<<20


def digest(item):
    return sha256(canonical(item,max_bytes=CAP)).hexdigest()


def pin(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}",value) is not None


def checked_scope(scope, want):
    ensure(set(scope)=={"run","stop","devices","h3_tip","decision"}
           and pin(scope["run"]) and pin(scope["decision"]) and type(scope["stop"]) is int
           and set(scope["devices"])==set(SEATS) and len(set(scope["devices"].values()))==4
           and all(pin(x) for x in scope["devices"].values()) and digest(scope)==want,
           "unverified H3 operator scope")
    return loads(canonical(scope,max_bytes=CAP),max_bytes=CAP)


class Guest:
    def __init__(self, seat, boundary, scope, scope_pin, *, independent_pin,
                 consume_claim, attach_inputs, verify_window):
        self.seat,self.boundary=seat,boundary
        self.scope,self.scope_pin=checked_scope(scope,scope_pin),scope_pin
        ensure(seat in SEATS and boundary.device==scope["devices"][seat],"wrong physical seat")
        self.auth,self.claim,self.inputs,self.window=independent_pin,consume_claim,attach_inputs,verify_window
        self.state,self.seq="ro",0
        self.current=None

    def report(self):
        row=self.boundary.observe()
        ensure(row["tip"]==self.scope["h3_tip"],"wrong retained H3 tip")
        return {"device":self.boundary.device,"report":row}

    def request(self,d):
        self.window()
        ensure(set(d)=={"scope","run","seat","seq","op","args"} and d["scope"]==self.scope_pin
               and d["run"]==self.scope["run"] and d["seat"]==self.seat
               and type(d["seq"]) is int and d["seq"]==self.seq+1
               and d["op"] in CONTROL and type(d["args"]) is list,"out-of-scope control frame")
        self.seq=d["seq"]
        op,args=d["op"],d["args"]
        if op=="close":
            ensure(not args and self.state!="closed","invalid close")
            self.state="closing"
            self.boundary.close()
            self.state="closed"
            return {"closed":True}
        if op=="report":
            ensure(self.state in {"ro","prepared"} and not args,"report requires read-only mount")
            return self.report()
        if op=="prepare":
            ensure(self.state=="ro" and len(args)==2,"second or malformed prepare")
            doc,want=args
            ensure(set(doc)=={"scope","seats"} and doc["scope"]==self.scope_pin and set(doc["seats"])==set(SEATS)
                   and pin(want) and digest(doc)==want==self.auth()
                   and all(doc["seats"][n]["device"]==self.scope["devices"][n]
                           and doc["seats"][n]["report"]["seat"]==n
                           and doc["seats"][n]["report"]["tip"]==self.scope["h3_tip"] for n in SEATS)
                   and doc["seats"][self.seat]==self.report(),"independent four-seat RO barrier differs")
            self.current=(doc["seats"][self.seat]["report"],want)
            self.state="prepared"
            return {"prepared":want}
        if op=="attach":
            ensure(self.state=="prepared" and not args,"attach requires the complete RO barrier")
            report,want=self.current
            ensure(want==self.auth(),"independent pin changed before attach")
            self.state="claimed"
            def claim(cohort,seat,row_pin):
                self.window()
                ensure(cohort==want==self.auth() and seat==self.seat and row_pin==digest(report),
                       "changed cohort commitment")
                self.claim(self.scope["run"],seat,cohort,row_pin)
            self.boundary.attach(report=report,cohort_pin=want,consume_barrier=claim,**self.inputs)
            self.state="attached"
            return {"attached":True}
        ensure(op in OPS and self.state=="attached","stock request before one-time attachment")
        return self.boundary.call(op,*args,remaining=self.scope["stop"]-time.time())

    def serve(self,frames):
        try:
            while self.state!="closed":
                request=frames.read()
                try:
                    value=self.request(request)
                except Exception:
                    frames.send({"seq":self.seq,"mode":"hold"})
                    raise
                frames.send({"seq":self.seq,"mode":"ok","value":value})
        finally:
            if self.state not in {"closing","closed"}:
                self.boundary.close()


class RemoteCohort:
    """Present GuardedRound channels over four already authenticated streams."""
    def __init__(self, streams, scope, scope_pin, bind_independent_pin, verify_window):
        self.scope,self.sp=checked_scope(scope,scope_pin),scope_pin
        ensure(set(streams)==set(SEATS),"expected four authenticated streams")
        self.window,self.pin=verify_window,bind_independent_pin
        self.rows={}
        self.started=False
        self.channels={n:self.Peer(self,n,*streams[n]) for n in SEATS}

    class Peer:
        def __init__(self,group,seat,frames,disconnect):
            self.g,self.seat,self.frames,self.disconnect=group,seat,frames,disconnect
            self.seq=0
            self.broken=self.restored=self.closed=False

        def rpc(self,op,*args):
            self.g.window()
            ensure(not self.broken and not self.closed,"remote outcome must be reconciled")
            self.seq+=1
            try:
                self.frames.send(dict(scope=self.g.sp,run=self.g.scope["run"],seat=self.seat,
                                      seq=self.seq,op=op,args=list(args)))
                result=self.frames.read()
                ensure(set(result)=={"seq","mode","value"} and result["seq"]==self.seq
                       and result["mode"]=="ok","remote operation not confirmed")
                return result["value"]
            except BaseException:
                self.broken=True
                raise GuardedChannelHalt("remote-outcome-unconfirmed") from None

        def preflight(self,remaining):
            ensure(remaining>0 and not self.g.started and self.seat not in self.g.rows,"preflight not available")
            row=self.rpc("report")
            ensure(set(row)=={"device","report"} and row["device"]==self.g.scope["devices"][self.seat]
                   and row["report"]["seat"]==self.seat and row["report"]["tip"]==self.g.scope["h3_tip"]
                   and row["report"]["mount_read_only"] is True,"remote RO identity changed")
            self.g.rows[self.seat]=row
            return dict(row["report"],local_fence_verified=True)

        def call(self,op,*args,remaining):
            ensure(op in OPS and remaining>0,"fixed channel bounds")
            if op=="restore":
                ensure(not self.restored,"restore already attempted")
                if not self.g.started:
                    self.g.attach_all()
                self.restored=True
            ensure(self.restored,"restore required")
            return self.rpc(op,*args)

        def close(self):
            if self.closed:return
            try:
                if not self.broken:
                    ensure(self.rpc("close")=={"closed":True},"remote close unconfirmed")
            finally:
                self.closed=True
                self.disconnect()

    def attach_all(self):
        ensure(not self.started and set(self.rows)==set(SEATS),"four validated readbacks required")
        self.started=True
        doc=dict(scope=self.sp,seats=self.rows)
        expected=digest(doc)
        ensure(self.pin(doc)==expected,"separately staged operator barrier missing")
        for n in SEATS:
            ensure(self.channels[n].rpc("prepare",doc,expected)=={"prepared":expected},"remote barrier not prepared")
        for n in SEATS:
            ensure(self.channels[n].rpc("attach")=={"attached":True},"remote seat not attached")

    def close(self):
        errors=[]
        for peer in self.channels.values():
            try: peer.close()
            except Exception as exc: errors.append(exc)
        if errors:
            raise RuntimeError("one or more remote closes were not confirmed") from errors[0]
