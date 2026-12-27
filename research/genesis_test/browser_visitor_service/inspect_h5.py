"""H5 only. Run under the separately verified read-only seat mount fence."""
from contextlib import closing
import os, stat

SEATS=("seat-a","seat-b","seat-c","seat-d")


def inspect_retained(path, seat, *, binding, genesis, chain, blocks, stored_floor, snapshot, native_encode, height=5, private_check=None):
    """Use exact reviewed WAL-aware read-only snapshots under mounted seat fence."""
    from cryptogenesis import wallet
    if seat not in SEATS or private_check is None or not os.statvfs(path).f_flag & os.ST_RDONLY:
        raise ValueError("read-only private seat required")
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
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
            raise ValueError("SQLite integrity hold")
        if dict(db.execute("SELECT key,value FROM metadata"))!={"genesis":native_encode(genesis).decode(),"validator":seat}:
            raise ValueError("unexpected native metadata")
        actual=db.execute("SELECT height,id,data FROM blocks ORDER BY height LIMIT ?",(height+1,)).fetchall()
        if actual!=blocks:
            raise ValueError("certified history bytes or stored tip differ")
        if db.execute("SELECT 1 FROM votes WHERE typeof(height)!='integer' OR height<1 OR height>? LIMIT 1",(height,)).fetchone() is not None:
            raise ValueError("unexpected future vote or partial native store")
    with closing(snapshot(p/"pending.db")) as db:
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
            raise ValueError("SQLite integrity hold")
        if (db.execute("SELECT slot,id FROM chain ORDER BY slot LIMIT 2").fetchall()!=[(1,chain)]
            or db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() is not None):
            raise ValueError("pending queue is not the clean exact chain")
    return {"height":height,"tip":blocks[-1][1],"stored_floor":stored_floor,"pending":0,"active_round":False}


def verify_restored(path, seat, archive, wal_reader, binding):
    from hashlib import sha256
    from recover_h5 import recover, replay, require
    from cryptogenesis import ledger
    from cryptogenesis.codec import canonical
    from community_h5_policy import pin, TIP, ROOT
    profile, rows = recover(archive)
    require(len(rows)==5)
    replay(profile, rows)
    blocks=[]
    for height, (seal, cp) in enumerate(rows,1):
        block=seal["native_block"]
        blocks.append((height,ledger.block_id(block["body"]),canonical(block,max_bytes=3<<20).decode()))
    require(pin(blocks[-1][1])==TIP and pin(cp["statement"]["state_root"])==ROOT)
    source=wal_reader.read_bytes()
    require(sha256(source).hexdigest()=="9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70")
    ns=dict(__file__=str(wal_reader),__name__="pinned_h5_recovery")
    exec(compile(source,str(wal_reader),"exec"),ns)
    return inspect_retained(path,seat,binding=binding,genesis=profile["genesis"],
        chain=profile["chain"],blocks=blocks,stored_floor=sha256(canonical(cp,max_bytes=3<<20)).hexdigest(),
        snapshot=ns["sql_snapshot"],native_encode=canonical,private_check=ns["private_existing"])
