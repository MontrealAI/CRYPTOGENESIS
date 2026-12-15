"""Build links offline for authenticated private delivery. No signing keys or authorization here."""
from base64 import b64encode
import argparse, secrets
from urllib.parse import urlsplit
from pathlib import Path
from verify import verify,encoded,iskey,rawcid,load,expect

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("genesis",type=Path)
    p.add_argument("--new",nargs=4,metavar="PUB")
    p.add_argument("--origins",nargs="+",required=True)
    p.add_argument("--recovery",nargs=2,metavar=("EXPORT","EXPECTED_CHECKPOINT_CID"))
    a=p.parse_args()
    origins=[s.rstrip("/") for s in a.origins]
    expect(1<=len(origins)<=4 and len(set(origins))==len(origins),"origins")
    for o in origins:
        u=urlsplit(o)
        expect(u.hostname and not u.username and not u.password and not u.query and not u.fragment
               and not u.path and (u.scheme=="https" or (u.scheme=="http" and u.hostname=="127.0.0.1")),"origin")
    if a.new:
        expect(not a.recovery and len(set(a.new))==4 and all(map(iskey,a.new)),"roster")
        with a.genesis.open("xb") as f:
            f.write(encoded(dict(network="JOIN-1/TEST",tag=secrets.token_hex(32),supply=100000,seats=a.new)))
    g=load(a.genesis)
    expect(len(g["seats"])==len(set(g["seats"]))==4 and all(map(iskey,g["seats"])))
    cfg=dict(g=g,gateways=origins,relays=[o.replace("http","ws",1)+"/mesh" for o in origins])
    if a.recovery:
        name,pin=a.recovery
        state=verify(load(name),rawcid(g),pin)
        cfg["anchor"]=dict(h=state["h"],tip=state["tip"],cid=pin)
    print("Genesis CID",rawcid(g))
    for o in origins:
        print(o+"/#"+b64encode(encoded(cfg)).decode())

if __name__=="__main__":
    main()
