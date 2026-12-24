"""H5 custody boundary checks. No vault, no signing and no dispatch."""
import tempfile
from pathlib import Path
from community_window import Window, durable_claims, LocalOwner, check, SCOPE, scope_for
from recover_h5 import recover
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from cryptogenesis.crypto import OpenSSLCrypto
import sys

def refuse(f,kind=ValueError):
    try:
        f()
    except kind:
        return
    raise AssertionError("unexpected acceptance")

run = "a"*64
def window():
    return Window(run,1100,lambda *_:times[2],clock=lambda:times[0],steady=lambda:times[1])

for index,value in enumerate((1100,100,False)):
    times = [1000,0,True]
    w = window()
    times[index] = value
    refuse(w.guard)
    times = [1000,0,True]
    refuse(w.guard)
w = window()
w.once(lambda:None)
refuse(lambda:w.once(lambda:None))
times[0] -= 1
refuse(w.guard)
print("PASS stop, monotonic deadline, protection loss, rollback, one unlock")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for kind in ("sponsor","block","renew","window"):
        durable_claims(root)(kind,"2",run)
        refuse(lambda:durable_claims(root)(kind,"2","b"*64),FileExistsError)
print("PASS restart refuses duplicate claims")
profile,rows = recover(Path(sys.argv[1]))
backend = OpenSSLCrypto()
head = StandardNativeLedger(profile["genesis"],backend)
for seal,_ in rows:
    head = verify_certified(head,seal)
scope = scope_for(head.chain_id,head.tip,profile["pin"])
history = dict(policy=profile["policy"],seals=[s for s,c in rows],checkpoints=[c for s,c in rows])
times = [1000,0,True]
class Locked(Exception): pass
def locked():
    raise Locked()
with tempfile.TemporaryDirectory() as tmp:
    def attempt(consistent):
        return LocalOwner(window(),head,profile,rows[-1][1],backend,scope,Path(tmp),
            unlock=locked,bind_sponsor=None,evidence=lambda:history,
            committed=lambda *_:consistent,abuse_check=lambda _:False)
    refuse(lambda:attempt(False))
    refuse(lambda:attempt(True),Locked)
    refuse(lambda:attempt(True),FileExistsError)
print("PASS H5 pre-unlock gate and spent window refusal")
