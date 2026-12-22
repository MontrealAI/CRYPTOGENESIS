"""Sole operator from immutable local inputs. No cloud action in tests."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal,InvalidOperation
from hashlib import sha256
from pathlib import Path
import argparse,json,os,re,secrets,stat,sys,time

# Delay importing project code until CLI verifies the exact installed source
# manifest. Unit tests import this module without selecting a cloud backend.
PINS_PATHS={"plan","aws_private","authority","cost","boot"}
RED={"observed_at","challenge"}

class Hold(RuntimeError):pass
def need(x,why):
    if not x:raise Hold(why)
def h(b):return sha256(b).hexdigest()
def pin(s):return type(s) is str and re.fullmatch("[0-9a-f]{64}",s) is not None
def canonical(d):
    return json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(d):return h(canonical(d))
def exact(v,keys,why):
    need(type(v) is dict and set(v)==set(keys),why)
    return v
def decode(raw):
    def unique(ps):
        d={}
        for k,v in ps:
            need(k not in d,"duplicate-private-config-key");d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)

def private_pin(path,wanted,cap=1024*1024):
    p=Path(path);need(pin(wanted) and p.is_absolute() and p.resolve()==p,"bad-private-input-pin")
    fd=os.open(p,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600
             and 1<=s.st_size<=cap,"private-input-file-mode")
        with os.fdopen(os.dup(fd),"rb") as f:raw=f.read(cap+1)
        a=os.fstat(fd);z=p.lstat()
        stamp=lambda t:(t.st_dev,t.st_ino,t.st_mtime_ns,t.st_size)
        need(len(raw)==s.st_size and stamp(a)==stamp(s)==stamp(z) and h(raw)==wanted,
             "private-input-bytes-or-inode-changed")
        return raw
    finally:os.close(fd)

def epoch(x):
    if type(x) is int:return x
    need(type(x) is str,"invalid-Free-plan-expiration")
    d=datetime.fromisoformat(x.replace("Z","+00:00"))
    need(d.tzinfo is not None,"invalid-Free-plan-expiration")
    return int(d.timestamp())

def inside_cost(p,plan,aws_config):
    exact(p,("schema","plan_sha","account","max_CAD_cents","minimum_USD_credit_cents",
             "approved_through","existing_validators_only","gateway_off","no_plan_upgrade"),"bad-no-spend-envelope")
    need(p["schema"]=="existing-four-Free-Plan-recovery/1" and p["plan_sha"]==digest(plan)
         and p["account"]==aws_config["account"] and type(p["max_CAD_cents"]) is int
         and p["max_CAD_cents"]==0 and type(p["minimum_USD_credit_cents"]) is int
         and p["minimum_USD_credit_cents"]>=0 and p["approved_through"]==plan["latest_stop"]
         and p["existing_validators_only"] is p["gateway_off"] is p["no_plan_upgrade"] is True,
         "no-spend-envelope-disagrees")

def free_readback(response,cost,plan,clock):
    need(response["accountId"]==cost["account"] and response["accountPlanType"]=="FREE"
         and response["accountPlanStatus"]=="ACTIVE","not-exact-account-FREE-ACTIVE")
    end=epoch(response["accountPlanExpirationDate"])
    need(int(clock())<=plan["latest_stop"]<end,"Free-plan-does-not-cover-operation")
    x=response["accountPlanRemainingCredits"]
    try: cents=Decimal(str(x["amount"]))*100
    except (InvalidOperation,ValueError):raise Hold("invalid-Free-credit-evidence") from None
    need(x["unit"]=="USD" and cents.is_finite() and cents>=cost["minimum_USD_credit_cents"],
         "Free-plan-credit-below-approved-envelope")
    # Do not report raw credit amount or account identifiers.
    return {"plan":"FREE","status":"ACTIVE","expires":end,"credit_covers_pin":True}

def boot_policy(p,plan,aws_config):
    from pending_eice_operator import SEATS
    exact(p,("schema","plan_sha","baseline","selected"),"wrong-boot-binding-schema")
    need(p["schema"]=="original-validator-boot-profile/1" and p["plan_sha"]==digest(plan),
         "boot-policy-not-bound-to-external-plan")
    for map_ in (p["baseline"],p["selected"]):
        exact(map_,SEATS,"incomplete-four-boot-map")
        for n,entry in map_.items():
            exact(entry,("image","root"),"invalid-boot-pair")
            need(type(entry["image"]) is str and re.fullmatch(r"ami-[0-9a-f]{8}(?:[0-9a-f]{9})?",entry["image"])
                 and type(entry["root"]) is str and re.fullmatch(r"vol-[0-9a-f]{8}(?:[0-9a-f]{9})?",entry["root"])
                 and entry["root"]!=aws_config["seats"][n]["volume"],"root-and-original-state-must-differ")
        need(len({x["root"] for x in map_.values()})==4,"root-volume-map-not-one-to-one")
    return set(n for n in SEATS if p["baseline"][n]!=p["selected"][n])

class DualReceipts:
    """One-process binding of separate actual authenticated AWS CLI executions.

    This is not an AWS signature over arbitrary local JSON. No receipt can be
    accepted from a guest or replayed into a later challenge/phase.
    """
    def __init__(self,plan,secondary_read,clock=time.time):
        self.plan=deepcopy(plan);self.secondary_read=secondary_read;self.clock=clock
        self.pending={}
    def record(self,primary):
        from pending_eice_operator import verify_readback
        now=int(self.clock())
        q=primary["challenge"]
        need(pin(q) and primary["plan_sha"]==digest(self.plan) and q not in self.pending,
             "primary-AWS-readback-unbound-or-replayed")
        states={x["state"] for x in primary["targets"].values()}
        if states=={"running"}:phase="started"
        elif states=={"stopped"} and primary["stop_armed"] is False:phase="closed"
        elif states=={"stopped"}:phase="preflight"
        else:raise Hold("mixed-AWS-state-no-operator-receipt")
        verify_readback(self.plan,primary,q,phase,primary["observed_at"],now)
        nonce=secrets.token_hex(32)
        other=self.secondary_read(nonce)
        end=int(self.clock())
        verify_readback(self.plan,other,nonce,phase,now,end)
        def stable(x):return {k:v for k,v in x.items() if k not in RED}
        need(stable(primary)==stable(other),"separate-authenticated-AWS-readbacks-disagree")
        ticket={"challenge":q,"secondary_challenge":nonce,"phase":phase,"stable_pin":digest(stable(other))}
        self.pending[q]=(deepcopy(ticket),deepcopy(primary))
        return ticket
    def verify(self,ticket,challenge,phase):
        need(challenge in self.pending,"unknown-or-used-AWS-receipt")
        stored,row=self.pending.pop(challenge)
        need(ticket==stored and ticket["phase"]==phase,"AWS-receipt-phase-or-bytes-changed")
        return row

def make_aws(plan,config,cost,boot,aws_binary,approval,verify_auth,*,clock=time.time,argv_json=None):
    from pending_aws_eice import AwsEice,run_json
    from pending_eice_operator import SEATS
    inside_cost(cost,plan,config)
    changed=boot_policy(boot,plan,config)
    need(config["coverage_pin"]==digest(cost),"coverage-and-private-config-pins-disagree")
    # Both independently execute actual CLI with pinned executable/account in
    # production. Test injection is never selected from any CLI input.
    run=argv_json or run_json
    class BootPinned(AwsEice):
        def _instance_rows(self):
            rows=super()._instance_rows()
            for n in SEATS:
                x=rows[self.p["seats"][n]["instance"]]
                want=boot["selected"][n]
                members=[r for r in x["BlockDeviceMappings"] if r["DeviceName"]==x["RootDeviceName"]]
                need(x["ImageId"]==want["image"] and x["RootDeviceType"]=="ebs" and len(members)==1
                     and members[0]["Ebs"]["VolumeId"]==want["root"],"live-boot-image-or-root-volume-changed")
            return rows
    coords={}
    def new(key,observer,proof,verification):
        def coverage(pin_,plan_,challenge):
            need(pin_==digest(cost) and plan_==digest(plan) and pin(challenge),"no-spend-receipt-not-bound")
            # The AWS Free Tier API's documented endpoint is Virginia;
            # EC2/EICE/Scheduler/client identity remain pinned to Ohio.
            profile=[] if config["profile"] is None else ["--profile",config["profile"]]
            a=run([str(aws_binary),*profile,"--region","us-east-1",
                   "--no-cli-pager","--no-cli-auto-prompt","--output","json",
                   "--cli-connect-timeout","8","--cli-read-timeout","15",
                   "freetier","get-account-plan-state"],20)
            f=free_readback(a,cost,plan,clock)
            # compare stable Free Plan/expiry on the two authenticated reads;
            # available credits only need both to cover the approved amount.
            coords[f"{key}_free"]=f
            return True
        inst=BootPinned(plan,config,aws_binary,private_config_sha=digest(config),coverage_verified=coverage,
                        authenticated_observer=observer,scoped_mutation_proof=proof,
                        verify_mutation_proof=verification,argv_json=run,clock=clock)
        coords[key]=inst
        return inst
    # Mirror has no approval bytes or mutation verifier. It can only read.
    mirror=new("secondary",lambda x:x,None,lambda x:None)
    def second(challenge):
        # This is a local lifecycle observation only, not provider evidence.
        # On closeout, the mirror retains its own earlier independent schedule
        # readback while it re-reads actual exact stopped states and absent rule.
        mirror._mutations_started=coords["primary"]._mutations_started
        res=mirror.read_only(plan,challenge)
        need(coords["primary_free"]==coords["secondary_free"],"independent-Free-plan-readbacks-disagree")
        return res
    receipts=DualReceipts(plan,second,clock)
    aws=new("primary",receipts.record,approval,lambda raw:verify_auth(raw)["plan_sha"])
    return aws,receipts.verify,changed

MODULES={"trusted_sole_operator.py","pending_eice_operator.py","pending_aws_eice.py",
         "pending_mac_native.py","pending_courier_io.py","pending_recovery_guest.py",
         "pending_mount_bridge.py","pending_kernel_mount.py","pending_remote.py","pending_two_phase.py",
         "exact_id_evidence.py","h2_restore_readback.py","pending_round_preflight.py","pinned_stock_bootstrap.py"}

def measured_package(c):
    exact(c,("directory","sources","aws_binary","aws_sha"),"bad-measured-source-package")
    d=Path(c["directory"])
    need(d.is_absolute() and d.resolve()==d and stat.S_ISDIR(d.lstat().st_mode)
         and not d.stat().st_mode&0o222 and d.stat().st_uid in (0,os.geteuid())
         and Path(__file__).resolve().parent==d,"launcher-package-location-not-exact")
    exact(c["sources"],MODULES,"measured-launcher-source-inventory-incomplete")
    need({p.name for p in d.iterdir() if p.suffix==".py"}==MODULES,"unexpected-launcher-Python-import")
    for n,wanted in c["sources"].items():
        p=d/n;s=p.lstat()
        need(p.is_file() and not p.is_symlink() and stat.S_ISREG(s.st_mode) and s.st_uid in (0,os.geteuid())
             and not s.st_mode&0o222 and pin(wanted) and h(p.read_bytes())==wanted,"launcher-source-not-exact")
    aws=Path(c["aws_binary"])
    need(aws.is_absolute() and aws.name=="aws" and not re.search(r"\s",str(aws))
         and aws.is_file() and os.access(aws,os.X_OK) and pin(c["aws_sha"])
         and aws.resolve().stat().st_uid in (0,os.geteuid())
         and not aws.resolve().stat().st_mode&0o022 and h(aws.read_bytes())==c["aws_sha"],
         "AWS-CLI-executable-not-independently-pinned")
    sys.path.insert(0,str(d))
    return str(aws)

def measured_native_kit(kit):
    from pinned_stock_bootstrap import attach_stock_baseline
    attach_stock_baseline(kit)
def boot_only(plan,window,progress=lambda phase,seat=None:None):
    """No archive, command, paths, or keys cross from isolated Ubuntu."""
    import array,socket
    reports={}
    for seat in ("seat-a","seat-b","seat-c","seat-d"):
        window()
        rd,wr=os.pipe()
        null=os.open("/dev/null",os.O_RDWR)
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
                progress("boot-connect-enter",seat)
                s.connect("/run/sole-aws-broker/control.sock")
                progress("boot-connect-pass",seat)
                req=canonical(dict(kind="boot",run=plan["run"],args=[seat]))
                s.sendmsg([req],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array("i",[null,wr,null]))])
                os.close(wr);wr=None
                progress("boot-packet-sent",seat)
                s.settimeout(max(1,plan["latest_stop"]-int(time.time())))
                ack=s.recv(8)
                progress("boot-ack-pass" if ack==b"0" else "boot-ack-refused",seat)
                need(ack==b"0","host-boot-only-stage-refused")
            raw=os.read(rd,4097)
            need(0<len(raw)<=4096,"host-boot-only-receipt-size")
            reports[seat]=decode(raw)
            progress("boot-receipt-read",seat)
        finally:
            if wr is not None:os.close(wr)
            os.close(rd);os.close(null)
    return reports

def emit_ro_ready(event):
    # Stream only. No durable marker may be mistaken for fresh after STOP,
    # transport loss, or a terminated operator. Consumers must observe this
    # line on the live authorized process, not replay saved output.
    print(canonical(event).decode("ascii"),flush=True)

def owner_h2_once(context,courier,approved_plan,emit=emit_ro_ready):
    plan_sha=digest(approved_plan)
    run=approved_plan["run"]
    seats=("seat-a","seat-b","seat-c","seat-d")
    emitted=False
    def receive(plan,sessions,window):
        nonlocal emitted
        window()
        need(not emitted and digest(plan)==plan_sha and plan["run"]==run and
             set(sessions)==set(seats),"owner-ready-not-exact-current-RO-cohort")
        need(all(sessions[n].identity==plan["seats"][n] for n in seats),
             "owner-ready-RO-identity-changed")
        # active() supplies only the four still-entered authenticated RO
        # context managers. No endpoint or owner material is exposed.
        window()
        emitted=True
        emit({"event":"owner-ro-ready","run":run,"plan_sha":plan_sha,"ro_seats":list(seats)})
        window()
        return context.receive_h2(courier,plan,window)
    return receive

TRACE_EVENTS=frozenset(("activation-claimed","provider-start-enter","provider-start-return","start-api-enter",
    "start-api-return","running-readback-enter","running-readback-pass","running-storage-acceptance-enter",
    "running-storage-acceptance-pass","stopped-storage-acceptance-enter","stopped-storage-acceptance-pass",
    "instance-map-read-enter","instance-map-read-pass","original-volumes-read-enter",
    "original-volumes-api-return","original-volumes-set-pass","original-volumes-bindings-pass","started-dual-readback-enter",
    "started-dual-readback-pass","boot-cohort-enter","boot-cohort-pass","boot-connect-enter","boot-connect-pass",
    "boot-packet-sent","boot-ack-pass","boot-ack-refused","boot-receipt-read","guest-ro-pass","owner-h2-pass",
    "native-finish-pass","hold-claim","hold-start","hold-started-readback","hold-boot","hold-ro","hold-owner-h2",
    "hold-native-finish","stop-enter","stop-request-unconfirmed","stop-call-return","closed-readback-enter","hold-closed-readback",
    "closed-dual-readback-pass"))
TRACE_SEATS=("seat-a","seat-b","seat-c","seat-d")

TRACE_EVENTS |= frozenset("native-"+phase+"-"+state
    for phase in ("context","scope","barrier","witness")
    for state in ("enter","pass","hold"))

def traced_native(note,phase,operation):
    def invoke(*args,**kwargs):
        prefix="native-"+phase+"-"
        note(prefix+"enter")
        try:
            result=operation(*args,**kwargs)
        except Exception:
            note(prefix+"hold")
            raise
        note(prefix+"pass")
        return result
    return invoke

def run_trace(directory,plan):
    """Per-stage private, bounded, no-overwrite receipts; never a safety gate."""
    root=Path(directory)
    run,plan_sha=plan["run"],digest(plan)
    seq=0
    seen=set()
    context="preflight"
    boundaries={"provider-start-enter":"start","started-dual-readback-enter":"started-readback",
                "boot-cohort-enter":"boot","boot-cohort-pass":"guest-ro","stop-enter":"stop",
                "closed-readback-enter":"closed-readback"}
    def note(phase,seat=None):
        nonlocal seq,context
        try:
            if phase not in TRACE_EVENTS or not pin(run) or not pin(plan_sha) or (
                 seat is not None and seat not in TRACE_SEATS) or seq>=128:return
            context=boundaries.get(phase,context)
            key=(context,phase,seat)
            if key in seen:return
            seen.add(key)
            seq+=1
            need(root.is_absolute() and root.resolve()==root,"trace-root")
            fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                st=os.fstat(fd)
                need(st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700,"trace-root")
                name=f"pending-diag-{run}-{seq:03d}.json"
                z=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
                with os.fdopen(z,"wb") as w:
                    w.write(canonical(dict(run=run,plan_sha=plan_sha,context=context,phase=phase,seat=seat,sequence=seq))+b"\n")
                    w.flush();os.fsync(w.fileno())
                os.fsync(fd)
            finally:os.close(fd)
        except Exception:
            # Failure to write diagnostics must never prevent operator STOP.
            return
    return note

def operate(mode,bundle_sha,bundle_path):
    need(mode in {"preflight","run"},"unknown-operator-mode")
    b=exact(decode(private_pin(bundle_path,bundle_sha)),
            ("schema","package","inputs","native","courier","claims"),"wrong-operator-package-shape")
    need(b["schema"]=="community-00001-sole-operator/1","wrong-operator-schema")
    exact(b["inputs"],PINS_PATHS,"immutable-private-input-set-not-exact")
    aws_bin=measured_package(b["package"])
    files={}
    for k,ent in b["inputs"].items():
        exact(ent,("path","raw_sha"),"invalid-independent-input-pin")
        files[k]=private_pin(ent["path"],ent["raw_sha"])
    plan,config,cost,boot=(decode(files[z]) for z in ("plan","aws_private","cost","boot"))
    exact(b["native"],("kit","stock_sources","stock_source_pins","prerequisites","controller_dir",
                      "review_sha","observation_sha","guest_stop"),"wrong-native-bundle-schema")
    measured_native_kit(b["native"]["kit"])
    from pending_eice_operator import inspect_plan,preflight,active,durable_claim
    from pending_aws_eice import make_pending_hooks
    from pending_mac_native import NativeContext,pinned_authority,exact_current_report_pin
    from pending_courier_io import KnownEiceStage
    inspect_plan(plan)
    verify_auth=pinned_authority(b["inputs"]["authority"]["raw_sha"],plan)
    approval=files["authority"]
    approved=verify_auth(approval)
    aws,verify_provider,changed=make_aws(plan,config,cost,boot,aws_bin,approval,verify_auth)
    checked=preflight(plan,aws,verify_provider)
    # Always replay the exact persisted native H1/H2 and witness floor before
    # activation, even with an unchanged image. A fallback cannot bypass it.
    n=NativeContext(**b["native"],clock=time.time)
    n._plan(plan)
    from pending_aws_eice import GUEST_ENTRY, SSHBIN
    need(os.access(SSHBIN,os.X_OK),"SSH-client-unavailable")
    for seat in plan["seats"]:
        aws.ssh_argv(seat,GUEST_ENTRY,plan["latest_stop"])
    checked.update(signer_free_native_H2_replay=True,boot_change_seats=len(changed),
                   local_ssh_inputs_checked=True,remote_ssh_authenticated=False)
    if mode=="preflight":
        return checked
    # Same original signer-free EICE guest replay precedes host RO readiness
    # on each current boot, before the only fresh Ubuntu owner prompt/handoff.
    from field_driver import RESPONSE_LIMIT
    from cryptogenesis.codec import MAX_BYTES
    stage=KnownEiceStage(aws)
    frame_bytes=(RESPONSE_LIMIT+n.h2.round_envelope_budget+MAX_BYTES)*6
    progress=run_trace(b["claims"],plan)
    open_ro,finish=make_pending_hooks(aws,frame_bytes,
        traced_native(progress,"context",n.validated_context),
        traced_native(progress,"scope",lambda p,s,w,ss,t:stage.deposit_scope(p,s,w,ss,t,approved)),
        traced_native(progress,"barrier",lambda p,s,r,ss,t:stage.deposit_barrier(p,s,r,ss,t,exact_current_report_pin(p,s,r))),
        traced_native(progress,"witness",lambda p,s,seal,nxt,t:n.conditional_h3(b["courier"],p,s,seal,nxt,t)))
    aws.progress=progress
    result=active(plan,approval,verify_authority=verify_auth,provider=aws,verify_provider=verify_provider,
        open_fenced_ro=open_ro,renew_h2_once=owner_h2_once(n,b["courier"],plan),
        finish_exact=finish,stage_boot_only=lambda p,w:boot_only(p,w,progress),progress=progress,claim_once=lambda run,d,ps:durable_claim(b["claims"],run,d,ps))
    closeout={"retained_private_route_unchanged":result.closeout["retained_route"]==plan["retained_route"]} \
        if "retained_route" in plan else {"temporary_egress_removed":not result.closeout["temporary_rules_present"]}
    return dict(height=result.h3["height"],durable_receipts=len(result.h3["receipt_pins"]),
                stopped=len(result.closeout["targets"]),source_scope=checked["plan_sha"],**closeout)

def cli():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preflight","run"))
    p.add_argument("--private-bundle",type=Path,required=True)
    p.add_argument("--independent-bundle-sha256",required=True)
    a=p.parse_args()
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "use-authenticated-original-interpreter-ISB")
    try:print(json.dumps(operate(a.mode,a.independent_bundle_sha256,a.private_bundle),sort_keys=True))
    except Exception:
        sys.exit("HOLD: exact authority, independent provider proof, native preflight, or closeout was not verified.")

if __name__=="__main__":cli()
