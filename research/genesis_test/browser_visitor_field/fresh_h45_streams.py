"""Private seat streams. No retry, no arbitrary command input or old H4 marker."""
import os,select,subprocess,time,shlex,io,tarfile
from cryptogenesis.codec import canonical
from pending_remote import Frames
from fresh_h45_binding import phase_packet,bind_active
from fresh_h45_active_delivery import claim_channel,active
from fresh_h45_provider import SEATS,digest,verify
from fresh_h45_transport import need,_pinned_ssh,_claim,validate_plan,ready_route,h
from secrets import token_hex

def _deadline(stop):
    # Both clocks independently end the same approved operating window.
    now=time.time()
    need(type(stop) is int and now<stop,"approved provider window has elapsed")
    mono_stop=time.monotonic()+stop-now
    def left():
        remaining=min(stop-time.time(),mono_stop-time.monotonic())
        need(remaining>0,"approved provider window has elapsed")
        return remaining
    return left


def _transfer(fd,data,left):
    os.set_blocking(fd,False)
    pending=memoryview(data)
    while pending:
        _,w,_=select.select([], [fd], [], left())
        need(bool(w),"private provider write not confirmed")
        try:
            n=os.write(fd,pending[:65536])
        except BlockingIOError:
            continue
        need(n>0,"private provider transport ended")
        pending=pending[n:]


def _read_exact(fd,expected,left):
    # Never read ahead into the first native frame.
    os.set_blocking(fd,False)
    buf=bytearray()
    while len(buf)<len(expected):
        r,_,_=select.select([fd], [], [], left())
        need(bool(r),"private provider marker not confirmed")
        try:
            piece=os.read(fd,len(expected)-len(buf))
        except BlockingIOError:
            continue
        need(bool(piece),"private provider transport ended")
        buf.extend(piece)
        need(expected.startswith(buf),"unexpected private provider marker")


def _stopped(process,left):
    # Successful guest Close and zero SSH exit are needed independently.
    try:
        result=process.wait(timeout=left())
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("private provider channel exit unconfirmed") from exc
    need(result==0,"private provider channel exit unconfirmed")


def _abort(process):
    # Close local transports only. The independent provider STOP, not a
    # forced remote unmount or a second send, resolves ambiguity.
    for stream in (process.stdin,process.stdout):
        if stream is not None:
            stream.close()
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1)


ROOT_PROGRAM=r'''
import hashlib,json,os,re,stat,sys,time
boot,run,scope,seat,decision,bar,marker,stop=sys.argv[1:]
def need(ok):
    if not ok: raise ValueError("protected H45 phase marker refused")
def pin(value):
    return type(value) is str and bool(re.fullmatch("[a-f0-9]{64}",value))
def sha(data):return hashlib.sha256(data).hexdigest()
def canon(doc):return json.dumps(doc,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def parse(raw):
    def pairs(items):
        d=dict(items)
        need(len(d)==len(items))
        return d
    d=json.loads(raw,object_pairs_hook=pairs)
    need(raw==canon(d))
    return d
def read_at(fd,name,limit):
    f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(f,"rb") as r:
        q=os.fstat(r.fileno())
        need(stat.S_ISREG(q.st_mode) and q.st_uid==0 and stat.S_IMODE(q.st_mode)==0o600 and 0<q.st_size<=limit)
        data=r.read(limit+1)
        tail=os.fstat(r.fileno())
        need(len(data)==q.st_size and (q.st_ino,q.st_size,q.st_mtime_ns)==(tail.st_ino,tail.st_size,tail.st_mtime_ns))
        return data
def private(fd):
    q=os.fstat(fd)
    need(q.st_uid==0 and stat.S_ISDIR(q.st_mode) and stat.S_IMODE(q.st_mode)==0o700)
    return q
stop=int(stop)
need(os.geteuid()==0 and time.time()<stop and all(pin(x) for x in (boot,run,scope,decision,bar,marker))
     and seat in ("seat-a","seat-b","seat-c","seat-d"))
raw=sys.stdin.buffer.read(4097)
need(0<len(raw)<=4096 and sha(raw)==marker)
doc=parse(raw)
need(set(doc)=={"run","scope","seat","height","record"} and doc["run"]==run and doc["scope"]==scope
     and doc["seat"]==seat and type(doc["height"]) is int and doc["height"] in (4,5))
height=doc["height"]
record=doc["record"]
need(set(record)==({"parent","txid","grant_id"} if height==4 else {"parent","txid"})
     and pin(record["txid"]) and (height==5 or pin(record["grant_id"]))
     and re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}",record["parent"]))
flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
base=os.open("/run/sovereign-h4",flags)
try:
    born=private(base)
    cfg=read_at(base,"bootstrap.json",65536)
    need(sha(cfg)==boot)
    guest=parse(cfg)["guest_config"]
    need(guest["scope_pin"]==scope and guest["seat"]==seat and guest["scope"]["run"]==run
         and guest["scope"]["decision"]==decision and guest["not_before"]<=time.time()<guest["scope"]["stop"]==stop)
    operator=os.open("operator",flags,dir_fd=base)
    try:
        private(operator)
        need(sha(read_at(operator,"operator-barrier.json",4096))==bar)
        original=os.stat("/run/sovereign-h4",follow_symlinks=False)
        need((original.st_dev,original.st_ino)==(born.st_dev,born.st_ino) and time.time()<stop)
        n="observed-"+str(height)+".json"
        if height==4:
            need(record["parent"]==guest["scope"]["h3_tip"])
        else:
            prior=parse(read_at(operator,"observed-4.json",4096))
            need(all(prior[k]==doc[k] for k in ("seat","run","scope")) and prior["height"]==4
                 and prior["record"]["txid"]!=record["txid"] and record["parent"]!=guest["scope"]["h3_tip"])
        mode=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC
        fd=os.open(n,mode,0o600,dir_fd=operator)
        with os.fdopen(fd,"wb") as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
        os.fsync(operator)
        need(time.time()<stop and read_at(operator,n,4096)==raw)
        print("H45 OBSERVATION STAGED "+marker,flush=True)
    finally:
        os.close(operator)
finally:
    os.close(base)
'''


class SeatStream:
    def __init__(self,directory,**inputs):
        gate=inputs["gate"]
        self.directory,self.gate=directory,gate
        self.seat,self.plan=gate["seat"],gate["plan"]
        self.observe=inputs["observed"]
        self.authority=inputs["approved_pin"]
        self.rows=inputs["rows"]
        self.stop=self.plan["stop"]["at"]
        self.left=_deadline(self.stop)
        argv,data=claim_channel(directory,**inputs)
        with tarfile.open(fileobj=io.BytesIO(data),mode="r:") as archive:
            self.boot=h(archive.extractfile("bootstrap.json").read())
        self.barrier=inputs["expected_barrier"]
        from payment_boot_delivery import decode
        with tarfile.open(fileobj=io.BytesIO(data),mode="r:") as archive:
            self.scope=decode(archive.extractfile("bootstrap.json").read())["guest_config"]["scope"]
        self.sp=digest(self.scope)
        _,cfg=active(data,h(data),self.boot,self.plan["run"],self.seat,self.authority,self.sp,self.barrier)
        self.next=4
        from fresh_h45_instance_connect import refresh
        refresh(gate["transport"],self.plan,self.seat)
        self.left()
        p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                           bufsize=0,start_new_session=True)
        self.process=p
        try:
            _transfer(p.stdin.fileno(),data,self.left)
            _read_exact(p.stdout.fileno(),b"H45 INPUTS STAGED "+h(data).encode()+b"\n",self.left)
            self.frames=Frames(p.stdout.fileno(),p.stdin.fileno(),
                               max_frame=cfg["guest_config"]["frame_bytes"],stop=self.stop)
        except BaseException:
            _abort(p)
            raise

    def disconnect(self):
        p=self.process
        self.process=None
        try:
            p.stdin.close()
            _stopped(p,self.left)
        finally:
            _abort(p)

    def mark(self,height,record):
        need(self.next==height and self.process.poll() is None,"inactive phase")
        self.next=None
        packet=phase_packet(self.scope,self.seat,height,record)
        token=token_hex(32)
        start=int(time.time())
        who,obs,route,gateway,intent=self.observe(token)
        now=int(time.time())
        g=self.gate
        t=g["transport"]
        validate_plan(self.plan,g["decision"],g["decision_sha"],t,g["known_hosts"],now)
        need(who["Account"]==t["account"] and digest({"operator":who["Arn"]})==t["operator"],
             "operator changed")
        verify(self.plan,obs,token,"gateway-ready",start,now)
        ready_route(self.plan,route,gateway,token,start,now)
        live,barrier=bind_active(self.plan,intent,self.authority,self.rows,now)
        need(live==self.scope and h(canonical(barrier)+b"\n")==self.barrier,"changed authority")
        raw=canonical(packet)+b"\n"
        pin=h(raw)
        cmd=shlex.join(["sudo","-n","--","/usr/bin/python3","-ISB","-c",ROOT_PROGRAM,
                        self.boot,self.plan["run"],self.sp,self.seat,self.authority,self.barrier,
                        pin,str(self.stop)])
        argv=_pinned_ssh(t,self.plan,self.seat,cmd,now)
        _claim(self.directory,dict(plan=self.plan,seat=self.seat,decision_sha=self.authority),
               "fresh-marker-"+str(height),pin)
        from fresh_h45_instance_connect import refresh
        refresh(t,self.plan,self.seat)
        self.left()
        p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                           bufsize=0,start_new_session=True)
        try:
            _transfer(p.stdin.fileno(),raw,self.left)
            p.stdin.close()
            _read_exact(p.stdout.fileno(),b"H45 OBSERVATION STAGED "+pin.encode()+b"\n",self.left)
            _stopped(p,self.left)
            need(os.read(p.stdout.fileno(),1)==b"","trailing confirmation")
        finally:
            _abort(p)
        self.next=5 if height==4 else None
        return digest(dict(run=self.plan["run"],height=height,seat=self.seat,record=record))


def stage_phase(streams,run,height,record,stop):
    need(set(streams)==set(SEATS) and all(s.plan["run"]==run and s.stop==stop
         and s.seat==n and s.next==height for n,s in streams.items()),"incomplete phase")
    return {seat:streams[seat].mark(height,record) for seat in SEATS}


class PrivateCohort:
    """Open the approved four channels exactly once, after the local H3 renewal."""
    def __init__(self,plan,decision,approved_pin,rows,window):
        self.plan,self.decision,self.approved_pin,self.rows=plan,decision,approved_pin,rows
        self.window=window
        self.channels={s:self.Lazy(self,s) for s in SEATS}
        self.streams={}
        self.opened=self.closed=False
        self.remote=None

    class Lazy:
        def __init__(self,parent,n):
            self.parent,self.n=parent,n

        def peer(self):
            p=self.parent
            need(not p.closed and p.remote is not None,"renewal required")
            return p.remote.channels[self.n]

        def preflight(self,remaining):
            return self.peer().preflight(remaining)

        def call(self,op,*args,remaining):
            return self.peer().call(op,*args,remaining=remaining)

    def connect(self,directory,inputs,renewed):
        from payment_provider_stdio import RemoteCohort
        need(not self.opened and not self.closed and set(inputs)==set(SEATS),"already consumed")
        self.opened=True
        self.window()
        scope,barrier=bind_active(self.plan,self.decision,self.approved_pin,self.rows,int(time.time()))
        try:
            for seat in SEATS:
                kw=inputs[seat]
                need(kw["gate"]["seat"]==seat and kw["gate"]["plan"]==self.plan
                     and kw["rows"]==self.rows and kw["approved_pin"]==self.approved_pin
                     and kw["expected_barrier"]==h(canonical(barrier)+b"\n"),"unbound seat")
                self.window()
                stream=SeatStream(directory,renewed=renewed,**kw)
                self.streams[seat]=stream
                need(stream.scope==scope,"scope drift")
            def check(doc):
                self.window()
                need(doc==dict(scope=digest(scope),seats=self.rows),"second readback differs")
                return barrier["reports"]
            streams={s:(v.frames,v.disconnect) for s,v in self.streams.items()}
            self.remote=RemoteCohort(streams,scope,digest(scope),check,self.window)
            self.window()
        except BaseException:
            self.close()
            raise

    def stage_phase(self,run,height,record,stop):
        need(not self.closed and self.remote is not None and self.remote.started,"inactive cohort")
        return stage_phase(self.streams,run,height,record,stop)

    def close(self):
        if self.closed:return
        self.closed=True
        if self.remote is not None:
            self.remote.close()
        else:
            for stream in self.streams.values():
                _abort(stream.process)
