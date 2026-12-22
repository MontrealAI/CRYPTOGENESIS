"""Offline test of H3 readback with authentic public proof bytes and scratch databases.

Invoke with the authenticated stock kit's Python under -ISB and its library
path. Arguments: kit, reviewed stock-controller module directory, review ZIP, the previously qualified WAL adapter, and a key-free fixture directory containing public-profile.json, witnessed-3.json
and seal-1.json through seal-3.json. Never point this test at a live store.
"""
import hashlib, sqlite3, sys, tempfile
from pathlib import Path
from unittest.mock import patch

if len(sys.argv)!=6:
    raise SystemExit(__doc__)
kit,stockdir,review,wal,fixture=(Path(s).resolve(strict=True) for s in sys.argv[1:])
q=Path(__file__).resolve().parent
sys.path[:0]=[str(q),str(stockdir)]
import reconcile_guest as s
a=s.load_stock(kit)
import field_driver as fd
import seat_resume_h2 as h2
from cryptogenesis import wallet
from cryptogenesis.codec import canonical,loads
profile=(fixture/"public-profile.json").read_bytes()
proof=(fixture/"witnessed-3.json").read_bytes()
seals=[(fixture/f"seal-{n}.json").read_bytes() for n in (1,2,3)]
sha=lambda data: hashlib.sha256(data).hexdigest()
seat="seat-a"
m,g,pol,roster=fd.read_review(review,s.REVIEW)
cfg=a["commission"](roster)
p=dict(schema="community-00001-h3-readback/1",seat=seat,binding=m["seat_bindings"][seat],
       pins=dict(profile=sha(profile),seals=[sha(i) for i in seals],owner_proof=sha(proof),
       genesis=s.GENESIS,h2_tip="4574b6d480538fbf0c32ac081fafd19ca4863600a737bb69097464de3b7e621c1e91e6bc8421cd56147b456888ddbfef:d450b50634d8447d70f2ad718d810b8d3ffc6106fd0154c322e7675e0b75cebaa887fd5506a93419829245b7a58fcb52",
       h3_tip=loads(proof)["tip"],grant="cfdf602cada0f399b4987cda38803fc2adca351f2532d4bf6bdd2d104f3966dc"))
assert sha(seals[2])=="bce3efd4603935d27c271e24b4e121744cd34c5a3dea462e33a97fe87d8e378f"
assert sha(proof)=="8a1814d3480d209f976dd75a949d8a828d997b1344b248f84cd3a3eb8caa2b83"
from seat_preflight_h3 import inspect_h3 as run
realread=fd.bounded_file
files={"h3-readback.json":canonical(p),"public-profile.json":profile,"witnessed-3.json":proof}
approval = dict(schema="community-test-seat/1", decision="FOUNDER-APPROVED-PRIVATE-TEST",
              seat=seat, runtime=s.RUNTIME, binding=p["binding"], mode="restore",
              capacity=g["validator_capacity"], genesis_sha256=s.GENESIS, chain_id=cfg["chain"],
              policy_pin=cfg["pin"])
files.update({f"seal-{n}.json":raw for n,raw in enumerate(seals,1)})
def injected(path,limit):
    if Path(path).name=="review.zip": return realread(review,limit)
    if Path(path).name=="wal.py": return realread(wal,limit)
    data=files[Path(path).name]
    assert len(data)<=limit
    return data
def actual_inputs(path,seat,**kw):
    assert kw["height"]==3 and kw["stored_floor"]=="114d59256b2554c4a602a1f6fe15665f9ced4ffe63fd4f104955f10c96e96163"
    assert kw["blocks"][-1][1]==p["pins"]["h3_tip"] and len(kw["blocks"])==3
    return {"height":3,"tip":kw["blocks"][-1][1],"stored_floor":kw["stored_floor"]}
def refuses(call):
    try: call()
    except (ValueError,RuntimeError,OSError,TypeError,KeyError): return
    raise AssertionError("accepted mismatched input")
with patch.object(fd,"bounded_file",injected):
    refuses(lambda:run(str(kit),"/tmp",seat,"/tmp","0"*64)) # wrong kernel mount
    with patch.object(s,"bind_mount",side_effect=lambda m,p,apply: Path("/tmp") if apply is False else 1/0),patch.object(wallet,"_read_regular",return_value=approval),patch.object(h2,"inspect_retained",side_effect=actual_inputs) as boundary:
        pin=sha(files["h3-readback.json"])
        out=run(str(kit),"/tmp",seat,"/tmp",pin)
        assert out["height"]==3 and not out["authority"] and out["mount_read_only"]
        refuses(lambda:run(str(kit),"/tmp",seat,"/tmp","0"*64))
        refuses(lambda:run(str(kit),"/tmp","seat-b","/tmp",pin))
        b=files["seal-3.json"];files["seal-3.json"]=b+b" "
        refuses(lambda:run(str(kit),"/tmp",seat,"/tmp",pin));files["seal-3.json"]=b
        b=files["witnessed-3.json"];files["witnessed-3.json"]=b+b" "
        refuses(lambda:run(str(kit),"/tmp",seat,"/tmp",pin));files["witnessed-3.json"]=b
        assert boundary.call_count==1

with tempfile.TemporaryDirectory(prefix="h3-guest-ro-") as tmp:
    root=Path(tmp)
    sp=root/seat
    (sp/"local").mkdir(parents=True,mode=0o700);sp.chmod(0o700)
    def write(name,item):
        f=root/name;f.write_bytes(canonical(item)+b"\n");f.chmod(0o600)
    for name,item in (("binding.json",p["binding"]),("consumed.json",p["binding"]),
        ("approval.json",approval),("vote.json",{}),("floor.json","114d59256b2554c4a602a1f6fe15665f9ced4ffe63fd4f104955f10c96e96163")):
        write(name,item)
    ledger=sp/"local/ledger.sqlite3"
    db=sqlite3.connect(ledger)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.executescript("create table metadata(key text,value text);create table blocks(height integer,id text,data text);create table votes(height integer)")
    db.executemany("insert into metadata values (?,?)",[("genesis",canonical(g).decode()),("validator",seat)])
    for height,seal in enumerate(seals,1):
        b=loads(seal)["native_block"]
        db.execute("insert into blocks values (?,?,?)",(height,a["ledger"].block_id(b["body"]),canonical(b).decode()))
    db.commit()
    writer=db
    for f in (ledger,ledger.with_name(ledger.name+"-wal"),ledger.with_name(ledger.name+"-shm")):
        f.chmod(0o600)
    pending=sp/"pending.db"
    db=sqlite3.connect(pending)
    db.executescript("create table chain(slot integer,id text);create table pending(id text)")
    db.execute("insert into chain values(1,?)",(cfg["chain"],))
    db.commit();db.close();pending.chmod(0o600)
    def inventory():
        return {str(f.relative_to(root)):sha(f.read_bytes()) for f in root.rglob("*") if f.is_file()}
    tempdir=tempfile.TemporaryDirectory
    # The deployment uses service-owned /run; redirect only scratch allocation in this test.
    def own_scratch(*args,**kw):
        if kw.get("dir")=="/run": kw["dir"]=tmp
        return tempdir(*args,**kw)
    with patch.object(fd,"bounded_file",injected),patch.object(s,"bind_mount",return_value=root),patch.object(tempfile,"TemporaryDirectory",side_effect=own_scratch):
        before=inventory()
        observed=run(str(kit),str(root),seat,"/tmp",pin)
        assert observed["tip"]==p["pins"]["h3_tip"] and inventory()==before
        assert observed["approval_sha256"]==a["digest"](approval)
        write("approval.json",dict(approval,mode="open"))
        wrong=inventory()
        refuses(lambda:run(str(kit),str(root),seat,"/tmp",pin))
        assert inventory()==wrong
        write("approval.json",approval)
        write("active.json",{})
        refuses(lambda:run(str(kit),str(root),seat,"/tmp",pin))
        (root/"active.json").unlink()
        db=sqlite3.connect(pending);db.execute("insert into pending values('unexpected')");db.commit();db.close()
        refuses(lambda:run(str(kit),str(root),seat,"/tmp",pin))
    writer.close()
print("PASS: certified H3, pinned stock, real scratch SQLite WAL, and eight refusals; original volume not mounted")

