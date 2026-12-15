"""Check the saved run with native Python and also exercise the actual browser rejection paths."""
import json, os, sys
from pathlib import Path
from copy import deepcopy
from cryptography.exceptions import InvalidSignature
from verify import load,rawcid,verify,expect
from playwright.sync_api import sync_playwright

d=Path(sys.argv[1]).resolve()
report=json.loads((d/"report.json").read_bytes())
anchors={}
for h in (3,9,12):
    packet=load(d/f"h{h}.export")
    m=load(d/f"h{h}.json")
    t=verify(packet,m["genesis"],m["checkpoint"])
    expect(t["h"]==h)
    anchors[h]=t["tip"]
    expect(t["done"][report["firstReceipt"]]==2)
    print("native Python replay",h,t["tip"])
expect(t==report["state"] and report["finalBalances"]==[78,12,7,3])
expect(t["done"][report["held"]]==8 and t["done"][report["pending"]["id"]]==5)
expect(all(c["tip"]==t["tip"] for c in report["clients"]))
expect(report["lostJournalRefused"] and report["pending"]["explicitRetry"])
def corrupt(i):
    z=deepcopy(packet)
    idx,history,receipt=z["data"]
    rows=history["blocks"]
    if i==0:rows[0]["votes"].popitem()
    if i==1:rows[1]["p"]["body"]["action"]["tx"]["body"]["amount"]+=1
    if i==2:rows[5]["p"]["body"]["action"]["joins"][0]["sig"]="00"*64
    if i==3:rows[7]["p"]["body"]["root"]="00"*32
    if i==4:rows[-1]["p"]["body"]["receipts"]="00"*32
    if i==5:rows.pop(4)
    if i==6:rows.append(rows[-1])
    if i==7:rows[7]["votes"]=rows[0]["votes"]
    idx["history"]=rawcid(history)
    return z

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--disable-gpu"])
    p=b.new_page()
    p.goto((d/"h12.html").as_uri())
    p.click("#go")
    p.wait_for_selector("#proof:visible")
    expect(p.evaluate("state")==t)
    for h,tip in anchors.items():
        expect(p.evaluate("async ([h,tip])=>(await replay(cfg.g,blocks,{h,tip})).tip===state.tip",[h,tip]))
    print("Browser confirmed all checkpoint ancestors")
    for i,name in enumerate(["two votes","changed payment","changed enrollment","root","receipt map","gap","duplicate","old votes"]):
        bad=corrupt(i)
        try:
            verify(bad,m["genesis"],rawcid(bad["data"][0]))
        except (ValueError,InvalidSignature,KeyError):pass
        else:raise RuntimeError("Python accepted "+name)
        expect(p.evaluate("""async x=>{
        try{await replay(x.g,x.data[1].blocks,cfg.anchor);return false}catch{return true}
        }""",bad))
        print("both refused",name)
    for raw in ("bad CID","bad floor","stale"):
        expect(p.evaluate("""async kind=>{
        const a={...cfg.anchor}
        try{
         if(kind==='stale')await replay(cfg.g,blocks.slice(0,-1),a)
         else if(kind==='bad floor')await replay(cfg.g,blocks,{h:3,tip:a.tip})
         else await unpack(cfg.g,a,async id=>{const b=bin(SNAPSHOT.raw[id]);b[0]^=1;return b})
         return false
        }catch{return true}
        }""",raw))
        print("browser refused",raw)
    b.close()
print("PASS. No field observation.")
