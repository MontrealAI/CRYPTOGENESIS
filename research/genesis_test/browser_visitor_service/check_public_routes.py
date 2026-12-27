"""Offline HTTP handlers. No network, signing, or public route."""
import sys,tarfile,json
from pathlib import Path
from types import SimpleNamespace
from recover_h5 import recover
from community_public_relay import VisitorRelay
from community_h5_policy import check, PROFILE
from public_visitor_application import CommunityVisitorApplication, FRONT, digest, hexsha
from cryptogenesis.codec import canonical
archive=Path(sys.argv[1])
profile,rows=recover(archive)
with tarfile.open(archive,"r:gz") as t:
    feed=t.extractfile("feed.json").read()
    objects={i.name.split("/")[1]:t.extractfile(i).read() for i in t if i.isfile() and i.name.startswith("objects/")}
entry=json.loads(feed)["entries"][0]
host="test.example.org"
origin="https://"+host
# Distinct placeholders test routing only. No frontend qualification claimed.
assets={name:name.encode() for name in FRONT}
p=dict(mode=PROFILE,origin=origin,chain=profile["chain"],room="1"*64,
       assets_sha256=digest({k:hexsha(v) for k,v in assets.items()}))
active=True
def no_dispatch(*args):
    raise AssertionError("unexpected dispatch")
relay=VisitorRelay(profile["chain"],verified_head=lambda:SimpleNamespace(height=5,tip=entry["tip"]),
                   protected=lambda:active,exchange=no_dispatch,admit_budget=lambda *_:False)
app=CommunityVisitorApplication(profile=p,expected_profile_sha256=digest(p),assets=assets,admission=relay,
                               snapshot=lambda:(feed,objects),enabled=True)
def get(path):
    return app.handle("GET",path,host=host)
check(get("/")[2]==assets["index.html"] and get("/fr.html")[2]==assets["fr.html"])
for path in ("/session","/start","/owner","/admin","/wallet.key","/../private"):
    check(get(path)[0]==404)
check(app.handle("POST","/operations/pay",host=host,origin="https://elsewhere.invalid",
                 media_type="application/json",body=b"{}")[0]==404)
import time
if rows[-1][1]["statement"]["valid_until"]>time.time():
    check(get("/feed/"+p["room"])[2]==feed)
    for cid,data in objects.items():
        check(get("/ipfs/"+cid+"?format=raw")[2]==data)
    for i in (-1,-2):
        tx=rows[i][0]["native_block"]["body"]["transactions"][0]
        if i==-2:
            tx={k:tx[k] for k in ("body","proof")}
        check(app.handle("POST","/operations/"+("grant" if i==-2 else "pay"),host=host,
                         origin=origin,media_type="application/json",body=canonical(tx))[0]==409)
    print("PASS H5 proof objects",len(objects),"and dispatch refusal")
else:
    check(get("/feed/"+p["room"])[0]!=200)
active=False
check(get("/")[0]==503)
print("PASS EN/FR routing, protected route isolation, origin and STOP")
