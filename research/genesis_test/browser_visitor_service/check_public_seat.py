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
for seal,_ in rows[-2:]:
    item, = seal["native_block"]["body"]["transactions"]
    refused(lambda:authorize(head,item))
cp = rows[-1][1]
now = cp["statement"]["issued_at"]
refused(lambda:verify_floor(head,cp,cp,profile,backend,now,now+10))
refused(lambda:verify_floor(head,rows[-2][1],cp,profile,backend,now,now+10))
refused(lambda:PublicRound.restore_h3_payment_floor(None))
print("PASS H5 rejects spent registration, spent payment, reused renewal and wrong floor")
