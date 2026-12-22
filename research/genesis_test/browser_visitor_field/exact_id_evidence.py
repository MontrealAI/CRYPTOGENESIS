"""Signer-free persisted exact-ID evidence. No transport, mount, or write entry point."""
import argparse,hashlib,json,os,re,runpy,sqlite3,stat,sys,time
from contextlib import closing
from pathlib import Path

WAL_SOURCE="9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70"
SEATS=("seat-a","seat-b","seat-c","seat-d")
RT="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
CAP=3<<20
def H(b): return hashlib.sha256(b).hexdigest()
def need(test):
    if not test: raise ValueError("exact readback evidence not established")
def pin(x): return type(x) is str and re.fullmatch("[a-f0-9]{64}",x) is not None
def read(path, limit, expected=None, *, private=True):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        st=os.fstat(f.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid()
             and (not private or not st.st_mode&0o077) and 0<st.st_size<=limit)
        b=f.read(limit+1)
    need(len(b)==st.st_size and (expected is None or pin(expected) and H(b)==expected))
    return b
def stock_wal(path):
    # Compile and execute the same exact bytes just verified, not a second read.
    b=read(path,1<<20,WAL_SOURCE,private=False)
    ns={"__file__":str(path),"__name__":"qualified_sql_snapshot_only"}
    exec(compile(b,str(path),"exec"),ns)
    return ns["sql_snapshot"],ns["private_existing"]

def reference(cfg,roster,p,plan_digest,g1,g2,retained,renewed=None,third=None,third_cp=None,*,crypto):
    from cryptogenesis import history,ledger,submission
    from cryptogenesis.codec import canonical,loads
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger
    from h2_restore_readback import verify_h2,_checkpoint
    need(set(p)=={"schema","query_id","h2_pins","renewed_sha256","h3"}
         and p["schema"]=="community-00001-exact-id-observation/1" and pin(p["query_id"]) and pin(plan_digest))
    pins=p["h2_pins"]; txid=p["query_id"]
    need(set(roster)>=set(SEATS) and cfg["chain"]==pins["chain"] and cfg["pin"]==pins["witness_policy_pin"])
    need(type(cfg["policy"]["witness_threshold"]) is int and cfg["policy"]["witness_threshold"]==2
         and len(cfg["policy"]["witnesses"])==3)
    history.require_dual_family_witnesses(cfg["policy"])
    genesis=StandardNativeLedger(cfg["genesis"],crypto)
    cap=genesis.round_envelope_budget
    seals=[loads(r,max_bytes=cap) for r in (g1,g2)]
    prior_seal_hash=H(canonical(seals[1],max_bytes=cap))
    def cp(raw): return _checkpoint(loads(raw,max_bytes=CAP),pins["h2_previous_txid"],prior_seal_hash)
    need((renewed is None)==(p["renewed_sha256"] is None))
    verify_h2(cfg["genesis"],cfg["policy"],crypto,pins,g1,g2,retained,renewed,p["renewed_sha256"],
              now=None if renewed is None else cp(renewed)["statement"]["issued_at"])
    heads=[verify_certified(genesis,seals[0])]
    heads.append(verify_certified(heads[0],seals[1]))
    observed_at=int(time.time())
    def anchor(proof, previous=None, height=2):
        issued=proof["statement"]["issued_at"]
        need(type(issued) is int and 0<issued<=observed_at and len(proof["approvals"])==2)
        return history.authenticate(cfg["policy"],cfg["pin"],proof,at_unix=proof["statement"]["issued_at"],
                                    minimum_height=height,previous=previous,backend=crypto)
    cps=[cp(retained)]
    last,_=anchor(cps[0])
    if renewed is not None:
        cps.append(cp(renewed));last,_=anchor(cps[-1],last)
    known={H(canonical(v,max_bytes=CAP)):2 for v in cps}
    want3=p["h3"]
    need((want3 is None)==(third is None)==(third_cp is None))
    if want3 is not None:
        need(set(want3)=={"seal_sha256","checkpoint_sha256"} and H(third)==want3["seal_sha256"]
             and H(third_cp)==want3["checkpoint_sha256"])
        s=loads(third,max_bytes=cap); cp3=loads(third_cp,max_bytes=CAP)
        b=s["native_block"]; body=b["body"]; prior=heads[1]
        need(len(b["certificate"])==3 and set(b["certificate"])<=set(SEATS) and len(body["transactions"])==1
             and submission.transaction_id(body["transactions"][0])==txid)
        after,keys=anchor(cp3,last,height=3)
        nxt=verify_certified(prior,s,witness_keys=keys)
        need(after["height"]==nxt.height==3 and after["block_id"]==nxt.tip
             and after["state_root"]==nxt.state_commitment() and body["parent_hash"]==prior.tip)
        history._observes_history(keys,after)(nxt,b)
        seals.append(s);heads.append(nxt);known[H(canonical(cp3,max_bytes=CAP))]=3
    blocks=[s["native_block"] for s in seals]
    profile=H(canonical(cfg))
    bindings={n:H(canonical(dict(runtime=RT,seat=n,profile=profile,identity=H(canonical(roster[n]))))) for n in SEATS}
    need(len(set(bindings.values()))==4)
    return dict(plan=plan_digest,id=txid,genesis=canonical(genesis.genesis).decode("ascii"),chain=cfg["chain"],
        profile=profile,known=known,bindings=bindings,cap=cap,
        rows=[(i,ledger.block_id(v["body"]),H(canonical(v,max_bytes=cap)),
               int(any(submission.transaction_id(w)==txid for w in v["body"]["transactions"])))
              for i,v in enumerate(blocks,1)])

def observe_copy(root,n,r,sql_snapshot,owned):
    """Caller verifies host provenance and frozen read-only fence (or disposable test)."""
    from cryptogenesis import ledger,submission
    from cryptogenesis.codec import canonical,loads,digest
    need(n in SEATS)
    p=root/n; local=p/"local"; device=root.stat().st_dev
    def local_owned(path,kind):
        need(owned(path,kind).st_dev==device)
    for v in (root,p,local): local_owned(v,stat.S_ISDIR)
    def marker(name,limit=256):
        f=root/name;local_owned(f,stat.S_ISREG);return loads(read(f,limit))
    def present(path): return os.path.lexists(path)
    need(marker("binding.json")==marker("consumed.json")==r["bindings"][n])
    floor=marker("floor.json");need(floor in r["known"])
    def opened(path):
        local_owned(path,stat.S_ISREG)
        db=sql_snapshot(path)
        try: db.execute("PRAGMA trusted_schema=OFF")
        except BaseException: db.close();raise
        return db
    with closing(opened(local/"ledger.sqlite3")) as db:
        meta=db.execute("SELECT key,value FROM metadata LIMIT 3").fetchall()
        need(len(meta)==2 and dict(meta)=={"genesis":r["genesis"],"validator":n})
        rows=db.execute("SELECT height,id,data FROM blocks ORDER BY height LIMIT 4").fetchall()
        need([row[0] for row in rows] in ([1,2],[1,2,3]))
        votes=db.execute("SELECT height FROM votes ORDER BY height LIMIT 5").fetchall()
        need(len(votes)<=len(rows)+1 and len(votes)==len(set(votes))
             and all(type(h) is int and 1<=h<=len(rows)+1 for h, in votes))
    observed=[]
    for i,tip,raw in rows:
        block=loads(raw.encode("ascii"),max_bytes=r["cap"])
        need(canonical(block,max_bytes=r["cap"]).decode("ascii")==raw and ledger.block_id(block["body"])==tip
             and block["body"]["height"]==i and block["body"]["chain_id"]==r["chain"])
        if i>1: need(block["body"]["parent_hash"]==rows[i-2][1])
        observed.append((i,tip,H(raw.encode("ascii")),
                        int(any(submission.transaction_id(x)==r["id"] for x in block["body"]["transactions"]))))
    need(observed[:2]==r["rows"][:2])
    queue="empty"
    with closing(opened(p/"pending.db")) as db:
        need(db.execute("SELECT slot,id FROM chain LIMIT 2").fetchall()==[(1,r["chain"])])
        items=db.execute("SELECT id,actor,nonce,envelope FROM pending LIMIT 2").fetchall()
        need(len(items)<=1)
        if items:
            queue_key,actor,nonce,body=items[0]; wire=bytes(body); item=loads(wire,max_bytes=r["cap"])
            need(canonical(item,max_bytes=r["cap"])==wire and item["body"]["actor"]==actor
                 and item["body"]["nonce"]==nonce and item["body"]["chain_id"]==r["chain"]
                 and digest("unified-live-transfer-v1",item)==queue_key)
            queue="exact-id" if submission.transaction_id(item)==r["id"] else "other"
    head=len(observed); active=present(root/"active.json")
    if active: need(type(marker("active.json")) is int and marker("active.json")==head+1)
    next_round=False
    for f in p.glob("round-*"):
        m=re.fullmatch(r"round-([1-4])\.db(?:-wal|-shm|-journal)?",f.name)
        need(m is not None and int(m[1])<=head+1)
        local_owned(f,stat.S_ISREG)
        if f.name.endswith(("-wal","-shm","-journal")):
            # This reconciler deliberately does not authenticate a round DB.
            # Its sidecars cannot support a positive finding either.
            next_round=True
        if int(m[1])>head: next_round=True
    unobserved=active or next_round or any(h>head for h, in votes)
    need(r["known"][floor]<=head)
    return dict(schema="community-00001-exact-id-seat/1",seat=n,plan=r["plan"],id=r["id"],binding=r["bindings"][n],
        profile=r["profile"],chain=r["chain"],rows=[list(k) for k in observed],floor=floor,queue=queue,
        round="unobserved" if unobserved else "clear")

def compare(r, reports):
    need(set(reports)==set(SEATS))
    baseline=[list(x) for x in r["rows"]]
    observed=[]
    for n,v in reports.items():
        need(set(v)=={"schema","seat","plan","id","binding","profile","chain","rows","floor","queue","round"}
             and v["schema"]=="community-00001-exact-id-seat/1" and v["seat"]==n and v["id"]==r["id"]
             and v["plan"]==r["plan"] and v["binding"]==r["bindings"][n] and v["profile"]==r["profile"]
             and v["chain"]==r["chain"] and v["floor"] in r["known"] and v["rows"][:2]==baseline[:2]
             and len(v["rows"]) in (2,3) and v["queue"] in ("empty","exact-id","other")
             and v["round"] in ("clear","unobserved") and r["known"][v["floor"]]<=len(v["rows"]))
        for i,tip,block_hash,match in v["rows"]:
            need(type(i) is int and type(tip) is str and re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}",tip)
                 and pin(block_hash) and type(match) is int and match in (0,1))
        need([x[0] for x in v["rows"]]==list(range(1,len(v["rows"])+1)))
        if len(baseline)==3: need(v["rows"]==baseline[:len(v["rows"])])
        observed.append(v)
    h3_views={tuple(v["rows"][2]) for v in observed if len(v["rows"])==3}
    need(len(h3_views)<=1)
    exact_pending=sum(v["queue"]=="exact-id" for v in observed)
    ledger_presence=sum(any(x[3] for x in v["rows"]) for v in observed)
    same_rows=all(v["rows"]==observed[0]["rows"] for v in observed)
    same_floor=all(v["floor"]==observed[0]["floor"] for v in observed)
    clean=all(v["queue"]=="empty" and v["round"]=="clear" for v in observed)
    rows=observed[0]["rows"]
    authority=rows==baseline[:len(rows)] and r["known"][observed[0]["floor"]]==len(rows)
    status="Unknown"
    if same_rows and same_floor and clean and authority:
        if ledger_presence==4: status="Finalized"
        elif ledger_presence==0 and len(rows)==2 and len(baseline)==2: status="AbsentFromVerifiedStores"
        # H3 isn't included in this claim of absence: preserve the exact unresolved grant.
    elif not any(v["queue"]=="other" for v in observed) and (exact_pending or
         (0<ledger_presence<4 and all(v["rows"]==baseline[:len(v["rows"])] for v in observed))):
        status="PendingOrPartial"
    return dict(schema="community-00001-exact-id-verdict/1",id=r["id"],status=status,
                observed_seats=4,exact_pending_seats=exact_pending,ledger_match_seats=ledger_presence,
                same_rows=same_rows,same_floor=same_floor,all_clear=clean,resubmit_authorized=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("observe","compare"))
    for n in ("kit","stock_controller","wal_source","review","stage","plan"):
        p.add_argument(n,type=Path)
    p.add_argument("plan_sha");p.add_argument("location",type=Path)
    p.add_argument("seat_or_pins")
    p.add_argument("report_pins_sha",nargs="?")
    a=p.parse_args()
    try:
        sys.path[:0]=[str(a.stock_controller),str(Path(__file__).resolve().parent)]
        import reconcile_guest
        stock=reconcile_guest.load_stock(a.kit)
        from field_driver import read_review
        from cryptogenesis.codec import loads
        md,g,wp,roster=read_review(a.review)
        cfg=stock["commission"](roster)
        need(md["runtime"]==RT and md["chain_id"]==cfg["chain"] and md["witness_policy_pin"]==cfg["pin"]
             and cfg["genesis"]==g and cfg["policy"]==wp)
        plan=loads(read(a.plan,65536,a.plan_sha))
        h=plan["h2_pins"]
        def b(n,d): return read(a.stage/n,CAP,d)
        def optional(n,d): return None if d is None else b(n,d)
        third=plan["h3"] or {}
        ref=reference(cfg,roster,plan,a.plan_sha,b("h1-seal.json",h["h1_raw_sha256"]),
            b("h2-seal.json",h["h2_raw_sha256"]),b("retained.json",h["h2_retained_sha256"]),
            optional("renewed.json",plan["renewed_sha256"]),optional("h3-seal.json",third.get("seal_sha256")),
            optional("h3-checkpoint.json",third.get("checkpoint_sha256")),crypto=stock["c"])
        need(ref["bindings"]==md["seat_bindings"])
        if a.mode=="observe":
            mount=a.location
            need(a.report_pins_sha is None and mount==mount.resolve(strict=True) and mount.is_mount()
                 and os.statvfs(mount).f_flag & os.ST_RDONLY)
            snap,owned=stock_wal(a.wal_source)
            result=observe_copy(mount/"community-00001-live",a.seat_or_pins,ref,snap,owned)
        else:
            pins=loads(read(Path(a.seat_or_pins),16384,a.report_pins_sha))
            need(pin(a.report_pins_sha) and set(pins)==set(SEATS) and len(set(pins.values()))==4)
            result=compare(ref,{n:loads(read(a.location/(n+".json"),16384,pins[n])) for n in SEATS})
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,KeyError,TypeError,AttributeError,OSError,sqlite3.Error):
        sys.exit("HOLD: authoritative readback missing or not verifiable; no resubmission decision.")

if __name__=="__main__": main()
