"""Keyless detached full native replay and exact-once receipt verification."""
from pathlib import Path
from hashlib import sha256
import json,sys
from cryptogenesis import wallet_sdk,sdk,potential_research as P
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
def load(p):return json.loads(p.read_bytes())
base=Path(sys.argv[1]);mode=sys.argv[2];required=13 if mode=="fallback" else 12
cold=base/"roles/keyless";profile=load(cold/"profile.json")
H=NativeHistory(profile["genesis"],profile["chain_id"],lambda n:load(cold/"seals"/f"{n:03d}.json"))
retained=load(base/"cold-result.json")["head"];l,blocks=H.advance(required,retained["block_id"],checkpoint=retained)
assert state_head(l)==retained
receipts={}
for block in blocks:
    for tx in block["body"]["transactions"]:
        b=tx["body"];p=b.get("payload",{})
        if b["kind"]==P.KIND and p["action"]=="settle":
            ref=p["input"]["ref"];assert ref not in receipts
            i=transaction_id(tx);r=wallet_sdk.certify(blocks,i)
            claim=l.state[P.FIELD]["claims"][ref]
            assert r["height"]==claim["paid"]==block["body"]["height"] and r["chain_id"]==profile["chain_id"] and claim["status"]=="paid"
            receipts[ref]=dict(height=r["height"],transaction_id=i,exact_once=True,atoms=P.BOOK[ref]["order"]["winner"]["atoms"])
assert set(receipts)=={"SEC","AB","ECO"}
assert sum(x["atoms"] for x in receipts.values())==10_007_000
assert int(sdk.native_supply(l)["total"])==P.OPEN+sum(x["atoms"] for x in receipts.values())
assert l.state["accounts"]["Owner"]["balance"]==P.OPEN
print(json.dumps(dict(scope="keyless separate local complete native round proof replay and actual SDK exact-once receipt extraction",head=retained,receipts=receipts,mode=mode),sort_keys=True,indent=2))
