"""Fixed pending-only guest, launched with no argv by measured EICE bootstrap."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,select,stat,sys,time

LOCAL=Path(__file__).resolve().parent
sys.path.insert(0,str(LOCAL))
if __name__=="__main__":
    from pinned_stock_bootstrap import attach_stock_baseline
    try: attach_stock_baseline()
    except Exception: sys.exit("HOLD: exact inactive native stock could not be loaded.")
from pending_eice_operator import ACTION,exact,need,pin,digest,SEATS
from pending_kernel_mount import MountSession,mounts
from pending_mount_bridge import PendingMountBridge
from pending_remote import Frames,serve_authenticated_stdio

BOOT=Path("/run/sovereign-pending/bootstrap.json")
STAGED=Path("/run/sovereign-pending/operator")
ARGS={"restore":2,"measure":0,"poll":1,"accept":2}

def h(b):return sha256(b).hexdigest()

def regular(path,n):
    path=Path(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and
             stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=n,"guest-unsafe-input")
        with os.fdopen(os.dup(fd),"rb") as f:
            b=f.read(n+1)
        a=os.fstat(fd);z=path.lstat()
        stamp=lambda k:(k.st_dev,k.st_ino,k.st_size,k.st_mtime_ns)
        need(len(b)==s.st_size and stamp(a)==stamp(s)==stamp(z),"guest-input-changed")
        return b
    finally:os.close(fd)

def private(p):
    p=Path(p);s=p.lstat()
    need(p.is_absolute() and p.resolve()==p and stat.S_ISDIR(s.st_mode)
         and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"guest-private-directory-required")
    return p

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"guest-duplicate-file-key");out[k]=v
    return out

def decode(raw):
    return json.loads(raw,object_pairs_hook=unique)

def read_scoped_stage(stage,run,provider_plan,until,stdin_fd,scope_ready,clock=time.time):
    """Atomic marker last; no input operation accepted while awaiting staging."""
    stage=private(stage)
    ready=stage/"owner-scope-ready.json"
    while True:
        remaining=until-clock()
        need(remaining>0,"guest-owner-stage-expired")
        if os.path.lexists(ready):
            marker=exact(decode(regular(ready,1024)),("run","scope_sha","owner_proof_sha","authority_sha"),"bad-owner-scope-marker")
            need(marker["run"]==run and pin(marker["scope_sha"]) and pin(marker["owner_proof_sha"]) and pin(marker["authority_sha"]),
                 "wrong-owner-scope-marker")
            a=regular(stage/"authority.json",65536)
            decision=exact(decode(a),("plan_sha","run","not_before","expires","decision","approval"),
                           "wrong-external-recovery-authority-shape")
            need(h(a)==marker["authority_sha"] and decision["plan_sha"]==provider_plan and decision["run"]==run
                 and pin(decision["decision"]) and digest(decision["approval"])==digest(ACTION)
                 and type(decision["not_before"]) is type(decision["expires"]) is int
                 and decision["not_before"]<=int(clock())<decision["expires"]==until,
                 "guest-external-recovery-decision-not-exact")
            sb=regular(stage/"scope.json",65536)
            wb=regular(stage/"owner-h2.json",8*1024*1024)
            need(h(sb)==marker["scope_sha"] and h(wb)==marker["owner_proof_sha"],
                 "owner-scope-or-proof-bytes-changed")
            bundle=scope_ready(decode(sb),wb)
            need(decode(regular(ready,1024))==marker,"owner-scope-marker-changed")
            return bundle
        available,_,_=select.select([stdin_fd],[],[],min(.10,remaining))
        need(not available or os.path.lexists(ready),"stdin-used-before-authenticated-scope")

def serve(initial,stage,mount,attest,open_stock,scope_ready,*,frames_cls=Frames,
          serve_armed=serve_authenticated_stdio,wait_stage=read_scoped_stage):
    """Both phases on one stdin/stdout lease; no command is accepted before scope."""
    n=initial["seat"];outer=initial["stop"]
    digest_pin=initial["identity"]["volume"]
    check=lambda: need(time.time()<outer,"outer-guest-deadline")
    check();mount.diagnostic_readonly()
    bridge=None
    handed=False
    try:
        need(mount.observe()=={"device":digest_pin,"mode":"ro"},"guest-original-not-RO")
        before=attest()
        need(before["seat"]==n and before["binding"]==initial["identity"]["binding"]
             and before["commitment"]==initial["identity"]["journal"]
             and before["queue"]=="one-exact-id" and before["journal"]=="existing-bound-predecision"
             and before["resubmit_authorized"] is False,"guest-original-journal-changed")
        frames_cls(0,1,max_frame=initial["frame_bytes"],stop=outer).send(
            {"event":"fenced-original-ro","seat":n,"run":initial["run"],"identity":initial["identity"]})
        def authorize(scope,raw):
            need(type(scope["stop"]) is int and time.time()<scope["stop"]<=outer
                 and scope["run"]==initial["run"] and scope["id"]==before["id"]
                 and scope["h2_tip"]==before["parent"] and scope["runtime"]==initial["runtime"]
                 and scope["devices"][n]==digest_pin and scope["bindings"][n]==before["binding"],
                 "guest-native-scope-disagrees")
            return scope_ready(scope,raw)
        scope,scope_pin,stock_context=wait_stage(stage,initial["run"],initial["provider_plan_sha"],outer,0,authorize)
        bridge=PendingMountBridge(n,scope_pin,mount,attest,lambda:open_stock(scope,stock_context))
        def live():need(time.time()<min(outer,scope["stop"]),"pending-guest-deadline")
        handed=True
        serve_armed(bridge,scope,scope_pin,initial["claim_root"],stage,
                    initial["frame_bytes"],live)
    finally:
        if not handed:
            if bridge is not None:bridge.close()
            else:mount.close()

def serial(path):
    return (path/"device/serial").read_text().strip().replace("-","")

def physical_device(cfg):
    p=Path(cfg["node"])
    need(p.parent==Path("/dev") and re.fullmatch(r"nvme[0-9]+n[0-9]+",p.name) is not None,
         "guest-not-exact-whole-EBS-device")
    cls=Path("/sys/class/block")/p.name
    want=cfg["volume"].replace("-","")
    root_serial=cfg["root_volume"].replace("-","")
    need(want!=root_serial and serial(cls)==want,"guest-wrong-state-volume-serial")
    roots=[r for r in mounts(Path("/proc/self/mountinfo").read_text()) if r.target=="/"]
    need(len(roots)==1,"guest-root-device-not-proven")
    root=(Path("/sys/dev/block")/roots[0].dev).resolve(strict=True)
    if (root/"partition").exists():root=root.parent
    dev=(cls/"dev").read_text().strip()
    need(serial(root)==root_serial and roots[0].dev!=dev and root.resolve()!=cls.resolve(),
         "guest-original-must-not-be-root-device")
    return dev

@contextmanager
def physical_lease(root,device):
    p=private(root)/(device+".lock")
    fd=os.open(p,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        a=os.fstat(fd)
        def held():
            z=p.lstat()
            need(stat.S_ISREG(z.st_mode) and z.st_uid==os.geteuid() and stat.S_IMODE(z.st_mode)==0o600
                 and (a.st_dev,a.st_ino)==(z.st_dev,z.st_ino),"guest-volume-lease-lost")
        held()
        yield held
    finally:os.close(fd)

def measured_inputs(cfg):
    """Stock authenticated H1/H2 and immutable WAL observation contract."""
    kit=Path(cfg["kit"]).resolve(strict=True)
    need(Path(sys.executable).resolve()==kit/"python/bin/python3.12" and sys.flags.isolated
         and sys.flags.no_site and sys.dont_write_bytecode,"guest-unmeasured-stock-interpreter")
    manifest=(kit/"MANIFEST.json").read_bytes()
    need(h(manifest)=="37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626",
         "guest-stock-kit-manifest-not-exact")
    files=decode(manifest)["files"]
    actual={}
    for p in kit.rglob("*"):
        need(not p.is_symlink() and (p.is_dir() or p.is_file()),"guest-stock-kit-file-type")
        if p.is_file() and p.name!="MANIFEST.json":actual[str(p.relative_to(kit))]=h(p.read_bytes())
    need(len(files)==1448 and actual==files,"guest-stock-kit-inventory-not-exact")
    deps=private(cfg["controller_source"])
    need({p.name for p in deps.iterdir()}==set(cfg["source_pins"]),"guest-source-inventory-not-exact")
    for path,expected in cfg["source_pins"].items():
        v=deps/path
        need(Path(path).name==path and not v.is_symlink() and v.is_file() and pin(expected)
             and h(v.read_bytes())==expected,"guest-source-dependency-not-pinned")
    need({"reconcile_guest.py","commission.py","field_driver.py"}<=cfg["source_pins"].keys(),
         "guest-stock-source-inventory-incomplete")
    sys.path.insert(0,str(deps))
    import reconcile_guest
    stock=reconcile_guest.load_stock(kit)
    from exact_id_evidence import CAP,read,reference,stock_wal
    from field_driver import Pipe,RESPONSE_LIMIT,read_review
    from cryptogenesis import wallet
    from cryptogenesis.codec import canonical,loads,MAX_BYTES
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    from pending_round_preflight import preflight_mount
    from h2_restore_readback import verify_h2,_checkpoint
    stage=private(cfg["prerequisites"])
    review=stage/"review.zip"
    need(h(review.read_bytes())==cfg["review_sha"],"guest-review-not-pinned")
    md,g,wp,roster=read_review(review)
    profile=stock["commission"](roster)
    need(profile["genesis"]==g and profile["policy"]==wp and md["runtime"]==cfg["runtime"]
         and md["seat_bindings"][cfg["seat"]]==cfg["identity"]["binding"],"guest-verified-review-mismatch")
    p=loads(read(stage/"plan.json",65536,cfg["observation_sha"]))
    pins=p["h2_pins"]
    need(p["h3"] is None and p["renewed_sha256"] is None,"guest-observation-must-pin-exact-persisted-H2")
    g1=read(stage/"h1-seal.json",CAP,pins["h1_raw_sha256"])
    g2=read(stage/"h2-seal.json",CAP,pins["h2_raw_sha256"])
    retained=read(stage/"retained.json",CAP,pins["h2_retained_sha256"])
    ref=reference(profile,roster,p,cfg["observation_sha"],g1,g2,retained,crypto=stock["c"])
    head=StandardNativeLedger(g,stock["c"])
    cap=head.round_envelope_budget
    h1=verify_certified(head,loads(g1,max_bytes=CAP))
    seal2=loads(g2,max_bytes=CAP)
    h2=verify_certified(h1,seal2)
    snap,owned=stock_wal(Path(cfg["wal"]))
    def check_original_approval():
        original=Path(cfg["mount"])/"community-00001-live"
        a=wallet._read_regular(original/"approval.json",private=True,max_bytes=16384)
        aid=h(canonical(a))
        expected=dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",
                seat=cfg["seat"],runtime=cfg["runtime"],binding=cfg["identity"]["binding"],
                mode="restore",capacity=g["validator_capacity"],genesis_sha256=h(canonical(g)),
                chain_id=profile["chain"],policy_pin=profile["pin"])
        need(a==expected and aid==cfg["approval_sha"],"guest-original-stock-restore-approval-not-exact")
        return aid
    def attest():
        observation=preflight_mount(Path(cfg["mount"]),cfg["seat"],ref,h2,snap,owned)
        check_original_approval()
        return observation
    def authorize(scope,wb):
        # The trusted local courier stages exact bare stock checkpoint bytes
        # after owner-side envelope authentication; no signer files are read.
        checkpoint=loads(wb,max_bytes=CAP)
        base=_checkpoint(loads(retained,max_bytes=CAP),pins["h2_previous_txid"],
                         h(canonical(seal2,max_bytes=cap)))
        floor=verify_h2(g,wp,stock["c"],pins,g1,g2,retained,wb,h(wb),now=int(time.time()))
        need(floor["height"]==2 and floor["tip"]==h2.tip and floor["valid_until"]>scope["stop"]
             and floor["witnesses"]==2 and len(base["approvals"])==2
             and h(canonical(base))==scope["retained"] and h(canonical(checkpoint))==scope["renewed"],
             "guest-current-H2-witness-mismatch")
        return scope,h(canonical(scope)),{"retained":base,"renewed":checkpoint}
    strict_path=Path(cfg["strict304"])
    source=strict_path.read_bytes()
    need(h(source)=="6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05",
         "guest-strict-304-source-not-exact")
    ns={"__file__":str(strict_path),"__name__":"exact_stock_decoder"}
    exec(compile(source,str(strict_path),"exec"),ns)
    decoder=ns["decode_stock_poll"]
    def opener(scope,checkpoints):
        original=Path(cfg["mount"])/"community-00001-live"
        aid=check_original_approval()
        q=Pipe([str(kit/"python/bin/python3.12"),"-ISB",str(kit/"candidate/service.py"),
                cfg["runtime"],cfg["seat"],cfg["identity"]["binding"],aid],original)
        class Channel:
            def call(self,op,*a):
                need(op in ARGS and len(a)==ARGS[op],"guest-stock-operation-refused")
                if op=="restore":
                    need(a==(roster,checkpoints),"guest-stock-restore-wire-not-exact")
                stop=time.monotonic()+max(0,scope["stop"]-time.time())
                q.write(canonical([op,*a],max_bytes=cap+MAX_BYTES+128)+b"\n",stop)
                raw=q.response(stop,RESPONSE_LIMIT)
                if op=="poll":return decoder(raw,cap,RESPONSE_LIMIT)
                return loads(raw[:-1],max_bytes=cap+MAX_BYTES+128)
            def close(self):
                q.p.stdin.close()
                try: code=q.p.wait(timeout=5)
                except BaseException:
                    q.close()
                    raise
                q.close()
                need(code==0,"guest-stock-shutdown-unconfirmed")
        return Channel()
    return attest,opener,authorize

def main():
    need(len(sys.argv)==1,"fixed-guest-does-not-accept-arguments")
    need(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino,
         "existing-privileged-private-mount-bootstrap-required")
    private(BOOT.parent)
    cfg=decode(regular(BOOT,65536))
    exact(cfg,("seat","run","identity","runtime","stop","frame_bytes","claim_root","prerequisites",
               "observation_sha","review_sha","approval_sha","provider_plan_sha","kit","controller_source","source_pins",
               "wal","strict304","node","volume","root_volume","mount","lock_root"),"guest-bootstrap-shape")
    need(cfg["seat"] in SEATS and all(pin(cfg[k]) for k in ("run","runtime","observation_sha","review_sha","approval_sha","provider_plan_sha"))
         and type(cfg["stop"]) is type(cfg["frame_bytes"]) is int,"guest-bootstrap-not-authorized")
    original_mount=Path(cfg["mount"]).resolve(strict=True)
    for path in (LOCAL,BOOT,STAGED,*(cfg[k] for k in ("claim_root","lock_root","kit","controller_source",
                                                     "prerequisites","wal","strict304"))):
        here=Path(path).resolve()
        need(here!=original_mount and original_mount not in here.parents,"guest-staging-on-original-state-volume")
    private(cfg["claim_root"])
    device=cfg["identity"]["volume"]
    need(digest({"volume":cfg["volume"]})==device,"guest-state-volume-pin")
    observed=physical_device(cfg)
    attest,opener,authorize=measured_inputs(cfg)
    def provider_fence():need(physical_device(cfg)==observed,"original-provider-device-changed")
    with physical_lease(cfg["lock_root"],device) as held:
        m=MountSession(cfg["node"],cfg["mount"],observed,device,identity=lambda:device,
                       provider_fence=provider_fence,lease=held)
        try:serve(cfg,STAGED,m,attest,opener,authorize)
        except BaseException:
            # If normal unmount/stock shutdown was not confirmed, do not
            # release the exclusive device lease early. External AWS STOP
            # remains the independent cutoff; never try a forced unmount.
            while m.fd is not None and time.time()<cfg["stop"]:
                time.sleep(min(.25,max(0,cfg["stop"]-time.time())))
            raise

if __name__=="__main__":
    if sys.argv[1:]==["--verify-stock-only"]:
        from pinned_stock_bootstrap import verify_stock_only
        verify_stock_only()
        sys.exit(0)
    try:main()
    except Exception:
        sys.exit("HOLD: pending-only guest refused; retain scoped evidence and verify STOP.")
