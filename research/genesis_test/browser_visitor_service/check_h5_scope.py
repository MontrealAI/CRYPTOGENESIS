import json, sys, tempfile
from pathlib import Path
from recover_h5 import recover
from public_visitor_admission import CommunityH5Admission, digest
import community_h5_policy as h5
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import verify_certified

profile, rows = recover(Path(sys.argv[1]))
history = dict(policy=profile["policy"],seals=[x[0] for x in rows],checkpoints=[x[1] for x in rows])
head = StandardNativeLedger(profile["genesis"], OpenSSLCrypto())
for seal in history["seals"]:
    head = verify_certified(head,seal)
scope = h5.scope_for(head.chain_id, head.tip, profile["pin"])
def refuse(*args):
    raise RuntimeError("signing and dispatch forbidden")
def rejected(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")
with tempfile.TemporaryDirectory() as tmp:
    def compose(s):
        return CommunityH5Admission(Path(tmp)/"journal.db",scope=s,expected_scope_sha256=digest(s),
            verified_view=lambda:head,tip_at=lambda i:rows[i-1][1]["statement"]["block_id"],
            read_history=lambda:history,sign_sponsor=refuse,enqueue_once=refuse)
    app=compose(scope)
    h5.check(h5.validate_head(head)==100)
    for k,v in dict(amount=26,fee=13,first_nonce=3,max_grants=101,reserve=5670).items():
        rejected(lambda:compose(dict(scope,tranche={**scope["tranche"],k:v})))
    for i in range(101):
        h5.check(h5.capacity(i+2,9571-i*39)==100-i)
        rejected(lambda:h5.capacity(i+2,9570-i*39))
    rejected(lambda:h5.capacity(103,10000))
    print("H5 SCOPE",digest(scope),"100 slots, cost 3900, reserve 5671",flush=True)
    rejected(lambda:app.grant(b"x"*131073))
    rejected(lambda:app.payment(b"{}"))
    app._busy.acquire()
    try:
        rejected(lambda:app.status("0"*64))
        rejected(lambda:app.grant(b"{}"))
    finally:
        app._busy.release()
    print("OVERSIZE, MALFORMED AND CONCURRENT REFUSED")
    import time
    if int(time.time())>=rows[-1][1]["statement"]["valid_until"]:
        rejected(lambda:app._verify_history(None))
        print("EXPIRED CHECKPOINT REFUSED")
    else:
        app._verify_history(None)
        print("FRESH CHAIN VERIFIED")
