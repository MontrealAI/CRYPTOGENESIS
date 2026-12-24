"""One proof from check_possession.mjs on stdin. No authority or dispatch."""
from pathlib import Path
from types import SimpleNamespace
import sys,json
from community_screen import Screen
from community_h5_policy import pin, PROFILE
from community_public_relay import VisitorRelay
from community_public_coordinator import Coordinator
from public_visitor_application import CommunityVisitorApplication,FRONT,digest,hexsha
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from recover_h5 import recover
proof=json.load(sys.stdin)
profile,rows=recover(Path(sys.argv[1]))
head=StandardNativeLedger(profile["genesis"],OpenSSLCrypto())
for seal,_ in rows:head=verify_certified(head,seal)
before=head.state_commitment()
w=SimpleNamespace(guard=lambda:1)
ticks=[1]
screen=Screen(w,clock=lambda:ticks[0])
wire=canonical(proof)
assert screen(head,"grant",wire) and before==head.state_commitment()
assert not screen(head,"grant",wire)
ticks[0]+=2
proof["proof"]={}
assert not screen(head,"grant",canonical(proof))
print("PASS 25 TEST possession, immediate repeat and missing proof refusal, unchanged H5")
assets={k:k.encode() for k in FRONT}
relay=VisitorRelay(head.chain_id,verified_head=lambda:head,protected=lambda:True,exchange=None,admit_budget=None)
def build(host):
 p=dict(mode=PROFILE,origin="https://"+host,chain=head.chain_id,room="0"*64,
        assets_sha256=digest({k:hexsha(v) for k,v in assets.items()}))
 return CommunityVisitorApplication(profile=p,expected_profile_sha256=digest(p),assets=assets,
                                    admission=relay,snapshot=lambda:None,enabled=True)
app=build("8.8.8.8")
assert app.handle("GET","/",host="other.test")[0]==404
for host in ("127.0.0.1","169.254.169.254","224.0.0.1","10.0.0.1","08.8.8.8"):
 try:build(host)
 except ValueError:continue
 raise AssertionError()
print("PASS pinned public IPv4 binding, private and alternate host refusal, no network")
