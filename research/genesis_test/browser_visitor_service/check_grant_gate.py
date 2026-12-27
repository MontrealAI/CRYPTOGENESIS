import tempfile
from pathlib import Path
from types import SimpleNamespace
import community_grant_gate as g
from community_owner_pipe import encode

def attempt(gate,nonce,identity,valid=True):
    policy=dict(test=identity)
    head=SimpleNamespace(chain_id="fixture",state=dict(accounts=dict(sponsor=dict(nonce=nonce))))
    payload=dict(amount=25,fee=14,account="wallet-"+g.pin(policy)[:40],policy=policy)
    wire=encode(dict(body=dict(actor="sponsor",kind="sponsor_account",chain_id="fixture",nonce=nonce,payload=payload),proof={}))
    return gate.reserve(head,wire,lambda *_:valid)

def blocked(*args):
    try: attempt(*args)
    except ValueError: return
    raise AssertionError("unexpected admission")

with tempfile.TemporaryDirectory() as root:
    root=Path(root)
    original=g.validate_head
    try:
        g.validate_head=lambda h:102-h.state["accounts"]["sponsor"]["nonce"]
        t=1000
        gate=g.GrantGate(root,initialize=True,clock=lambda:t)
        blocked(gate,2,1,False)
        assert attempt(gate,2,1)
        gate=g.GrantGate(root,clock=lambda:t)
        blocked(gate,3,2)
        t+=1
        blocked(gate,2,2)
        blocked(gate,3,1)
        blocked(gate,4,2)
        for n in range(3,102):
            assert attempt(gate,n,n)
            t+=1
        blocked(gate,102,102)
        print("PASS storage fixture: restart, duplicates, gap, pacing, refusal and 100 cap")
    finally:
        g.validate_head=original
