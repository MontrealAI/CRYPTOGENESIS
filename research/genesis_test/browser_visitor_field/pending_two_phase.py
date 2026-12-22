"""Two-phase pending-only reference wrapper; no network/device/mount command runner."""
import fcntl,os,re,stat,time
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from cryptogenesis import history,wallet,submission
from cryptogenesis.codec import canonical,loads
from qualification.live_admission import LiveRoutes
from qualification.unified_network import verify_certified

SEATS=("seat-a","seat-b","seat-c","seat-d")
RT="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
PROGRESS_FIELDS={"anchor","timeout","announcement","prevote","prior","decision","messages"}
def H(v): return sha256(canonical(v)).hexdigest()
def pin(v): return type(v) is str and re.fullmatch("[a-f0-9]{64}",v) is not None
def need(v,b="invalid-pending-only-boundary"):
    if not v: raise ValueError("HOLD: "+b)
def private(p):
    need(p.is_absolute() and p.resolve()==p)
    s=p.stat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700)
    return p

class DeviceLease:
    """Reference lock; the external integration must enforce the same device fence."""
    def __init__(self,lock_root,device,observe):
        need(pin(device));self.device=device;self.observe=observe
        root=private(Path(lock_root))
        self.path=root/(device+".lock")
        self.fd=os.open(self.path,os.O_RDWR|os.O_CREAT|os.O_NONBLOCK|os.O_NOFOLLOW,0o600)
        try:
            st=os.fstat(self.fd)
            need(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o600)
            self.inode=(st.st_dev,st.st_ino)
            fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.readonly()
        except BaseException:
            self.close();raise
    def check(self,mode):
        st=self.path.lstat()
        need(self.fd is not None and self.inode==(st.st_dev,st.st_ino) and stat.S_ISREG(st.st_mode)
             and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o600,"device-lease-changed")
        need(self.observe()=={"device":self.device,"mode":mode},"device-or-mount-mode-changed")
    def readonly(self): self.check("ro")
    def writable(self): self.check("rw")
    def close(self):
        if self.fd is not None:
            fd,self.fd=self.fd,None
            os.close(fd)

class PendingSeat:
    """A sole fixed-operation stock channel, startable only after current recheck."""
    def __init__(self,name,lock_root,device,observe,attest,transition_and_open):
        need(name in SEATS)
        self.name=name
        self.lease=DeviceLease(lock_root,device,observe)
        self.attest=attest
        self.transition_and_open=transition_and_open
        self._io=None
        self.started=False
    def attest_now(self):
        self.lease.readonly()
        row=loads(canonical(self.attest()))
        self.lease.readonly()
        return {"device":self.lease.device,"report":row}
    def attach(self,expected,grant):
        need(not self.started,"pending-channel-already-used")
        grant()
        need(self.attest_now()==expected,"original-device-or-journal-changed")
        grant()
        self.started=True
        # The integration owns remount/open and must not release the fence.
        # No operation on stock stdin is sent by this method.
        self._io=self.transition_and_open()
        self.lease.writable()
    def request(self,op,*args):
        need(op in ("restore","measure","poll","accept"),"operation-outside-pending-recovery")
        need(self.started and self._io is not None)
        self.lease.writable()
        return self._io.call(op,*args)
    def close(self):
        try:
            if self._io is not None:
                io,self._io=self._io,None
                io.close()
        finally: self.lease.close()

class Cohort:
    def __init__(self,root,scope,scope_pin,head,prev_seal,history_policy,witness_pin,retained,renewed,backend,seats):
        need(set(scope)=={"run","runtime","id","h2_tip","devices","bindings","stop","retained","renewed"}
             and H(scope)==scope_pin and scope["runtime"]==RT and pin(scope["run"]) and pin(scope["id"])
             and scope["h2_tip"]==head.tip and head.height==2 and type(scope["stop"]) is int
             and set(seats)==set(scope["devices"])==set(scope["bindings"])==set(SEATS)
             and all(pin(x) for x in [*scope["devices"].values(),*scope["bindings"].values()])
             and len(set(scope["devices"].values()))==len(set(scope["bindings"].values()))==4,
             "scope-or-original-four-bindings-not-qualified")
        need(all(seats[n].name==n and seats[n].lease.device==scope["devices"][n] for n in SEATS))
        need(H(retained)==scope["retained"] and H(renewed)==scope["renewed"]
             and len(retained["approvals"])==len(renewed["approvals"])==2
             and history_policy["witness_threshold"]==2 and len(history_policy["witnesses"])==3)
        history.require_dual_family_witnesses(history_policy)
        prev,_=history.authenticate(history_policy,witness_pin,retained,at_unix=retained["statement"]["issued_at"],
                                    minimum_height=2,backend=backend)
        current,keys=history.authenticate(history_policy,witness_pin,renewed,at_unix=int(time.time()),
                                         minimum_height=2,previous=prev,backend=backend)
        for a in (prev,current):
            need(a["height"]==2 and a["block_id"]==head.tip and a["state_root"]==head.state_commitment())
        need(current["issued_at"]>prev["issued_at"] and renewed["statement"]["valid_until"]>scope["stop"])
        history._observes_history(keys,prev,current)(head,prev_seal["native_block"])
        self.root=private(Path(root)); self.scope=loads(canonical(scope)); self.scope_pin=scope_pin
        self.head,self.policy,self.wpin,self.retained,self.renewed,self.anchor,self.keys,self.backend=(
           head,history_policy,witness_pin,retained,renewed,current,keys,backend)
        self.seats=seats
        self._mono=time.monotonic()+scope["stop"]-time.time()
        self.transitioned=False
        self.restored=False
        self._live()
    def _live(self):
        need(time.time()<self.scope["stop"]<self.renewed["statement"]["valid_until"] and time.monotonic()<self._mono,
             "pending-recovery-window-ended")
    def current_reports(self):
        self._live()
        rows={n:self.seats[n].attest_now() for n in SEATS}
        for n,wrapper in rows.items():
            e=wrapper["report"]
            need(set(e)=={"schema","seat","id","parent","binding","queue","journal","commitment","resubmit_authorized"}
                 and e["schema"]=="community-00001-pending-round-preflight/1" and e["seat"]==n
                 and e["id"]==self.scope["id"] and e["parent"]==self.head.tip
                 and wrapper["device"]==self.scope["devices"][n] and e["binding"]==self.scope["bindings"][n]
                 and e["queue"]=="one-exact-id" and e["journal"]=="existing-bound-predecision"
                 and pin(e["commitment"]) and e["resubmit_authorized"] is False,"unqualified-four-seat-attestation")
        return {"scope":self.scope_pin,"seats":rows}
    def attach_all(self,roster,independent_reports_pin):
        need(not self.transitioned and pin(independent_reports_pin))
        self._live()
        report=self.current_reports()
        need(H(report)==independent_reports_pin,"four-current-report-barrier-not-authenticated")
        # This fence precedes any writable transition. Its ambiguous outcome
        # may not be reopened even if no RPC was subsequently observed.
        wallet.write_json(self.root/"pending-attach-claimed.json",{"scope":self.scope_pin,"reports":independent_reports_pin})
        self.transitioned=True
        try:
            for n in SEATS:
                self.seats[n].attach(report["seats"][n],self._live)
            for n in SEATS:
                self._live()
                measured=self.seats[n].request("restore",roster,{"retained":self.retained,"renewed":self.renewed})
                need(measured["seat"]==n and measured["runtime"]==RT
                     and measured["identity"]==H(roster[n])
                     and measured["profile"]==H(dict(genesis=self.head.genesis,chain=self.head.chain_id,policy=self.policy,pin=self.wpin))
                     and measured["height"]==2 and measured["tip"]==self.head.tip
                     and measured["state"]==self.head.state_commitment()
                     and measured["pending"]==[self.scope["id"]],"reattached-pending-identity-disagrees")
            self.restored=True
        except BaseException:
            self.close();raise
    def finish(self,witness):
        """Relay progress, then retain only authenticated H3 and four checked receipts."""
        need(self.transitioned and self.restored)
        wallet.write_json(self.root/"pending-finish-claimed.json",{"scope":self.scope_pin,"id":self.scope["id"]})
        frames={}
        seal=None
        tag=canonical(LiveRoutes(self.head,governed=True).anchor)
        while seal is None:
            for n in SEATS:
                for f in [v for k,v in frames.items() if k!=n] or [[]]:
                    self._live()
                    reply=self.seats[n].request("poll",f)
                    # The underlying authenticated client must enforce the
                    # exact #304 outer boundary. This independently verifies
                    # the unmodified inner native codec and H2 route.
                    frame=loads(reply["frame"].encode("ascii"),max_bytes=self.head.round_envelope_budget)
                    need(set(frame)==PROGRESS_FIELDS and canonical(frame["anchor"])==tag
                         and type(frame["messages"]) is list and len(frame["messages"])<=6)
                    frames[n]=frame
                    if reply.get("seal") is not None:
                        seal=reply["seal"];break
                if seal is not None: break
            if seal is None: time.sleep(.02)
        b=seal["native_block"]; txs=b["body"]["transactions"]
        need(len(txs)==1 and submission.transaction_id(txs[0])==self.scope["id"]
             and len(b["certificate"])==3 and set(b["certificate"])<=set(SEATS))
        next_=verify_certified(self.head,seal,witness_keys=self.keys)
        need(next_.height==3 and b["body"]["parent_hash"]==self.head.tip)
        # Persist verified native evidence before a witness request can fail.
        # Never infer acceptance by the stores from this file.
        wallet.write_json(self.root/"native-h3-retained.json",
                          {"scope":self.scope_pin,"id":self.scope["id"],"seal":seal},
                          max_bytes=self.head.round_envelope_budget+1048576)
        for ledger in (self.head,next_):
            balances=[a["balance"] for a in ledger.state["accounts"].values()]
            need(all(type(x) is int and x>=0 for x in balances) and sum(balances)==10000,
                 "TEST-supply-diverged")
        self._live()
        parts=witness(seal,next_)
        need(type(parts) is list and len(parts)==2)
        bundle=history.assemble(parts)
        a,keys=history.authenticate(self.policy,self.wpin,bundle,at_unix=int(time.time()),
              previous=self.anchor,minimum_height=3,backend=self.backend)
        independently=verify_certified(self.head,seal,witness_keys=keys)
        history._observes_history(keys,a)(independently,b)
        need(a["height"]==3 and independently.tip==next_.tip and independently.state_commitment()==next_.state_commitment())
        # Retain verified evidence as such, not as a final four-seat result.
        wallet.write_json(self.root/"verified-witnessed-candidate.json",{"seal":seal,"checkpoint":bundle},
                          max_bytes=self.head.round_envelope_budget+1048576)
        verified={}
        native_receipt=None
        for n in SEATS:
            self._live()
            out=self.seats[n].request("accept",seal,parts)
            need(out["ids"]==[self.scope["id"]] and out["tip"]==next_.tip and out["height"]==3
                 and out["checkpoint"]==bundle and type(out["receipts"]) is list and len(out["receipts"])==1)
            if native_receipt is None: native_receipt=out["receipts"][0]
            need(out["receipts"]==[native_receipt],"native-receipts-diverged")
            m=self.seats[n].request("measure")
            need(m["seat"]==n and m["runtime"]==RT and m["height"]==3
                 and m["tip"]==next_.tip and m["state"]==next_.state_commitment() and m["pending"]==[])
            row={"seat":n,"id":self.scope["id"],"height":3,"tip":next_.tip,"state":m["state"],
                 "checkpoint":H(bundle),"native_receipt":H(native_receipt),"pending":[]}
            wallet.write_json(self.root/(n+"-durable-h3.json"),row)
            verified[n]=H(row)
        wallet.write_json(self.root/"h3-four-receipt-manifest.json",{"id":self.scope["id"],"tip":next_.tip,
             "height":3,"checkpoint":H(bundle),"verified_seats":verified})
        return next_,bundle
    def close(self):
        with ExitStack() as stack:
            for n in SEATS: stack.callback(self.seats[n].close)
