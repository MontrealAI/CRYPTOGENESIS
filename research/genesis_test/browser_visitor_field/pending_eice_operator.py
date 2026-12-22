"""Pending-only preflight/start/STOP envelope. No AWS SDK or CLI is invoked here.

Trusted provider/authority and stock callbacks must be explicitly wired by
the sole controller. The default entry point is a mutation-free plan check.
"""
from contextlib import ExitStack
from dataclasses import dataclass
from copy import deepcopy
import hashlib,json,os,re,secrets,stat,sys,time
from pathlib import Path

SEATS=("seat-a","seat-b","seat-c","seat-d")
PURPOSE="resume-original-pending-H2-to-H3-only"
ACTION={"approve":"pending-only-h3","original_write":True,"existing_validators":4,
        "fresh_h2_witness":True,"conditional_h3_witness":True,"admit":False,
        "new_payment":False,"gateway":False,"new_genesis":False,"public":False,
        "additional_instances":False,"incremental_cents":0}

class Hold(RuntimeError): pass

def need(v,code):
    if not v:raise Hold(code)

def native_tip(value):
    """Exact v3.3.3 block ID (not a SHA-256 artifact/transaction pin)."""
    return type(value) is str and re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}",value) is not None

def pin(v):
    return type(v) is str and re.fullmatch(r"[0-9a-f]{64}",v) is not None

def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                        allow_nan=False).encode("ascii")).hexdigest()

def exact(v,fields,code):
    need(type(v) is dict and set(v)==set(fields),code)
    return v

def inspect_plan(plan):
    retained="retained_route" in plan
    exact(plan,("purpose","run","runtime","parent","pending","gateway","seats",
                "stop_control","cleanup_control","not_before","latest_stop")+(("retained_route",) if retained else ()),
          "bad-plan-shape")
    if retained:
        need(pin(plan["retained_route"]) and plan["cleanup_control"] is None,"bad-retained-route-pin")
    else:need(pin(plan["cleanup_control"]),"bad-cleanup-pin")
    need(plan["purpose"]==PURPOSE and native_tip(plan["parent"]) and all(pin(plan[k]) for k in (
         "run","runtime","pending","gateway","stop_control")),"bad-plan-pins")
    need(type(plan["not_before"]) is type(plan["latest_stop"]) is int and
         0<plan["not_before"]<plan["latest_stop"],"bad-approved-window")
    seats=exact(plan["seats"],SEATS,"not-exact-four-seats")
    for n in SEATS:
        r=exact(seats[n],("host","volume","host_fingerprint","binding","journal"),"invalid-seat-map")
        need(all(pin(x) for x in r.values()),"bad-seat-pin")
    for k in ("host","volume","host_fingerprint","binding"):
        need(len({r[k] for r in seats.values()})==4,"not-four-distinct-original-bindings")
    need(plan["gateway"] not in {r["host"] for r in seats.values()},"gateway-collides-with-validator")
    return {"purpose":PURPOSE,"plan_sha":digest(plan),"seats":4,"can_activate":False}

def verify_readback(plan,binding,challenge,phase,started,now):
    retained="retained_route" in plan
    exact(binding,("challenge","plan_sha","observed_at","budget_cents","targets","gateway",
                  "stop_control","cleanup_control","temporary_rules_present","stop_armed",
                  "cleanup_armed","stop_complete_by","cleanup_complete_by")+(("retained_route",) if retained else ()),
          "bad-provider-readback")
    need(binding["challenge"]==challenge and binding["plan_sha"]==digest(plan)
         and type(binding["observed_at"]) is int and started<=binding["observed_at"]<=now
         and type(binding["budget_cents"]) is int and binding["budget_cents"]==0,
         "provider-readback-not-fresh-bound-or-covered")
    need(binding["gateway"]=={"host":plan["gateway"],"state":"stopped"},"gateway-not-confirmed-stopped")
    need(binding["stop_control"]==plan["stop_control"] and binding["cleanup_control"]==plan["cleanup_control"]
         and type(binding["stop_complete_by"]) is int and binding["stop_complete_by"]<=plan["latest_stop"],
         "provider-stop-or-cleanup-not-pinned")
    expected_state={"preflight":"stopped","started":"running","closed":"stopped"}[phase]
    targets=exact(binding["targets"],SEATS,"missing-exact-provider-seat")
    for seat,n in targets.items():
        s=plan["seats"][seat]
        need(n=={"host":s["host"],"volume":s["volume"],"host_fingerprint":s["host_fingerprint"],
                 "binding":s["binding"],"state":expected_state},"original-provider-readback-disagrees")
    if retained:
        need(binding["retained_route"]==plan["retained_route"] and binding["temporary_rules_present"] is False
             and binding["cleanup_armed"] is False and binding["cleanup_complete_by"] is None
             and binding["stop_armed"] is (phase!="closed"),
             "preexisting-route-is-not-temporary")
    else:
        need(type(binding["cleanup_complete_by"]) is int and binding["cleanup_complete_by"]<=plan["latest_stop"],
             "provider-cleanup-not-pinned")
    if phase!="closed":
        need(binding["stop_armed"] is True and now<binding["stop_complete_by"]
             and (retained or binding["cleanup_armed"] is True and now<binding["cleanup_complete_by"]),
             "independent-stop-or-rollback-not-ready")
    else:
        need(binding["temporary_rules_present"] is False and binding["observed_at"]<=plan["latest_stop"],
             "temporary-access-removal-or-deadline-unconfirmed")
    return binding

def _read(provider,verify_provider,plan,phase,clock):
    challenge=secrets.token_hex(32)
    started=int(clock())
    evidence=provider.read_only(deepcopy(plan),challenge)
    # This is the existing independently authenticated provider evidence
    # boundary, not a Boolean claimed by the provider JSON itself.
    document=verify_provider(evidence,challenge,phase)
    return verify_readback(plan,document,challenge,phase,started,int(clock()))

def preflight(plan,provider=None,verify_provider=None,*,clock=time.time):
    result=inspect_plan(plan)
    if provider is not None:
        need(callable(verify_provider),"provider-authentication-required")
        _read(provider,verify_provider,plan,"preflight",clock)
        result.update(provider_checked=True)
    return result

@dataclass(frozen=True)
class Outcomes:
    h3:dict
    closeout:dict

def active(plan,approval_bytes,*,verify_authority,provider,verify_provider,
           open_fenced_ro,renew_h2_once,finish_exact,claim_once,stage_boot_only=None,clock=time.time,
           progress=lambda phase,seat=None:None):
    """Requires existing external authority; no invocation by preflight alone."""
    plan=deepcopy(plan)
    inspect_plan(plan)
    # Cannot be replaced by provider readiness or the prior diagnostic consent.
    need(type(approval_bytes) is bytes and len(approval_bytes)>0,"external-owner-approval-required")
    proof=verify_authority(approval_bytes)
    exact(proof,("plan_sha","approval","not_before","expires","decision"),"wrong-external-approval-shape")
    need(proof["plan_sha"]==digest(plan) and pin(proof["decision"])
         and digest(proof["approval"])==digest(ACTION) and type(proof["not_before"]) is type(proof["expires"]) is int
         and proof["not_before"]==plan["not_before"] and proof["expires"]==plan["latest_stop"],
         "external-approval-does-not-cover-this-exact-run")
    deadline=plan["latest_stop"]
    def window():
        need(plan["not_before"]<=int(clock())<deadline,"external-approval-window-closed")
    need(callable(stage_boot_only),"exact-boot-only-installer-must-be-bound-before-start")
    window()
    _read(provider,verify_provider,plan,"preflight",clock)
    window()
    # Persist the one-use controller decision (outside working/guest state).
    # If interrupted or ambiguous after this line, never start this run again.
    claim_once(plan["run"],proof["decision"],proof["plan_sha"])
    def note(phase,seat=None):
        try:progress(phase,seat)
        except Exception:pass # Diagnostics are never authority and must not break STOP.
    retained=None
    phase="claim"
    try:
        note("activation-claimed")
        phase="start"
        window()
        note("provider-start-enter")
        provider.start_existing_exact(deepcopy(plan))
        note("provider-start-return")
        phase="started-readback"
        note("started-dual-readback-enter")
        _read(provider,verify_provider,plan,"started",clock)
        note("started-dual-readback-pass")
        phase="boot"
        window()
        note("boot-cohort-enter")
        reports=stage_boot_only(deepcopy(plan),window)
        exact(reports,SEATS,"incomplete-exact-boot-stage")
        for n in SEATS:
            expected={"mode":"root-only-staged","seat":n,"stock_inventory":1448,
                      "original_mutation":False,"AWS":False,"activation":False}
            need(json.dumps(reports[n],sort_keys=True)==json.dumps(expected,sort_keys=True),
                 "unverified-exact-boot-stage")
        note("boot-cohort-pass")
        phase="ro"
        window()
        with ExitStack() as ends:
            sessions={}
            for n in SEATS:
                window()
                session=ends.enter_context(open_fenced_ro(deepcopy(plan),n,window))
                need(session.identity==plan["seats"][n],"cannot-confirm-original-device-fence")
                sessions[n]=session
                note("guest-ro-pass",n)
            phase="owner-h2"
            # Ubuntu owner handoff is a real dependency; never manufacture a
            # renewal or reuse an expired proof. Passed only to stock logic.
            window()
            sealed=renew_h2_once(deepcopy(plan),sessions.copy(),window)
            need(type(sealed) is bytes and bool(sealed),"fresh-H2-witness-not-delivered")
            note("owner-h2-pass")
            phase="native-finish"
            window()
            retained=finish_exact(deepcopy(plan),sessions.copy(),sealed,window)
            exact(retained,("height","parent","pending","receipt_pins","checkpoint_pin","seal_pin"),"incomplete-H3")
            need(type(retained["height"]) is int and retained["height"]==3
                 and retained["parent"]==plan["parent"] and retained["pending"]==plan["pending"]
                 and type(retained["receipt_pins"]) is dict and set(retained["receipt_pins"])==set(SEATS)
                 and len(set(retained["receipt_pins"].values()))==4
                 and all(pin(x) for x in (*retained["receipt_pins"].values(),retained["checkpoint_pin"],retained["seal_pin"])),
                 "finish-is-not-exact-witnessed-four-receipt-H3")
            note("native-finish-pass")
    except BaseException:
        note("hold-"+phase)
        raise
    finally:
        # Use the established scoped STOP + exact temporary-rule removal path.
        # It runs even if Start was ambiguous, the owner proof was withheld,
        # or a stream could not close. The independent schedules remain armed
        # until authenticated STOP/readback; do not recreate or convert clocks.
        note("stop-enter")
        try:provider.stop_existing_exact_and_cleanup(deepcopy(plan))
        except Exception:note("stop-request-unconfirmed") # Independent closeout decides.
        else:note("stop-call-return")
        note("closed-readback-enter")
        try:closeout=_read(provider,verify_provider,plan,"closed",clock)
        except BaseException:
            note("hold-closed-readback")
            raise
        else:note("closed-dual-readback-pass")
    return Outcomes(retained,closeout)

def durable_claim(private_directory,run,decision,plan_sha):
    """Exact persistent no-reopen claim; callback is bound before active()."""
    p=Path(private_directory);st=p.lstat()
    need(p.is_absolute() and p.resolve()==p and stat.S_ISDIR(st.st_mode)
         and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700
         and all(pin(x) for x in (run,decision,plan_sha)),"unsafe-operator-claim-directory")
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        q=os.fstat(fd)
        need((q.st_dev,q.st_ino)==(st.st_dev,st.st_ino),"operator-claim-directory-changed")
        name="pending-field-"+run+".json"
        f=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(f,"wb") as w:
            w.write((json.dumps({"run":run,"decision":decision,"plan_sha":plan_sha},
                               sort_keys=True,separators=(",",":"))+"\n").encode("ascii"))
            w.flush();os.fsync(w.fileno())
        os.fsync(fd)
    finally:os.close(fd)

def main():
    if len(sys.argv)!=3 or sys.argv[1]!="preflight":
        raise SystemExit("Only the non-mutating `preflight /path/to/plan.json` CLI is exposed.")
    with Path(sys.argv[2]).open("rb") as f:
        data=f.read(65537)
    need(len(data)<=65536,"oversize-preflight-plan")
    print(json.dumps(preflight(json.loads(data)),sort_keys=True))

if __name__=="__main__":main()
