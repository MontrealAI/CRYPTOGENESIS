"""Independent signer-free JOIN-1 reader. Requires Python 3.12 and cryptography."""
from base64 import b32encode
from hashlib import sha256
import argparse, json, re
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN="SOVEREIGN-OMEGA-BROWSER-TEST-1"

def expect(v,msg="rule mismatch"):
    if not v:
        raise ValueError(msg)

def encoded(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def load(path):
    with Path(path).open("rb") as f:
        raw=f.read(1048577)
    expect(len(raw)<=1048576)
    x=json.loads(raw)
    expect(encoded(x)==raw,"noncanonical")
    return x

def digest(tag,x):
    return sha256(encoded([DOMAIN,tag,x])).hexdigest()

def rawcid(x):
    value=b"\x01\x55\x12\x20"+sha256(encoded(x)).digest()
    return "b"+b32encode(value).decode().lower().rstrip("=")

def iskey(k):
    return isinstance(k,str) and re.fullmatch("[0-9a-f]{64}",k)

def signature(pk,role,chain,msg,sig):
    expect(iskey(pk) and re.fullmatch("[0-9a-f]{128}",sig))
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(
        bytes.fromhex(sig),encoded([DOMAIN,role,chain,msg]))

def execute(t,a):
    kind=a["kind"]
    if kind in ("claim","pay","hold"):
        tx=a["tx"]
        b=tx["body"]
        expect(set(a)=={"kind","tx"} and set(tx)=={"body","sig"})
        expect(set(b)=={"from","to","amount","nonce","chain","kind"})
        sender,to,amount=b["from"],b["to"],b["amount"]
        expect(iskey(sender) and iskey(to) and type(amount)==int and amount>0)
        expect(type(b["nonce"])==int and b["nonce"]==1+t["seq"].get(sender,0))
        expect(b["chain"]==t["chain"] and b["kind"]==kind)
        signature(sender,"wallet",t["chain"],b,tx["sig"])
        i=digest("payment",b)
        expect(i not in t["done"] and i not in t["held"])
        t["seq"][sender]=b["nonce"]
        if kind=="claim":
            expect(sender==to and amount==100 and b["nonce"]==1 and t["pool"]>=amount)
            t["pool"]-=amount
        else:
            expect(sender!=to and t["bal"][sender]>=amount)
            t["bal"][sender]-=amount
        if kind=="hold":
            t["held"][i]=b
            return
    elif kind=="settle":
        expect(set(a)=={"kind","id"})
        i=a["id"]
        b=t["held"].pop(i)
        to,amount=b["to"],b["amount"]
    elif kind=="rotate":
        expect(set(a)=={"kind","joins"} and type(a["joins"])==list and len(a["joins"]) in (1,4))
        seen=set()
        for item in a["joins"]:
            expect(set(item)=={"slot","pub","sig"})
            k,p=item["slot"],item["pub"]
            expect(type(k)==int and 0<=k<4 and k not in seen)
            expect(p not in t["seats"]+t["spent"])
            signature(p,"enroll",t["chain"],[t["tip"],k,p],item["sig"])
            t["spent"].append(t["seats"][k])
            t["seats"][k]=p
            seen.add(k)
        return
    elif kind=="upgrade":
        expect(encoded(a)==encoded({"kind":"upgrade","version":t["v"]+1}) and t["v"]<3)
        t["v"]+=1
        return
    else:
        raise ValueError("unknown operation")
    t["bal"][to]=t["bal"].get(to,0)+amount
    t["done"][i]=t["h"]

def verify(export,genesis_id,checkpoint):
    expect(set(export)=={"g","data"})
    g=export["g"]
    expect(rawcid(g)==genesis_id,"external genesis")
    index,hist,receipts=export["data"]
    expect(rawcid(index)==checkpoint,"external checkpoint")
    expect(set(g)=={"seats","network","supply","tag"} and g["network"]=="JOIN-1/TEST")
    expect(g["supply"]==100000 and iskey(g["tag"]) and len(g["seats"])==len(set(g["seats"]))==4)
    expect(all(iskey(x) for x in g["seats"]))
    chain=digest("genesis",g)
    t=dict(chain=chain,tip=chain,h=0,v=1,seats=g["seats"][:],spent=[],pool=100000,bal={},seq={},held={},done={})
    expect(hist["format"]=="join-blocks-1" and set(hist)=={"blocks","format"})
    expect(type(hist["blocks"])==list and len(hist["blocks"])<=64)
    for h,row in enumerate(hist["blocks"],1):
        p,cert=row["p"],row["votes"]
        expect(set(row)=={"p","votes"} and set(p)=={"body","sig"})
        body=p["body"]
        signature(t["seats"][(h-1)%4],"propose",chain,body,p["sig"])
        block_id=digest("block",body)
        expect(len(cert)==3 and set(cert)<=set(t["seats"]),"quorum")
        for k,sig in cert.items():
            signature(k,"vote",chain,[h,block_id],sig)
        v=t["v"]
        expected=dict(chain=chain,height=h,version=v,parent=t["tip"],action=body["action"])
        t["h"]=h
        execute(t,body["action"])
        expect(t["pool"]+sum(t["bal"].values())+sum(b["amount"] for b in t["held"].values())==100000)
        if v>=2:expected["root"]=digest("post-state",t)
        if v>=3:expected["receipts"]=digest("receipt-map",t["done"])
        expect(encoded(body)==encoded(expected),"wrong header")
        t["tip"]=block_id
    expect(encoded(receipts)==encoded(dict(format="join-receipts-1",receipts=t["done"])))
    expected=dict(format="join-checkpoint-1",chain=chain,h=t["h"],tip=t["tip"],history=rawcid(hist),receipts=rawcid(receipts))
    expect(encoded(index)==encoded(expected),"manifest")
    return t

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("export")
    p.add_argument("genesis_cid")
    p.add_argument("checkpoint_cid")
    args=p.parse_args()
    print(json.dumps(verify(load(args.export),args.genesis_cid,args.checkpoint_cid),sort_keys=True,indent=2))
