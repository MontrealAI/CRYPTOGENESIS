"""H2-only guest verifier/stock-stdio entry. Build separately; old files unchanged.

The trusted outer wrapper must authenticate the original host/volume, verify the
stop timer, maintain its part of the local fence, and mount ro for verify and rw
for serve. The module itself has no remote or cloud connection code.
"""
from contextlib import closing
from pathlib import Path
import json, os, re, stat, sys, time

HERE=Path(__file__).resolve().parent
SEATS=("seat-a","seat-b","seat-c","seat-d")


def inspect_retained(path, seat, *, binding, genesis, chain, blocks, stored_floor, snapshot, native_encode, height=2, private_check=None):
    """Use exact reviewed WAL-aware read-only snapshots under mounted seat fence."""
    from cryptogenesis import wallet
    if private_check is None:
        from reconcile import private_existing as private_check
    if (type(height) is not int or height not in (2,3) or len(blocks)!=height
            or [b[0] for b in blocks]!=list(range(1,height+1))):
        raise ValueError("exact certified history is required for the retained floor")
    p=path/seat
    for directory in (path,p,p/"local"):
        private_check(directory,stat.S_ISDIR)
    for name in ("approval.json","vote.json","binding.json","consumed.json","floor.json"):
        private_check(path/name,stat.S_ISREG)
    read=lambda name:wallet._read_regular(path/name,private=True)
    if not read("binding.json")==read("consumed.json")==binding or read("floor.json")!=stored_floor:
        raise ValueError("not the previously enrolled seat at the exact retained floor")
    if (path/"active.json").exists() or (path/"active.json").is_symlink():
        raise ValueError("active native journal requires reconciliation, not restore")
    acceptable={f"round-{n}.db{suffix}" for n in range(1,height+1) for suffix in ("","-wal","-shm","-journal")}
    for file in p.glob("round-*"):
        if file.name not in acceptable:
            raise ValueError("unexpected future native round")
        private_check(file,stat.S_ISREG)
    with closing(snapshot(p/"local/ledger.sqlite3")) as db:
        if dict(db.execute("SELECT key,value FROM metadata"))!={"genesis":native_encode(genesis).decode(),"validator":seat}:
            raise ValueError("unexpected native metadata")
        actual=db.execute("SELECT height,id,data FROM blocks ORDER BY height LIMIT ?",(height+1,)).fetchall()
        if actual!=blocks:
            raise ValueError("certified history bytes or stored tip differ")
        if db.execute("SELECT 1 FROM votes WHERE typeof(height)!='integer' OR height<1 OR height>? LIMIT 1",(height,)).fetchone() is not None:
            raise ValueError("unexpected future vote or partial native store")
    with closing(snapshot(p/"pending.db")) as db:
        if (db.execute("SELECT slot,id FROM chain ORDER BY slot LIMIT 2").fetchall()!=[(1,chain)]
            or db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() is not None):
            raise ValueError("pending queue is not the clean exact chain")
    return {"height":height,"tip":blocks[-1][1],"stored_floor":stored_floor,"pending":0,"active_round":False}


def main(mode, kit, mount, seat, control, plan_sha):
    if mode not in ("verify","serve") or seat not in SEATS or not re.fullmatch(r"[0-9a-f]{64}",plan_sha):
        raise ValueError("outside the reviewed guest restore scope")
    sys.path.insert(0,str(HERE))
    import reconcile_guest as stock
    a=stock.load_stock(kit)
    from cryptogenesis import wallet
    from field_driver import bounded_file, read_review
    from h2_restore_readback import decode, verify_h2, _checkpoint
    from reconcile import sql_snapshot
    path=stock.bind_mount(mount,Path(mount)/"community-00001-live",mode=="serve")
    root=Path(control)
    p=decode(bounded_file(root/"plan.json",65536),plan_sha,65536)
    fields={"seat","stop_at","approval","approval_digest","review_sha256","profile","h2_pins","renewed_sha256"}
    if (set(p)!=fields or p["seat"]!=seat or type(p["stop_at"]) is not int
        or not 0<p["stop_at"]-int(time.time())<=7200 or p["review_sha256"]!=stock.REVIEW):
        raise ValueError("wrong exact H2 guest plan or approved window")
    md,g,wp,roster=read_review(root/"review.zip",stock.REVIEW)
    cfg=a["commission"](roster)
    d=a["digest"]
    binding=d(dict(runtime=stock.RUNTIME,seat=seat,profile=d(cfg),identity=d(roster[seat])))
    approval=dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",seat=seat,
            runtime=stock.RUNTIME,binding=binding,mode="restore",capacity=g["validator_capacity"],
            genesis_sha256=stock.GENESIS,chain_id=cfg["chain"],policy_pin=cfg["pin"])
    pins=p["h2_pins"]
    if (md["seat_bindings"][seat]!=binding or md["chain_id"]!=cfg["chain"] or cfg["chain"]!=pins["chain"]
        or cfg["genesis"]!=g or cfg["policy"]!=wp or md["witness_policy_pin"]!=cfg["pin"]
        or d(cfg)!=p["profile"] or d(g)!=stock.GENESIS or p["approval"]!=approval
        or p["approval_digest"]!=d(approval)):
        raise ValueError("stock role, chain or externally approved binding differs")
    cap=a["StandardNativeLedger"](g,a["c"]).round_envelope_budget
    h1,h2,retained,renewed=(bounded_file(root/f,max(cap,3<<20)) for f in (
                                  "h1-seal.json","h2-seal.json","retained.json","renewed.json"))
    floor=verify_h2(g,wp,a["c"],pins,h1,h2,retained,renewed,p["renewed_sha256"],now=int(time.time()))
    if floor["valid_until"]<=p["stop_at"]:
        raise ValueError("current witness checkpoint expires before this guest stop")
    b1=decode(h1,pins["h1_raw_sha256"],cap)["native_block"]
    seal2=decode(h2,pins["h2_raw_sha256"],cap)
    b2=seal2["native_block"]
    floor_digest=d(_checkpoint(decode(retained,pins["h2_retained_sha256"],3<<20),
               pins["h2_previous_txid"],a["seal_digest"](a["StandardNativeLedger"](g,a["c"]),seal2)))
    blocks=[(k,a["ledger"].block_id(b["body"]),a["canonical"](b).decode()) for k,b in enumerate((b1,b2),1)]
    facts=inspect_retained(path,seat,binding=binding,genesis=g,chain=cfg["chain"],blocks=blocks,
                           stored_floor=floor_digest,snapshot=sql_snapshot,native_encode=a["canonical"])
    if mode=="verify":
        # The outer wrapper independently supplies evidence for the already-armed STOP
        # timer and the authenticated channel. Nothing was written to the volume here.
        print(json.dumps(dict(status="verified",authority=False,seat=seat,runtime=stock.RUNTIME,
              package_sha256=stock.GENESIS,review_sha256=stock.REVIEW,identity=d(roster[seat]),
              profile=d(cfg),binding=binding,stop_at=p["stop_at"],chain=cfg["chain"],
              height=facts["height"],tip=facts["tip"],state=floor["state_root"],pending=[],
              active_round=False,runtime_inventory_verified=True,local_fence_verified=True),
              sort_keys=True,separators=(",",":")),flush=True)
        return
    # Same narrow transition as the old guest wrapper: replace only existing
    # approval, then enter the exact stock service on the existing consumed seat.
    left=p["stop_at"]-int(time.time())-5
    if left<=0:
        raise ValueError("existing stock STOP reserve unavailable")
    wallet.write_json(path/"approval.json",approval,replace=True)
    executable=str(Path(kit).resolve()/"python/bin/python3.12")
    service=str(Path(kit).resolve()/"candidate/service.py")
    os.chdir(path)
    os.execv("/usr/bin/timeout",["/usr/bin/timeout","--foreground","--kill-after=4",str(left),executable,
                                "-ISB",service,stock.RUNTIME,seat,binding,d(approval)])


if __name__=="__main__":
    try:
        main(*sys.argv[1:])
    except (KeyError,ValueError,TypeError,OSError,RuntimeError):
        sys.exit("Private H2 guest preflight refused; preserve evidence.")

