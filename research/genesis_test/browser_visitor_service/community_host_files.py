"""Closed file lists for the first public window. No AWS changes or private keys."""
from pathlib import Path
from hashlib import sha256
import json,sys,os,re,importlib.util
from community_h5_policy import check,pin,validate_head
from community_h5_guest import expected,REVIEW,WAL
from guarded_h2_round import SEATS
from recover_h5 import recover,ARCHIVE
from community_public_render import render,MODULES

SEAT="""adapter commission community_guest_entry community_h5_guest community_h5_policy
community_public_round community_public_seat community_seat_transport community_window
field_driver guarded_h2_round h3_payment_readback payment_guest_assembly payment_provider_stdio
payment_seat_mount pending_eice_operator pending_kernel_mount pending_mount_bridge pending_recovery_guest
pending_remote pending_two_phase pinned_stock_bootstrap public_visitor_admission reconcile_guest
recover_h5 seat_preflight_h3""".split()
EDGE="""community_h5_policy community_owner_pipe guarded_h2_round adapter public_visitor_admission
public_visitor_application recover_h5 community_publication community_public_relay community_public_render
community_broker fresh_h45_link community_gateway_bridge community_https community_edge_service
fresh_h45_conduit community_multiplex""".split()

def select(p,digest=None):
    p=Path(p)
    check(p.is_absolute() and p.resolve(strict=True)==p and p.is_file() and p.stat().st_size<=32<<20)
    raw=p.read_bytes()
    check(digest is None or sha256(raw).hexdigest()==digest)
    return raw

def sources(names,overlay,manifest):
    out={}
    for n in names:
        path=Path(importlib.util.find_spec(n).origin)
        filename=n+".py"
        check(path.name==filename)
        if filename in manifest:
            check(path==overlay/filename)
        out[filename]=select(path,manifest.get(filename))
    return out

def build(overlay,manifest,stock,archive,wal,review,reader):
    from cryptogenesis.crypto import OpenSSLCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    from community_publication import initial_archive
    profile,rows=recover(archive)
    head=StandardNativeLedger(profile["genesis"],OpenSSLCrypto())
    for seal,cp in rows:head=verify_certified(head,seal)
    validate_head(head)
    check(head.height==5)
    reports={s:pin(expected(s,head,profile,cp,review)[1]) for s in SEATS}
    check(len(set(reports.values()))==4)
    seat=sources(SEAT,overlay,manifest)
    seat.update({"review.zip":select(review,REVIEW),"wal.py":select(wal,WAL),
                 "Community-00001-H5-Proof.tgz":select(archive,ARCHIVE)})
    edge=sources(EDGE,overlay,manifest)
    inventory=json.loads(select(stock/"MANIFEST.json","37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626"))["files"]
    for n,h in inventory.items():
        if n.startswith(("candidate/baseline/cryptogenesis/","candidate/baseline/qualification/")) and n.endswith(".py"):
            edge[n.removeprefix("candidate/baseline/")]=select(stock/n,h)
    for n in MODULES:
        path="public/"+n
        edge[path]=select(overlay/path,manifest[path])
    module_pin=pin({n:sha256(edge["public/"+n]).hexdigest() for n in MODULES})
    entry,_,_=initial_archive(archive)
    floor=dict(chain=head.chain_id,height=5,head=pin(cp),tip=head.tip,cid=entry["cid"],pin=profile["pin"])
    _,assets=render(reader,overlay/"public",module_pin,"8.8.8.8","a"*64,floor)
    for n in assets:
        if n not in MODULES:edge["reader/"+n]=select(reader/n)
    return seat,edge,reports

def save(folder,docs):
    folder.mkdir(mode=0o700)
    for n,data in docs.items():
        check(re.fullmatch(r"[a-zA-Z0-9_.\-/]+",n) and ".." not in n and not n.startswith("/"))
        p=folder/n
        p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with p.open("xb") as f:f.write(data)
    return pin({n:sha256(select(folder/n)).hexdigest() for n in docs})

if __name__=="__main__":
    os.umask(0o077)
    overlay,manifest,stock,archive,operator,review,reader,out=map(Path,sys.argv[1:])
    cfg=json.loads(select(operator,"f2c382b625fcfacc8b05ff5f77c0ea8041f703e91ee58a8066ad5819b65525d4"))
    m=json.loads(select(manifest,"1880f47b7bd5fec6040b7318529ce24f334f003fd6e46762b8388c819e9821d9"))["files"]
    seat,edge,reports=build(overlay,m,stock,archive,Path(cfg["paths"]["wal_path"]),review,reader)
    for name,docs in (("seat",seat),("edge",edge)):
        print(name,len(docs),save(out/name,docs))
    print("BOUND",len(reports),save(out/"controller",{"reports.json":json.dumps(reports,sort_keys=True).encode()}))
