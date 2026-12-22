"""Pending-only control over four already authenticated persistent stdio channels.

No admission, remote shell startup, cloud integration or command discovery.
The caller supplies the original measured stock driver and separately pinned
scope/report authorization from the existing controller trust boundary.
"""
from dataclasses import dataclass
from pathlib import Path
import json,os,re,select,stat,struct,time
from pending_two_phase import H,SEATS,pin,private
from pending_kernel_mount import need,Hold

CONTROL=("report","prepare","attach","restore","measure","poll","accept","close")
STOCK=("restore","measure","poll","accept")
ARGS={"restore":2,"measure":0,"poll":1,"accept":2}

def _canonical(d):
    return json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def _unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"duplicate-control-field")
        d[k]=v
    return d

class Frames:
    """Length-framed, sequenced stdio with deadline and no blind retry."""
    def __init__(self,r,w,*,max_frame,stop):
        need(type(max_frame) is int and 1<=max_frame<=0xffffffff and type(stop) is int,
             "bad-frame-bound-or-expiry")
        self.r,self.w,self.cap,self.stop=r,w,max_frame,stop
        self.mono=time.monotonic()+stop-time.time()
        os.set_blocking(r,False);os.set_blocking(w,False)
    def _wait(self,writing):
        remaining=min(self.stop-time.time(),self.mono-time.monotonic())
        need(remaining>0,"control-deadline-elapsed")
        a,b,_=select.select([] if writing else [self.r],[self.w] if writing else [],[],remaining)
        need(bool(a or b),"control-deadline-elapsed")
    def _read(self,n):
        buf=bytearray()
        while len(buf)<n:
            self._wait(False)
            try: p=os.read(self.r,n-len(buf))
            except BlockingIOError: continue
            need(bool(p),"control-transport-ended")
            buf.extend(p)
        return bytes(buf)
    def read(self):
        n=struct.unpack("!I",self._read(4))[0]
        need(0<n<=self.cap,"oversize-control-frame")
        p=self._read(n)
        try:
            d=json.loads(p,object_pairs_hook=_unique)
            need(type(d) is dict and p==_canonical(d),"control-frame-not-canonical")
            return d
        except (ValueError,RecursionError):
            raise Hold("malformed-control-frame") from None
    def send(self,d):
        p=_canonical(d)
        need(0<len(p)<=self.cap,"oversize-control-frame")
        pending=memoryview(struct.pack("!I",len(p))+p)
        while pending:
            self._wait(True)
            try: n=os.write(self.w,pending)
            except BlockingIOError: continue
            need(n>0,"control-transport-ended")
            pending=pending[n:]

def read_operator_pin(pin_dir,scope_pin,run):
    """Read one independently delivered scoped appointment from trusted private transport.

    The SSH RPC channel cannot write this directory. Its producer is the
    pre-qualified operator delivery component, not the stdin parser here.
    """
    d=private(Path(pin_dir))
    fd=os.open(d/"pending-operator-barrier.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_uid==os.geteuid() and stat.S_IMODE(a.st_mode)==0o600
             and 1<=a.st_size<=1024,"unsafe-operator-pin")
        b=os.read(fd,1025)
        z=os.fstat(fd)
        after=(d/"pending-operator-barrier.json").lstat()
        need(len(b)==a.st_size and (a.st_dev,a.st_ino,a.st_mtime_ns,a.st_size)
             ==(z.st_dev,z.st_ino,z.st_mtime_ns,z.st_size)
             ==(after.st_dev,after.st_ino,after.st_mtime_ns,after.st_size),"operator-pin-file-changed")
    finally:
        os.close(fd)
    x=json.loads(b,object_pairs_hook=_unique)
    need(type(x) is dict and b==_canonical(x)+b"\n" and set(x)=={"scope","run","reports"}
         and x["scope"]==scope_pin and x["run"]==run and pin(x["reports"]),"operator-pin-wrong-scope")
    return x["reports"]

def _claim(root,name,body):
    """The claim remains on ambiguous failure; never unlink to recover."""
    d=private(Path(root))
    fd=os.open(d/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(_canonical(body)+b"\n")
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(d,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

class Guest:
    def __init__(self,bridge,scope,scope_pin,claim_root,authenticated_pin,window):
        need(bridge.name in SEATS and H(scope)==scope_pin==bridge.scope_pin and pin(scope["run"]),
             "guest-scope-not-authenticated")
        self.b,self.scope,self.sp=bridge,scope,scope_pin
        self.claim_root,self.auth_pin,self.window=claim_root,authenticated_pin,window
        self.state="ro"
        self.seq=0
        self.interrupted=False
        self.prepared=None
    def request(self,d):
        self.window()
        need(not self.interrupted and set(d)=={"scope","run","seat","seq","op","args"}
             and d["scope"]==self.sp and d["run"]==self.scope["run"] and d["seat"]==self.b.name
             and type(d["seq"]) is int and d["seq"]==self.seq+1 and d["op"] in CONTROL
             and type(d["args"]) is list,"invalid-pending-control-request")
        self.seq=d["seq"]
        op,args=d["op"],d["args"]
        if op=="close":
            need(not args,"invalid-close")
            self.state="closing"
            self.b.close();self.state="closed"
            return {"closed":True}
        if op=="report":
            need(self.state in {"ro","prepared"} and not args,"not-readonly-report-state")
            return self.b.ro_report()
        if op=="prepare":
            need(self.state=="ro" and len(args)==2,"invalid-prepare-state")
            doc,wanted=args
            need(pin(wanted) and H(doc)==wanted and self.auth_pin()==wanted
                 and set(doc)=={"scope","seats"} and doc["scope"]==self.sp
                 and set(doc["seats"])==set(SEATS)
                 and doc["seats"][self.b.name]==self.b.ro_report(),"independent-four-report-preparation-failed")
            self.prepared=(doc,wanted)
            self.state="prepared"
            return {"prepared":wanted}
        if op=="attach":
            need(self.state=="prepared" and not args and self.prepared is not None,"invalid-attach-state")
            doc,wanted=self.prepared
            need(self.auth_pin()==wanted and H(doc)==wanted,"independent-barrier-changed")
            # Permanent guest-side fence precedes RW. Never run again if a
            # second process sees this claim, even after timeout or error.
            _claim(self.claim_root,"pending-guest-"+self.scope["run"]+".json",
                   {"scope":self.sp,"seat":self.b.name,"reports":wanted})
            self.state="claimed"
            self.b.open_from_barrier(doc,wanted,self.scope,self.window)
            self.state="attached"
            return {"attached":True}
        need(op in STOCK and len(args)==ARGS[op] and self.state in {"attached","restored"},
             "stock-operation-before-authenticated-attach")
        need((op=="restore" and self.state=="attached") or (op!="restore" and self.state=="restored"),
             "stock-restore-required-exactly-once")
        result=self.b.call(op,*args)
        if op=="restore":self.state="restored"
        return result
    def serve(self,frames):
        try:
            while self.state!="closed":
                d=frames.read()
                try: value=self.request(d)
                except Exception:
                    self.interrupted=True
                    frames.send({"seq":self.seq,"mode":"hold"})
                    raise
                frames.send({"seq":self.seq,"mode":"ok","value":value})
        finally:
            if self.state not in {"closed","closing"}:self.b.close()

@dataclass(frozen=True)
class RemoteLeaseIdentity:
    device:str

class RemoteSeat:
    """The Cohort-compatible peer; its physical lease is held by the remote guest."""
    def __init__(self,n,scope,scope_pin,channel,transport_close):
        need(n in SEATS and H(scope)==scope_pin,"bad-remote-scope")
        self.name,self.scope,self.sp,self.channel=n,scope,scope_pin,channel
        self.lease=RemoteLeaseIdentity(scope["devices"][n])
        self.transport_close=transport_close
        self.seq=0
        self.broken=False
        self.barrier=None
        self.closed=False
    def _call(self,op,*args):
        need(not self.broken and not self.closed and op in CONTROL,"pending-channel-not-available")
        self.seq+=1
        try:
            self.channel.send({"scope":self.sp,"run":self.scope["run"],"seat":self.name,
                               "seq":self.seq,"op":op,"args":list(args)})
            d=self.channel.read()
            need(set(d)=={"seq","mode","value"} and d["mode"]=="ok" and d["seq"]==self.seq,
                 "ambiguous-pending-channel-outcome")
            return d["value"]
        except BaseException:
            self.broken=True
            raise
    def attest_now(self):
        row=self._call("report")
        need(row["device"]==self.lease.device and row["report"]["seat"]==self.name,"remote-seat-changed")
        return row
    def prepare(self,documents,wanted):
        need(self.barrier is None and self._call("prepare",documents,wanted)=={"prepared":wanted},
             "remote-prepare-not-confirmed")
        self.barrier=(documents,wanted)
    def attach(self,expected,grant):
        grant()
        need(self.barrier is not None and self.barrier[0]["seats"][self.name]==expected,
             "remote-four-seat-barrier-not-prepared")
        need(self._call("attach")=={"attached":True},"remote-attach-not-confirmed")
    def request(self,op,*args):
        need(op in STOCK,"remote-operation-not-allowed")
        return self._call(op,*args)
    def close(self):
        if self.closed:return
        try:
            if not self.broken:
                need(self._call("close")=={"closed":True},"remote-normal-cleanup-unconfirmed")
        finally:
            self.closed=True
            self.transport_close()

def execute(cohort,roster,independent_commitment,witness):
    """Pin the exact current four reports, PREPARE all, then one claimed attach.

    The cohort pre-validates the retained and fresh same-floor witnesses. The
    authentic report-commitment callback must publish to all guest trust
    channels and return the independently authenticated digest; never derive
    authorization from a guest error, report alone or transport PID.
    """
    # Cohort.attach_all re-reads current reports after PREPARE; a PREPARED
    # report is still RO and no signer has been loaded at that time.
    try:
        document=cohort.current_reports()
        wanted=independent_commitment(document)
        need(pin(wanted) and H(document)==wanted,"four-current-report-pin-not-verified")
        for n in SEATS:cohort.seats[n].prepare(document,wanted)
        cohort.attach_all(roster,wanted)
        return cohort.finish(witness)
    finally:
        cohort.close()

def serve_authenticated_stdio(bridge,scope,scope_pin,claim_root,operator_pin_dir,
                              control_frame_bytes,check_window):
    """Fixed guest entry point for the separately authorized RO bootstrap.

    Do not invoke it from a general command hub. The bootstrap supplies the
    initial, exclusively fenced original MountSession in RO and the
    #312 pending-only bridge over the unchanged fixed #304 stock opener.
    """
    # Two unrelated inputs: kernel/provider lease retained by bridge; exact
    # scope/report pin delivered through checked operator path.
    g=Guest(bridge,scope,scope_pin,claim_root,
            lambda:read_operator_pin(operator_pin_dir,scope_pin,scope["run"]),check_window)
    g.serve(Frames(0,1,max_frame=control_frame_bytes,stop=scope["stop"]))
