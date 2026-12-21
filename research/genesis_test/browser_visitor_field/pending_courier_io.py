"""Narrow file custody bridge for exactly H2 renewal and conditional H3 witness."""
from pathlib import Path
from hashlib import sha256
import argparse,base64,json,os,secrets,stat,subprocess,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__=="__main__":
    from pinned_stock_bootstrap import attach_stock_baseline
    try: attach_stock_baseline()
    except Exception: sys.exit("HOLD: exact inactive native stock could not be loaded.")
from pending_eice_operator import ACTION,SEATS,digest,exact,inspect_plan,native_tip,need,pin
from pending_recovery_guest import regular,private,decode,BOOT,STAGED
from pending_aws_eice import GUEST_ENTRY
from pending_remote import _canonical

GUEST_STAGE="/opt/sovereign/pending-recovery-stage"
CAP=8*1024*1024
def h(x):return sha256(x).hexdigest()
def wire(x):return _canonical(x)+b"\n"

def publish(root,name,data):
    root=private(root)
    need(name in {"authority.json","scope.json","owner-h2.json","owner-scope-ready.json",
                  "pending-operator-barrier.json","seal-3.json","witness-3-request.json"},
         "courier-file-outside-scope")
    tmp=".pending-"+secrets.token_hex(16)
    d=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=d)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            os.link(tmp,name,src_dir_fd=d,dst_dir_fd=d,follow_symlinks=False)
            os.fsync(d)
        finally: os.unlink(tmp,dir_fd=d)
    finally:os.close(d)

def _packet(kind,seat,plan,files):
    need(seat in SEATS,"courier-seat-outside-scope")
    return wire({"kind":kind,"seat":seat,"run":plan["run"],"plan_sha":digest(plan),
                 "files":{k:base64.b64encode(v).decode("ascii") for k,v in files.items()}})

def scope_packet(plan,seat,decision,scope,bare_h2):
    exact(decision,("approval","plan_sha","decision","not_before","expires"),"courier-authority-shape")
    need(decision["plan_sha"]==digest(plan) and pin(decision["decision"]) and
         digest(decision["approval"])==digest(ACTION) and
         decision["not_before"]==plan["not_before"] and decision["expires"]==plan["latest_stop"],
         "courier-external-approval-mismatch")
    need(scope["run"]==plan["run"] and scope["id"]==plan["pending"] and scope["h2_tip"]==plan["parent"]
         and scope["runtime"]==plan["runtime"],"courier-native-scope-mismatch")
    auth=wire(decision|{"run":plan["run"]});sc=wire(scope)
    return _packet("scope",seat,plan,{"authority.json":auth,"scope.json":sc,"owner-h2.json":bare_h2,
         "owner-scope-ready.json":wire({"run":plan["run"],"scope_sha":h(sc),
                    "owner_proof_sha":h(bare_h2),"authority_sha":h(auth)})})

def barrier_packet(plan,seat,scope,reports,independent_pin):
    from pending_two_phase import H
    need(pin(independent_pin) and H(reports)==independent_pin and set(reports["seats"])==set(SEATS)
         and reports["scope"]==H(scope),"courier-missing-independent-report-pin")
    return _packet("barrier",seat,plan,{"pending-operator-barrier.json":
         wire({"scope":H(scope),"run":plan["run"],"reports":independent_pin})})

def accept_packet(raw,cfg,stage):
    v=exact(decode(raw),("kind","seat","run","plan_sha","files"),"courier-envelope-shape")
    need(v["seat"]==cfg["seat"] and v["run"]==cfg["run"] and v["plan_sha"]==cfg["provider_plan_sha"]
         and time.time()<cfg["stop"],"courier-envelope-for-wrong-guest")
    order={"scope":("authority.json","scope.json","owner-h2.json","owner-scope-ready.json"),
           "barrier":("pending-operator-barrier.json",)}
    need(v["kind"] in order,"courier-unexpected-stage-kind")
    wanted=order[v["kind"]]
    exact(v["files"],wanted,"courier-unknown-or-incomplete-files")
    data={k:base64.b64decode(v["files"][k],validate=True) for k in wanted}
    if v["kind"]=="scope":
        marker=decode(data["owner-scope-ready.json"])
        need(marker=={"run":cfg["run"],"scope_sha":h(data["scope.json"]),"owner_proof_sha":h(data["owner-h2.json"]),
                      "authority_sha":h(data["authority.json"])},"courier-stage-marker-hash")
    else:
        marker=decode(regular(stage/"owner-scope-ready.json",1024))
        scope_raw=regular(stage/"scope.json",65536)
        q=decode(data["pending-operator-barrier.json"])
        from pending_two_phase import H
        need(marker["scope_sha"]==h(scope_raw) and set(q)=={"scope","run","reports"}
             and q["scope"]==H(decode(scope_raw)) and q["run"]==cfg["run"] and pin(q["reports"]),
             "courier-barrier-before-exact-scope")
    for name in wanted:publish(stage,name,data[name])
    return {"ok":v["kind"]}

class KnownEiceStage:
    """Second authenticated SSH channel for staging only; data pipe never reopened."""
    def __init__(self,adapter,send=subprocess.run):self.a,self.send=adapter,send
    def send_packet(self,seat,data,stop):
        self.a._mutating()
        need(self.a._mutations_started,"courier-before-exact-bootstrap")
        argv=self.a.ssh_argv(seat,GUEST_ENTRY,stop)
        argv[-1]=GUEST_STAGE
        result=self.send(argv,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                         timeout=max(1,stop-int(self.a.clock())),check=True)
        need(decode(result.stdout)=={"ok":decode(data)["kind"]},"courier-stage-receipt-not-confirmed")
    def deposit_scope(self,plan,scope,owner_proof_bytes,sessions,window,decision):
        self.a._exact(plan)
        need(set(sessions)==set(SEATS),"courier-needs-four-fenced-originals")
        for n in SEATS:
            window()
            self.send_packet(n,scope_packet(plan,n,decision,scope,owner_proof_bytes),scope["stop"])
    def deposit_barrier(self,plan,scope,reports,sessions,window,independent_pin):
        self.a._exact(plan)
        need(set(sessions)==set(SEATS),"courier-needs-four-fenced-originals")
        for n in SEATS:
            window()
            self.send_packet(n,barrier_packet(plan,n,scope,reports,independent_pin),scope["stop"])
        return independent_pin

def owner_response(root,plan,height,request,verify_native,window):
    # This polls a private authenticated handoff only; no trigger or spend.
    name=f"witnessed-{height}.json"
    root=private(root)
    while not os.path.lexists(root/name):
        window()
        time.sleep(.05)
    window()
    obj=decode(regular(root/name,CAP))
    exact(obj,("schema","run_id","height","tip","txid","request_id","checkpoint","witness_fragments"),
          "owner-proof-envelope-fields")
    need(obj["schema"]=="community-00001-owner-proof/1" and obj["run_id"]==plan["run"] and
         obj["height"]==height and len(obj["witness_fragments"])==2 and len(obj["checkpoint"]["approvals"])==2,
         "owner-proof-run-height-or-threshold")
    if height==2:
        need(obj["tip"]==plan["parent"] and obj["txid"] is obj["request_id"] is None,"owner-H2-proof-not-exact")
    else:
        need(height==3 and obj["txid"]==plan["pending"]==request["txid"]
             and obj["request_id"]==request["request_id"] and obj["tip"]==request["expected_tip"],
             "owner-H3-proof-not-exact")
    verify_native(obj)
    return obj

def receive_h2(root,plan,native_encode,verify_h2,window):
    proof=owner_response(root,plan,2,None,verify_h2,window)
    return native_encode(proof["checkpoint"])+b"\n"

def make_h3_request(plan,seal,prior,native_encode,txid,verify_certified):
    block=seal["native_block"]
    txs=block["body"]["transactions"]
    need(prior.height==2 and prior.tip==plan["parent"] and len(txs)==1 and len(block["certificate"])==3
         and txid(txs[0])==plan["pending"],"courier-H3-seal-not-exact-operation")
    after=verify_certified(prior,seal)
    need(after.height==3 and after.chain_id==prior.chain_id,"courier-H3-native-replay-failed")
    raw=native_encode(seal,max_bytes=prior.round_envelope_budget)+b"\n"
    req={"run_id":plan["run"],"height":3,"before_tip":prior.tip,"seal_sha256":h(raw),"txid":plan["pending"]}
    req["request_id"]=h(native_encode(req))
    return raw,req,after.tip

def request_h3(root,plan,seal,prior,native_encode,txid,verify_certified,verify_witnesses,window):
    window()
    raw,req,tip=make_h3_request(plan,seal,prior,native_encode,txid,verify_certified)
    publish(root,"seal-3.json",raw)
    window()
    publish(root,"witness-3-request.json",native_encode(req)+b"\n")
    return owner_response(root,plan,3,req|{"expected_tip":tip},verify_witnesses,window)["witness_fragments"]

def guest_receive():
    need(len(sys.argv)==1,"fixed-stage-takes-no-arguments")
    private(BOOT.parent);cfg=decode(regular(BOOT,65536))
    raw=sys.stdin.buffer.read(3*CAP)
    need(0<len(raw)<3*CAP,"courier-packet-oversize")
    sys.stdout.buffer.write(wire(accept_packet(raw,cfg,STAGED)))

def cli():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preview","inspect-h2","inspect-h3"))
    p.add_argument("plan",type=Path)
    p.add_argument("--courier-root",type=Path)
    p.add_argument("--request",type=Path)
    p.add_argument("--expected-tip")
    a=p.parse_args()
    plan=decode(regular(a.plan,65536))
    row=inspect_plan(plan)
    if a.mode=="preview":
        need(a.courier_root is a.request is a.expected_tip is None,"preview-does-not-open-courier")
        row.update(writes=False,network=False,stock_signing=False,
                   courier={"in":"witnessed-2.json","conditional_out":["seal-3.json","witness-3-request.json"],
                            "conditional_in":"witnessed-3.json"})
    else:
        need(a.courier_root is not None,"courier-directory-required")
        height=int(a.mode[-1])
        # CLI INSPECT is one read only. It does not await, validate native
        # signatures, or emit public proof bytes. Native callers do that.
        request=None
        if height==3:
            need(a.request is not None and native_tip(a.expected_tip),"exact-H3-request-and-tip-required")
            request=decode(regular(a.request,8192))|{"expected_tip":a.expected_tip}
        def read_window():
            need(os.path.lexists(a.courier_root/f"witnessed-{height}.json"),"courier-proof-not-present")
        read_window()
        obj=owner_response(a.courier_root,plan,height,request,lambda obj:None,read_window)
        row.update(owner_file_shape=True,height=obj["height"],native_verified=False,writes=False,network=False)
    print(json.dumps(row,sort_keys=True))

if __name__=="__main__":
    if sys.argv[1:]==["--verify-stock-only"]:
        from pinned_stock_bootstrap import verify_stock_only
        verify_stock_only()
        sys.exit(0)
    cli()
