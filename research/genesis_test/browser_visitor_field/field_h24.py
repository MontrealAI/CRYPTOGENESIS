"""Private file queue only. No AWS client, signer, listener, or public promotion."""
import argparse, os, re, stat, sys, time
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path

def req(b,s):
    if not b: raise ValueError(s)

def private(p):
    req(not p.is_symlink() and p.is_dir() and p.resolve()==p
        and p.stat().st_uid==os.geteuid() and stat.S_IMODE(p.stat().st_mode)==0o700,"private directory")
    return p

def raw(p, limit, pin=None):
    with os.fdopen(os.open(p,os.O_NOFOLLOW|os.O_NONBLOCK|os.O_RDONLY),"rb") as f:
        s=os.fstat(f.fileno())
        req(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and not s.st_mode&0o077
            and 0<s.st_size<=limit,"private regular input")
        b=f.read(limit+1)
        req(len(b)==s.st_size and (pin is None or sha256(b).hexdigest()==pin),"input byte pin")
        return b

def wait_file(p, clock, deadline, pause=time.sleep):
    while True:
        req(clock()<deadline,"step expired; reconcile ID, no restart")
        if os.path.lexists(p): return p
        pause(.2)

def coord(root, source, old, kit, config_path, config_pin):
    for p in (root,source,old,kit): req(p.is_absolute() and p.resolve()==p,"absolute trusted path")
    private(root)
    sys.path[:0]=[str(Path(__file__).resolve().parent),str(source),str(old)]
    import reconcile_guest
    a=reconcile_guest.load_stock(kit)
    from cryptogenesis import history, wallet, submission
    from cryptogenesis.codec import canonical, loads
    from guarded_h2_round import GuardedRound, guarded_stdio_seats, SEATS
    from owner_exchange import witness_request,owner_witness,grant_request_id,grant_response,hex64
    from h2_restore_readback import verify_h2,_checkpoint
    from private_h2_h4_run import Run,pin
    from field_driver import read_review
    from qualification.unified_network import verify_certified
    cfg=loads(raw(config_path,65536,config_pin))
    req(set(cfg)=={"schema","approval_reference","run_plan","run_plan_pin","grant_scope",
        "restore_approval_sha","review_sha","restore_decision_sha","environment_sha","stage","owner_run_id"}
        and cfg["schema"]=="community-00001-private-file-driver/1"
        and isinstance(cfg["approval_reference"],str) and cfg["approval_reference"]
        and hex64(cfg["owner_run_id"]),"config shape")
    control_dir=private(root/"control")
    inputs=private(root/"inputs")
    inbox=private(root/"inbox")
    out=private(root/"outbox")
    p=cfg["run_plan"]
    req(pin(p)==cfg["run_plan_pin"],"run plan pin")
    def document(path,cap=65536,hash_=None): return loads(raw(path,cap,hash_),max_bytes=cap)
    def clock():
        req(not os.path.lexists(control_dir/"STOP"),"operator stopped; no automatic recovery")
        return time.time()
    def env():
        e=document(control_dir/"active.json",hash_=cfg["environment_sha"])
        req(all(e.get(k) is True for k in ("stop_cleanup_armed","cash_increment_zero","private_https_authenticated")),
            "independent active evidence must be affirmative")
        return e
    e=env()
    req(e["confirmed_reference"]==cfg["approval_reference"] 
        and e["plan_pin"]==cfg["run_plan_pin"] and e["deadline_utc"]==p["deadline_utc"]
        and len(e["covered"])==5 and set(e["covered"])==set(p["seats"]+[p["gateway"]]),
        "operator authority, deadline or exact five-target scope differs")
    review=inputs/"review.zip"
    raw(review,131072,cfg["review_sha"])
    reviewed,g,wp,roster=read_review(review)
    conf=a["commission"](roster)
    req(conf["genesis"]==g and conf["policy"]==wp and reviewed["chain_id"]==p["chain"],"review chain")
    approval=document(inputs/"restore-approval.json",hash_=cfg["restore_approval_sha"])
    req(approval["reference"]==cfg["approval_reference"] and approval["review_sha256"]==cfg["review_sha"]
        and approval["not_before"]<=clock()<approval["guest_stop"]<approval["aws_stop"]<=p["deadline_utc"]
        and p["deadline_utc"]-approval["not_before"]<=7200,"approval differs or inactive")
    deadline=approval["guest_stop"]
    decision=raw(inputs/"restore-decision.json",65536,cfg["restore_decision_sha"])
    dec=loads(decision)
    ids={n:a["digest"](roster[n]) for n in SEATS}
    req(dec["stop_at"]==deadline and dec["profile"]==a["digest"](conf)
        and {n:dec["seats"][n]["identity"] for n in SEATS}==ids,"channel identity or cutoff drift")
    req(e["targets_sha256"]==approval["targets_sha256"],"active target mismatch")
    target=raw(inputs/"targets.json",65536,approval["targets_sha256"])
    hosts=loads(target)
    req(set(hosts)==set(SEATS) and {hosts[n]["instance"] for n in SEATS}==set(p["seats"]),"AWS/seat map")
    stage=private(Path(cfg["stage"]))
    channel=stage/"cloud-resume-channel.sh"
    for n in SEATS:
        req(dec["seats"][n]["preflight_argv"]==[str(channel),n,"verify"]
            and dec["seats"][n]["seat_argv"]==[str(channel),n,"serve"],"unreviewed argv")
    raw(channel,65536,e["channel_sha256"])
    pins=approval["h2_pins"]
    h1,h2,oldcp,fresh=[raw(inputs/name,3<<20,pin_) for name,pin_ in [
        ("h1-seal.json",pins["h1_raw_sha256"]),("h2-seal.json",pins["h2_raw_sha256"]),
        ("retained.json",pins["h2_retained_sha256"]),("renewed.json",approval["renewed_sha256"])]]
    verified=verify_h2(g,wp,a["c"],pins,h1,h2,oldcp,fresh,approval["renewed_sha256"],now=int(clock()))
    req(verified["valid_until"]>deadline and verified["tip"]==p["floor_tip"],"renewed H2 window or tip")
    seals=[loads(h1),loads(h2)]
    seal_pin=sha256(canonical(seals[-1])).hexdigest()
    cp_old=_checkpoint(loads(oldcp),pins["h2_previous_txid"],seal_pin)
    cp_new=_checkpoint(loads(fresh),pins["h2_previous_txid"],seal_pin)
    parent_anchor,_=history.authenticate(wp,conf["pin"],cp_old,at_unix=cp_old["statement"]["issued_at"],
                                        minimum_height=2,backend=a["c"])
    anchor,keys=history.authenticate(wp,conf["pin"],cp_new,at_unix=int(clock()),minimum_height=2,
                                      previous=parent_anchor,backend=a["c"])
    genesis=a["StandardNativeLedger"](g,a["c"])
    first=verify_certified(genesis,seals[0])
    head=verify_certified(first,seals[1])
    tips={1:first.tip,2:head.tip}
    receipts={}
    rowmap=lambda x:{**x,"persisted":[hosts[n]["instance"] for n in x["persisted"]]}
    req(not any(inbox.iterdir()) and not any(out.iterdir()) and not os.path.lexists(root/"native")
        and not os.path.lexists(root/"journal"),"start needs unused private run; never resume a partial attempt")
    wallet.write_json(root/"start-claimed.json",{"config_sha":config_pin,"tip":head.tip})
    run=Run(root/"journal",p,cfg["run_plan_pin"],cfg["grant_scope"],env,lambda:head,
            tips.__getitem__,receipts.__getitem__,clock=clock)
    run.accept_h2_renewal(lambda:verified)
    with ExitStack() as stack:
        channels=guarded_stdio_seats(decision,cfg["restore_decision_sha"],reviewed,str(stage),stack,head.round_envelope_budget)
        guarded=GuardedRound(root/"native",channels,ids,dec["profile"],pins["genesis_digest"],deadline,clock=clock)
        run.accept_h2_restore(lambda:rowmap(guarded.restore_h2(head,roster,cp_old,cp_new)))
        def export(height,cp,verify_row=None):
            # Manifest written last; gateway consumes ONLY the pinned complete manifest.
            batch=out/f"h{height}"
            batch.mkdir(mode=0o700)
            files={"checkpoint.json":cp,**{f"seal-{j}.json":s for j,s in enumerate(seals,1)}}
            if verify_row is not None:
                txid=verify_row["id"]
                files["settlement.json"]=submission.browser_settlement(head,cp,
                    lambda h: seals[h-1]["native_block"]["body"],txid)
            for name,value in files.items(): wallet.write_json(batch/name,value,max_bytes=3<<20)
            wallet.write_json(batch/"manifest.json",{"chain":head.chain_id,"height":height,"tip":head.tip,
                "files":{n:sha256((batch/n).read_bytes()).hexdigest() for n in files}})
        export(2,cp_new)
        def take(name):
            marker=wait_file(inbox/(name+".step.json"),clock,deadline)
            m=document(marker)
            req(set(m)=={"schema","config_sha","artifact_sha"} and m["schema"]=="community-00001-private-step/1"
                and m["config_sha"]==config_pin,"step approval does not bind run")
            return raw(inbox/(name+".json"),3<<20,m["artifact_sha"])
        browser=take("grant-request")
        request=out/"grant-request.json"
        request_id=run.stage_browser_grant(browser,request)
        owner_run_id=cfg["owner_run_id"]
        grant_ref=grant_request_id(owner_run_id,request_id,raw(request,262144),loads,canonical)
        wallet.write_json(out/"grant-request-id.json",grant_ref)
        browser_id=loads(browser)["id"]
        signed=take("signed-grant")
        signed_path=root/"signed-grant.json"
        wallet.write_json(signed_path,grant_response(signed,request_id,raw(request,262144),loads,canonical),max_bytes=3<<20)
        def offer(w):
            item=loads(w)
            txid=submission.transaction_id(item)
            who=item["body"]["payload"]["account"] if head.height==2 else item["body"]["actor"]
            next_state,seal=guarded.offer_exact(head,w,txid,who,keys)
            height=head.height+1
            seal_path=out/f"seal-{height}.json"
            wallet.write_json(seal_path,seal,max_bytes=head.round_envelope_budget)
            seal_raw=raw(seal_path,head.round_envelope_budget+1)
            rq=witness_request(owner_run_id,height,head.tip,txid,seal_raw,loads,canonical)
            wallet.write_json(out/f"witness-{height}-request.json",rq)
            pending.append((txid,seal,next_state.tip,rq,seal_raw))
        def complete(height):
            nonlocal head,anchor,keys
            req(len(pending)==1,"no exact offer; reconcile only")
            txid,seal,next_tip,rq,seal_raw=pending.pop()
            witness=owner_witness(take("witness-h"+str(height)),owner_run_id,height,next_tip,loads,canonical,
                                  request=rq,seal_raw=seal_raw)
            new,anch,row=guarded.accept_witnessed(head,seal,witness,wp,conf["pin"],anchor,a["c"],txid)
            verify_row=rowmap(row)
            (run.accept_h3 if height==3 else run.accept_h4)(lambda:verify_row)
            head,anchor=new,anch
            _,keys=history.authenticate(wp,conf["pin"],witness["checkpoint"],at_unix=int(clock()),
                                         minimum_height=height,backend=a["c"])
            tips[height]=head.tip
            receipts[txid]=verify_row
            seals.append(seal)
            export(height,witness["checkpoint"],verify_row)
        pending=[]
        run.grant_once(request,request_id,signed_path,offer)
        complete(3)
        run.publish_browser_status(browser_id,out/"status")
        pay=take("payment")
        run.payment_once(pay,offer)
        complete(4)
        pay_id=submission.transaction_id(loads(pay))
        wallet.write_json(out/"status"/(pay_id+".json"),run.status(pay_id))
    print("H4 FIELD CANDIDATE DURABLE; physical Safari and independent STOP required",flush=True)

def prepare(source, old, kit, input_dir, spec_path, spec_pin):
    """Inert same-floor stage only; no channel invocation or AWS operations."""
    for p in (source,old,kit,input_dir): req(p.is_absolute() and p.resolve()==p,"absolute trusted path")
    private(input_dir)
    sys.path[:0]=[str(Path(__file__).resolve().parent),str(source),str(old)]
    import reconcile_guest
    stock=reconcile_guest.load_stock(kit)
    from cryptogenesis.codec import loads
    from field_driver import read_review
    from prepare_observed_h2 import stage,SOURCES
    spec=loads(raw(spec_path,65536,spec_pin))
    req(set(spec)=={"stage","confirmed_reference","approval_sha","source_paths","source_pins","channel_path","channel_pin"},
        "inert stage spec fields")
    review=input_dir/"review.zip"
    approval=raw(input_dir/"restore-approval.json",65536,spec["approval_sha"])
    a=loads(approval)
    review_raw=raw(review,131072,a["review_sha256"])
    reviewed,g,wp,roster=read_review(review)
    cfg=stock["commission"](roster)
    req(cfg["genesis"]==g and cfg["policy"]==wp,"review differs")
    src={n:Path(x) for n,x in spec["source_paths"].items()}
    matched=Path(__file__).resolve().with_name("h2_restore_readback.py")
    req(set(src)==SOURCES and matched.is_file() and
        sha256(matched.read_bytes()).hexdigest()==spec["source_pins"]["h2_restore_readback.py"],
        "staged guest reader must match corrected bundled stock-bundle parser")
    ch=Path(spec["channel_path"])
    st=Path(spec["stage"])
    req(all(p.is_absolute() and p.resolve()==p for p in [*src.values(),ch,st]),"absolute verified source/stage")
    out=stage(st,approval_raw=approval,approval_sha256=spec["approval_sha"],
          confirmed_reference=spec["confirmed_reference"],target_raw=raw(input_dir/"targets.json",65536,a["targets_sha256"]),
          review_raw=review_raw,reviewed=reviewed,roster=roster,cfg=cfg,stock=stock,
          h1_raw=raw(input_dir/"h1-seal.json",3<<20,a["h2_pins"]["h1_raw_sha256"]),
          h2_raw=raw(input_dir/"h2-seal.json",3<<20,a["h2_pins"]["h2_raw_sha256"]),
          retained_raw=raw(input_dir/"retained.json",3<<20,a["h2_pins"]["h2_retained_sha256"]),
          renewed_raw=raw(input_dir/"renewed.json",3<<20,a["renewed_sha256"]),
          sources=src,source_pins=spec["source_pins"],channel_code=ch,channel_pin=spec["channel_pin"],now=int(time.time()))
    import json
    print(json.dumps(out,sort_keys=True))


def stage_receipts(run, exact_id):
    """Observe local durable boundaries only; does not read or relay any wire data."""
    import json
    req(type(exact_id) is str and re.fullmatch("[0-9a-f]{64}",exact_id),"exact native ID")
    native=private(private(run)/"native")
    seats=tuple("seat-"+c for c in "abcd")
    names=[f"admit-{n}-{step}" for n in seats for step in ("start","ack")]
    names+=["consensus-start",*(f"consensus-{n}-first-frame" for n in seats),
            "seal-received","seal-persisted","first-failure"]
    allowed={"admit","consensus","seal"}
    boundaries={"attempt-began","validated-ack","all-admit-acks","validated-frame",
        "candidate-received","native-seal-file-written","no-validated-response",
        "before-transport","command-write-unconfirmed","reply-read-unconfirmed",
        "reply-decode-failed","unexpected-reply","duplicate-reply","refused-reply",
        "local-anchor-failed","invalid-progress-frame","poll-wait-ended",
        "invalid-native-seal","seal-file-not-confirmed"}
    found=[]
    for stage in ("grant","payment"):
        path=native/(stage+"-admit-claimed.json")
        if not os.path.lexists(path): continue
        claim=json.loads(raw(path,4096))
        if claim["id"]!=exact_id: continue
        req(set(claim)=={"id","parent"} and re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}",claim["parent"]),
            "malformed exact claim")
        folder=native/(stage+"-stage-receipts")
        if not os.path.lexists(folder):
            found.append({"stage":stage,"observed":[]})
            continue
        folder=private(folder)
        rows=[]
        for name in names:
            p=folder/(name+".json")
            if not os.path.lexists(p): continue
            v=json.loads(raw(p,4096))
            req(set(v)=={"schema","id","parent","phase","boundary","seat"}
                and v["schema"]=="community-00001-stage-receipt/1" and v["id"]==exact_id
                and v["parent"]==claim["parent"] and v["phase"] in allowed
                and v["boundary"] in boundaries and v["seat"] in (None,*seats),"malformed stage receipt")
            rows.append({"record":name,"phase":v["phase"],"boundary":v["boundary"],"seat":v["seat"]})
        found.append({"stage":stage,"observed":rows})
    return {"id":exact_id,"receipts":found,"scope":"local-observation-only; not settlement or proof of non-admission"}


def main(argv=None):
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode",required=True)
    f=sub.add_parser("prepare")
    for name in ("source","stock_controller","kit","inputs","spec"): f.add_argument(name,type=Path)
    f.add_argument("spec_sha")
    j=sub.add_parser("owner-h2")
    j.add_argument("kit",type=Path)
    j.add_argument("stock_controller",type=Path)
    j.add_argument("proof",type=Path)
    j.add_argument("proof_sha")
    j.add_argument("run_id")
    j.add_argument("expected_tip")
    s=sub.add_parser("start")
    for name in ("run","source","stock_controller","kit","config"): s.add_argument(name,type=Path)
    s.add_argument("config_sha")
    q=sub.add_parser("step")
    q.add_argument("inbox",type=Path)
    q.add_argument("name",choices=["grant-request","signed-grant","witness-h3","payment","witness-h4"])
    q.add_argument("artifact",type=Path)
    q.add_argument("artifact_sha")
    q.add_argument("config_sha")
    z=sub.add_parser("reconcile")
    z.add_argument("run",type=Path)
    z.add_argument("id")
    evidence=sub.add_parser("receipts")
    evidence.add_argument("run",type=Path)
    evidence.add_argument("id")
    n=p.parse_args(argv)
    os.umask(0o077)
    if n.mode=="owner-h2":
        sys.path[:0]=[str(n.stock_controller),str(Path(__file__).resolve().parent)]
        import reconcile_guest
        reconcile_guest.load_stock(n.kit)
        from cryptogenesis.codec import canonical,loads
        from owner_exchange import owner_witness,CAP
        cp=owner_witness(raw(n.proof,CAP,n.proof_sha),n.run_id,2,n.expected_tip,loads,canonical)
        sys.stdout.buffer.write(canonical(cp,max_bytes=CAP)+b"\n")
        return
    if n.mode=="prepare":
        prepare(n.source,n.stock_controller,n.kit,n.inputs,n.spec,n.spec_sha)
        return
    if n.mode=="start":
        coord(n.run,n.source,n.stock_controller,n.kit,n.config,n.config_sha)
        return
    import json
    if n.mode=="receipts":
        print(json.dumps(stage_receipts(n.run,n.id),sort_keys=True))
        return
    if n.mode=="reconcile":
        req(re.fullmatch("[a-f0-9]{64}",n.id),"exact native ID")
        root=private(n.run)
        journal=private(root/"journal")
        result="Unknown"
        for grade in ("h3","h4"):
            proof=journal/(grade+".json")
            if os.path.lexists(proof) and json.loads(raw(proof,3<<20))["id"]==n.id:
                result="Finalized"
        print(json.dumps({"id":n.id,"status":result},sort_keys=True))
        return
    req(all(re.fullmatch("[a-f0-9]{64}",x) for x in [n.config_sha,n.artifact_sha]),"exact independent digest required")
    inbox=private(n.inbox)
    payload=raw(n.artifact,3<<20,n.artifact_sha)
    def write(name,b):
        fd=os.open(inbox/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f: f.write(b);f.flush();os.fsync(f.fileno())
    write(n.name+".json",payload)
    step=json.dumps({"schema":"community-00001-private-step/1","config_sha":n.config_sha,
                     "artifact_sha":n.artifact_sha},sort_keys=True,separators=(",",":")).encode()
    # Publish the complete marker by hard link from an fsync'd inode.
    marker=n.name+".ready"
    write(marker,step)
    os.link(inbox/marker,inbox/(n.name+".step.json"),follow_symlinks=False)
    fd=os.open(inbox,os.O_DIRECTORY|os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print("PRIVATE STEP DEPOSITED; no submission was performed",flush=True)

if __name__=="__main__":
    try: main()
    except (OSError,KeyError,TypeError,ValueError,TimeoutError,LookupError):
        raise SystemExit("HOLD: coordinator did not complete; preserve claims and reconcile only by exact ID.")
