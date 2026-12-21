"""Stock replay and four frozen disposable forensic readbacks; no live access."""
from pathlib import Path
import os,runpy,sqlite3,stat,tempfile,sys,shutil,time
from unittest.mock import patch
from copy import deepcopy
from cryptogenesis import history,ledger,submission,wallet
from cryptogenesis.codec import canonical,digest
from qualification.unified_network import verify_certified
from exact_id_evidence import compare,observe_copy,reference,stock_wal,H,SEATS

fixture_path=Path(sys.argv[1])
wal_path=Path(sys.argv[2])
x=runpy.run_path(str(fixture_path))
fixture=x["fixture"]; crypto=x["crypto"]; g=x["genesis"]; parent=x["parent"]
wpolicy=x["wpolicy"]; wp=history.policy_digest(wpolicy); witness_names=x["witnesses"]
keys=x["keys"]; s1,s2,s3=fixture.seals[:3]; tx=s3["native_block"]["body"]["transactions"][0]
id_=submission.transaction_id(tx); prior=x["retained"]; chain=parent.chain_id; floor2=H(canonical(prior))
prior_time=prior["statement"]["issued_at"]
after=verify_certified(parent,s3)
stmt=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=wp,policy_version=1,
    height=3,block_id=after.tip,state_root=after.state_commitment(),issued_at=prior_time+1,valid_until=prior_time+901)
cp3=history.assemble([history._sign(n,keys[n],stmt,wpolicy,crypto) for n in witness_names[:2]])
g1,g2,old,third,third_cp=(canonical(z)+b"\n" for z in [s1,s2,prior,s3,cp3])
floor3=H(canonical(cp3))
roster={n:{"vote":x["policy"](n)} for n in SEATS}
cfg=dict(genesis=g,policy=wpolicy,pin=wp,chain=chain)
pins=dict(chain=chain,genesis_digest=H(canonical(g)),witness_policy_pin=wp,h1_raw_sha256=H(g1),h2_raw_sha256=H(g2),
          h2_previous_txid=x["prior_id"],h2_retained_sha256=H(old))
base=dict(schema="community-00001-exact-id-observation/1",query_id=id_,h2_pins=pins,renewed_sha256=None,h3=None)
f3={**base,"h3":dict(seal_sha256=H(third),checkpoint_sha256=H(third_cp))}
r2=reference(cfg,roster,base,H(canonical(base)),g1,g2,old,crypto=crypto)
while time.time()<prior_time+1: time.sleep(.05)
r3=reference(cfg,roster,f3,H(canonical(f3)),g1,g2,old,third=third,third_cp=third_cp,crypto=crypto)
snap,owned=stock_wal(wal_path)
def rejects(f):
    try: f()
    except (ValueError,sqlite3.Error,OSError): return
    raise AssertionError("unverifiable evidence accepted")
def mkseat(work,n,height=2,floor=floor2):
    root=work/n
    local=root/n/"local"
    local.mkdir(mode=0o700,parents=True)
    for p in (root,root/n,local): p.chmod(0o700)
    for label,v in (("binding",r2["bindings"][n]),("consumed",r2["bindings"][n]),("floor",floor)):
        wallet.write_json(root/(label+".json"),v)
    path=local/"ledger.sqlite3"
    with sqlite3.connect(path) as cx:
        cx.execute("CREATE TABLE metadata(key,value)")
        cx.execute("CREATE TABLE blocks(height,id,data)")
        cx.execute("CREATE TABLE votes(height)")
        cx.executemany("INSERT INTO metadata VALUES (?,?)",[("genesis",canonical(g).decode()),("validator",n)])
        for i,s in enumerate([s1,s2,s3][:height],1):
            b=s["native_block"];cx.execute("INSERT INTO blocks VALUES(?,?,?)",(i,ledger.block_id(b["body"]),canonical(b).decode()))
    cx.close();path.chmod(0o600)
    q=root/n/"pending.db"
    with sqlite3.connect(q) as cx:
        cx.execute("CREATE TABLE chain(slot,id)")
        cx.execute("CREATE TABLE pending(id,actor,nonce,envelope)")
        cx.execute("INSERT INTO chain VALUES(1,?)",(chain,))
    cx.close();q.chmod(0o600)
    return root
def allreports(ref,roots):
    return {n:observe_copy(roots[n],n,ref,snap,owned) for n in SEATS}
def queue_values():
    return (digest("unified-live-transfer-v1",tx),tx["body"]["actor"],tx["body"]["nonce"],canonical(tx))

with tempfile.TemporaryDirectory() as t:
    tmp=Path(t)
    hs={n:mkseat(tmp/"h2",n) for n in SEATS}
    reports=allreports(r2,hs)
    assert compare(r2,reports)["status"]=="AbsentFromVerifiedStores"
    assert compare(r2,reports)["resubmit_authorized"] is False
    rejects(lambda:compare(r2,{k:v for k,v in reports.items() if k!=SEATS[-1]}))
    # This proof expired explicitly before this audit. It is accepted only
    # as historical evidence of H2, and the stock live-time check rejects it.
    before_time=int(time.time())-1800
    old_stmt={**prior["statement"],"issued_at":before_time,"valid_until":before_time+900}
    expired=history.assemble([history._sign(n,keys[n],old_stmt,wpolicy,crypto) for n in witness_names[:2]])
    expired_raw=canonical(expired)+b"\n"
    historical={**base,"h2_pins":{**pins,"h2_retained_sha256":H(expired_raw)}}
    rhist=reference(cfg,roster,historical,H(canonical(historical)),g1,g2,expired_raw,crypto=crypto)
    exp_pts={n:mkseat(tmp/"expired-floor",n,floor=H(canonical(expired))) for n in SEATS}
    assert compare(rhist,allreports(rhist,exp_pts))["status"]=="AbsentFromVerifiedStores"
    rejects(lambda:history.authenticate(wpolicy,wp,expired,at_unix=int(time.time()),backend=crypto))

    bad=deepcopy(reports);bad[SEATS[0]]["profile"]="0"*64
    rejects(lambda:compare(r2,bad))
    bad=deepcopy(reports);bad[SEATS[0]]["rows"][1][2]="0"*64
    rejects(lambda:compare(r2,bad))
    n=SEATS[0]; root=hs[n]; q=root/n/"pending.db"
    wallet.write_json(root/"active.json",3)
    assert compare(r2,allreports(r2,hs))["status"]=="Unknown"
    (root/"active.json").unlink()
    (root/n/"round-3.db").touch(mode=0o600)
    assert compare(r2,allreports(r2,hs))["status"]=="Unknown"
    (root/n/"round-3.db").unlink()
    # Build queue+WAL in a different disposable directory, late commit remains
    # in WAL, make stable offline frozen DB/WAL/SHM copies and close writer.
    w=mkseat(tmp/"live-wal-fixture","seat-a")/"seat-a"/"pending.db"
    src=sqlite3.connect(w)
    assert src.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",)
    src.execute("PRAGMA wal_autocheckpoint=0")
    src.execute("INSERT INTO pending VALUES(?,?,?,?)",queue_values());src.commit()
    with sqlite3.connect(w.as_uri()+"?mode=ro&immutable=1",uri=True) as isolated:
        assert isolated.execute("SELECT count(*) FROM pending").fetchone()==(0,)
    isolated.close()
    paths=[]
    for suf in ("","-wal","-shm"):
        a=Path(str(w)+suf);b=Path(str(q)+suf)
        a.chmod(0o600);shutil.copyfile(a,b);b.chmod(0o600);paths.append(b)
    src.close()
    before=[p.read_bytes() for p in paths]
    usual=tempfile.TemporaryDirectory
    # Only redirect private /run scratch to a temporary test directory (the
    # immutable/copy-only implementation bytes and source pair are unchanged).
    def private_test_scratch(*a,**kw):
        if kw.get("dir")=="/run": kw={**kw,"dir":tmp}
        return usual(*a,**kw)
    with patch("tempfile.TemporaryDirectory",private_test_scratch):
        rows=allreports(r2,hs)
        result=compare(r2,rows)
        assert result["status"]=="PendingOrPartial" and result["exact_pending_seats"]==1
    assert [p.read_bytes() for p in paths]==before
    paths[1].unlink()
    rejects(lambda:allreports(r2,hs))  # orphan SHM does not become absent
    hs3={n:mkseat(tmp/"h3",n,3,floor3) for n in SEATS}
    finalized=compare(r3,allreports(r3,hs3))
    assert finalized["status"]=="Finalized" and not finalized["resubmit_authorized"]
    # A later row by itself does not have a witnessed floor. Observe the exact
    # same row at a retained H2 floor and no later trusted proof.
    unknown={n:mkseat(tmp/"native-only",n,3,floor2) for n in SEATS}
    assert compare(r2,allreports(r2,unknown))["status"]=="Unknown"
    partial={**hs3,SEATS[-1]:mkseat(tmp/"one-behind",SEATS[-1])}
    assert compare(r3,allreports(r3,partial))["status"]=="PendingOrPartial"
    rejects(lambda:reference(cfg,roster,f3,H(canonical(f3)),g1,g2,old,third,b"invalid",crypto=crypto))
    future=int(time.time())+120
    future_stmt={**stmt,"issued_at":future,"valid_until":future+900}
    signed_future=history.assemble([history._sign(n,keys[n],future_stmt,wpolicy,crypto) for n in witness_names[:2]])
    future_raw=canonical(signed_future)+b"\n"
    future_plan={**f3,"h3":{**f3["h3"],"checkpoint_sha256":H(future_raw)}}
    rejects(lambda:reference(cfg,roster,future_plan,H(canonical(future_plan)),g1,g2,old,third,future_raw,crypto=crypto))
print("PASS exact ID: four-stock snapshot absence, real copied WAL-only pending and unchanged DB/WAL/SHM, witnessed H3 finality; expired history not live, future/missing/divergent/unknown proof refused; no resend")
