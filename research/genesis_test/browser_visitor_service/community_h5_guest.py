"""Original private validator guest, H5 only. No HTTP, listener or key transfer."""
import os, stat, time
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from community_h5_policy import check, validate_head, pin
from community_public_seat import PublicSeat, RUNTIME, SEATS
from community_seat_transport import serve

GENESIS="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
REVIEW="cde71e22f5c438ca0a0b5985f6061f9feab7d8b6dd98690f9245b51200464a38"
WAL="9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70"


def digest(value):
    return sha256(canonical(value,max_bytes=3<<20)).hexdigest()


def expected(seat,head,profile,retained,review):
    from field_driver import read_review
    validate_head(head)
    check(head.height==5 and seat in SEATS)
    manifest,genesis,policy,roster=read_review(review,REVIEW)
    check(profile["genesis"]==genesis and digest(genesis)==GENESIS and policy==profile["policy"]
          and manifest["chain_id"]==head.chain_id==profile["chain"]
          and manifest["witness_policy_pin"]==profile["pin"]
          and retained["statement"]["block_id"]==head.tip)
    identity=digest(roster[seat])
    binding=digest(dict(runtime=RUNTIME,seat=seat,profile=digest(profile),identity=identity))
    check(binding==manifest["seat_bindings"][seat])
    approval=dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",
        seat=seat,runtime=RUNTIME,binding=binding,mode="restore",
        capacity=genesis["validator_capacity"],genesis_sha256=GENESIS,
        chain_id=head.chain_id,policy_pin=profile["pin"])
    return roster,dict(status="verified",authority=False,seat=seat,runtime=RUNTIME,
        package_sha256=GENESIS,review_sha256=REVIEW,identity=identity,profile=digest(profile),
        binding=binding,chain=head.chain_id,height=5,approval_sha256=digest(approval),
        tip=head.tip,state=head.state_commitment(),pending=[],stored_floor=digest(retained),
        active_round=False,runtime_inventory_verified=True,mount_read_only=True)


def inspect_retained(path, seat, *, binding, genesis, chain, blocks, stored_floor, snapshot, native_encode, height=5, private_check=None):
    """Use exact reviewed WAL-aware read-only snapshots under mounted seat fence."""
    from cryptogenesis import wallet
    if private_check is None:
        from reconcile import private_existing as private_check
    if (type(height) is not int or height!=5 or len(blocks)!=height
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


def run_guest(cfg,config_digest,frames,window,head,profile,rows,read_barrier,claim,read_phase):
    from pending_recovery_guest import physical_device, physical_lease
    from pending_kernel_mount import MountSession
    from pinned_stock_bootstrap import attach_stock_baseline
    from payment_guest_assembly import FixedStock
    from recover_h5 import recover
    check(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino)
    window.guard()
    check(pin(cfg)==config_digest and cfg["run"]==window.run and cfg["stop"]==window.stop
          and cfg["device"]==pin(dict(volume=cfg["volume"])))
    kit,_=attach_stock_baseline(cfg["kit"])
    seat=cfg["seat"]
    control=Path(cfg["control"])
    mount=Path(cfg["mount"])
    for path in (control,Path(cfg["lock_root"]),Path(kit)):
        check(path.resolve(strict=True)==path and path!=mount and mount not in path.parents)
    check((profile,rows)==recover(control/"Community-00001-H5-Proof.tgz"))
    retained=rows[-1][1]
    roster,report=expected(seat,head,profile,retained,control/"review.zip")
    check(pin(report)==cfg["report"])
    blocks=[]
    for i,(seal,_) in enumerate(rows,1):
        b=seal["native_block"]
        blocks.append((i,ledger.block_id(b["body"]),canonical(b,max_bytes=head.round_envelope_budget).decode()))
    code=(control/"wal.py").read_bytes()
    check(sha256(code).hexdigest()==WAL)
    wal=dict(__file__=str(control/"wal.py"),__name__="pinned_h5_wal")
    exec(compile(code,wal["__file__"],"exec"),wal)
    original=physical_device(cfg)
    def fence():
        window.guard()
        check(physical_device(cfg)==original)
    path=mount/"community-00001-live"
    def attest():
        fence()
        facts=inspect_retained(path,seat,binding=report["binding"],genesis=profile["genesis"],
            chain=head.chain_id,blocks=blocks,stored_floor=report["stored_floor"],
            snapshot=wal["sql_snapshot"],native_encode=canonical,private_check=wal["private_existing"])
        check(facts["tip"]==head.tip and digest(wallet._read_regular(
            path/"approval.json",private=True,max_bytes=16384))==report["approval_sha256"])
        return report.copy()
    def opener(approval):
        fence()
        return FixedStock(kit,path,seat,RUNTIME,report["binding"],approval,head.round_envelope_budget)
    with physical_lease(cfg["lock_root"],cfg["device"]) as held:
        session=MountSession(cfg["node"],mount,original,cfg["device"],
            identity=lambda:cfg["device"],provider_fence=fence,lease=held)
        try:
            session.diagnostic_readonly()
            channel=PublicSeat(seat,session,attest,opener,device_pin=cfg["device"],
                approval_pin=report["approval_sha256"],approved_binding=report["binding"],
                verify_window=fence)
            serve(frames,channel,window,head,profile,head.crypto,roster,retained,
                  read_barrier,claim,read_phase)
        except BaseException:
            while session.fd is not None and time.time()<window.stop:
                time.sleep(.2)
            raise
