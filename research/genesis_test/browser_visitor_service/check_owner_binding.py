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


profile,rows = recover(Path(sys.argv[1]))
backend = OpenSSLCrypto()
head = StandardNativeLedger(profile["genesis"],backend)
for seal,_ in rows:
    head = verify_certified(head,seal)
scope = scope_for(head.chain_id,head.tip,profile["pin"])
history = dict(policy=profile["policy"],seals=[s for s,c in rows],checkpoints=[c for s,c in rows])
times = [1000,0,True]

from unittest.mock import patch
from community_window import NAMES
import community_ubuntu
from community_grant_gate import GrantGate
import sqlite3
from contextlib import closing
def marker():
    return dict(schema="community-00001-ubuntu-wallets/1",wallets=dict(
        accounts=dict(sponsor=None),witnesses={n:n for n in NAMES}))
def bind(*args): return None
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    def build():
        return LocalOwner(window(),head,profile,rows[-1][1],backend,scope,root,
            unlock=marker,bind_sponsor=bind,evidence=lambda:history,
            committed=lambda *_:True,abuse_check=lambda _:False)
    # Opaque markers exercise storage only. No signatures or substitute checkpoint.
    from types import SimpleNamespace
    import community_window as module
    from unittest.mock import Mock
    proxy=Mock(wraps=module.wallet)
    proxy.validate_wallet.side_effect=lambda name,b:{"name":name}
    fake=SimpleNamespace(make_policy=lambda values:profile["policy"]["witnesses"][next(iter(values))])
    with patch.object(module,"wallet",proxy),patch.object(module,"ledger",fake):
        obj=build()
        assert all(obj._keys[n]=={"name":n} for n in NAMES)
        assert not obj.ready and obj.window.entered
    with closing(obj.gate.connect()) as db,db:
        db.execute("INSERT INTO reservations VALUES (2,'pending','unsettled',1)")
    refuse(lambda:obj.gate.reconcile(head,[]))
    print("PASS owner marker storage and H5 unmatched reservation refusal | no signing")
