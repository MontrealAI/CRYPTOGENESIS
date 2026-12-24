"""Read-only checks on the real H5 archive. No guest, signer or network."""
import sys
from pathlib import Path
from recover_h5 import recover
from community_public_seat import authorize, verify_floor, PublicSeat
from community_public_round import PublicRound
from community_h5_policy import check
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

def refused(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")

profile,rows = recover(Path(sys.argv[1]))
backend = OpenSSLCrypto()
head = StandardNativeLedger(profile["genesis"],backend)
for seal,_ in rows:
    head = verify_certified(head,seal)

from community_cohort import Cohort, SEATS
from community_public_coordinator import Coordinator
from community_h5_policy import pin
from guarded_h2_round import RUNTIME
from types import SimpleNamespace
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    w=SimpleNamespace(run="d"*64,stop=500,guard=lambda:100)
    channels={}
    ids={}
    pins={}
    for i,n in enumerate(SEATS):
        ids[n]=str(i)*64
        device=str(i+1)*64
        row=dict(seat=n,runtime=RUNTIME,profile="fixture",identity=ids[n],height=5,
            tip=head.tip,state=head.state_commitment(),authority=False,pending=[],active_round=False,
            mount_read_only=True,runtime_inventory_verified=True,approval_sha256="a"*64,binding="b"*64)
        mount=SimpleNamespace(observe=lambda d=device:dict(device=d,mode="ro"))
        channels[n]=PublicSeat(n,mount,lambda r=row:r,None,device_pin=device,approval_pin="a"*64,
            approved_binding="b"*64,verify_window=w.guard)
        pins[n]=pin(row)
    rounds=PublicRound(Path(tmp),channels,ids,"fixture","f"*64,500)
    def inspect(p):
        return Cohort(rounds,head,profile,backend,w,p,None,None)
    refused(lambda:inspect(dict(pins,**{n:"0"*64})))
    assert not any(c.attempted for c in channels.values())
    cohort=inspect(pins)
    assert cohort.state=="observed"
    cp=rows[-1][1]
    refused(lambda:cohort.activate({},cp,cp,head.tip))
    assert cohort.state=="hold" and not any(c.attempted for c in channels.values())
    print("PASS H5 cohort fixture: changed seat and stale activation blocked before writable mount")
