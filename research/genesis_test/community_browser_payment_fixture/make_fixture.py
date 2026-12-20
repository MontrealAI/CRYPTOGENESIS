from base64 import b32encode
from hashlib import sha256
from pathlib import Path
from time import time
import sys
import json
from cryptogenesis import history,ledger,submission,wallet
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

crypto=StandardCrypto()
seats=tuple(f"validator-{i}" for i in range(4))
gov=tuple(f"governor-{i}" for i in range(4))
witnesses=tuple(f"witness-{i}" for i in range(3))
accounts={"alice":100,"bob":100,"fees":0,"sponsor":9799,"recipient":1}
keys={n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for n in (*seats,*gov,*witnesses,*accounts)}
def policy(n): return ledger.make_policy(keys[n].values())
genesis=ledger.make_genesis({n:{"balance":b,"policy":policy(n)} for n,b in accounts.items()},
    {n:policy(n) for n in seats},name="SOVEREIGN Community TEST 00001",pq_only=True,
    validator_replacement=True,validator_capacity="valueless-bounded-validator-expansion-v2",
    native_rounds=True,sustained_rounds=True,governors={n:policy(n) for n in gov},
    native_asset={"symbol":"TEST","decimals":0},
    native_fees={"collector":"fees","transfer":9,"registration":14})
fixture=SealingFixture(StandardNativeLedger(genesis,crypto),seats,keys)
initial=fixture.ledger
wpolicy=dict(schema=history.POLICY,chain_id=initial.chain_id,version=1,witness_threshold=2,minimum_height=1,
             maximum_age_seconds=3600,witnesses={n:{k:v for k,v in policy(n).items() if k!="version"} for n in witnesses})
pin=history.policy_digest(wpolicy)
history.require_dual_family_witnesses(wpolicy)
profile=dict(genesis=genesis,chain=initial.chain_id,policy=wpolicy,pin=pin)
def sign(actor,to,amount):
    body=fixture.ledger.transaction("transfer",actor,{"to":to,"amount":amount})
    return ledger.envelope(body,wallet.sign_message(crypto,keys[actor],ledger.tx_message(body)))
def include(item):
    fixture.include(item)
    body=fixture.seals[-1]["native_block"]["body"]
    l=fixture.ledger
    now=int(time())
    stmt=dict(schema=history.STATEMENT,chain_id=l.chain_id,policy_digest=pin,policy_version=1,
              height=l.height,block_id=l.tip,state_root=l.state_commitment(),issued_at=now,valid_until=now+3600)
    cp=history.assemble([history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]])
    anchor,wkeys=history.authenticate(wpolicy,pin,cp,at_unix=now,backend=crypto)
    history._observes_history(wkeys,anchor)(l,fixture.seals[-1]["native_block"])
    txid=submission.transaction_id(item)
    receipt=[dict(certificate=fixture.seals[-1]["native_block"]["certificate"],
                  packet=submission.browser_settlement(l,cp,lambda h:body,txid,l.height,at_unix=now))]
    return cp,receipt
rows=[]
p0=sign("sponsor","recipient",5)
rows.append(include(p0))
p1=sign("alice","bob",7)
pool_dir=Path(sys.argv[1])/"pool"
pool_dir.mkdir(mode=0o700)
pool=submission.TransactionPool(pool_dir,initial.chain_id)
pending=pool.submit(p1,fixture.ledger)
assert pending["state"]=="queued" and pending["id"]==submission.transaction_id(p1),pending
rows.append(include(p1))
assert fixture.ledger.state["accounts"]["alice"]["balance"]==84
assert fixture.ledger.state["accounts"]["bob"]["balance"]==107
assert sum(x["balance"] for x in fixture.ledger.state["accounts"].values())==10000
objects={}
def put(value):
    data=canonical(value,max_bytes=3145728)
    cid="b"+b32encode(bytes([1,85,18,32])+sha256(data).digest()).decode("ascii").rstrip("=").lower()
    objects[cid]=data.decode()
    return cid
p=put(profile)
prev=None
feeds=[]
for i,(seal,(cp,r)) in enumerate(zip(fixture.seals,rows,strict=True),1):
    c=dict(schema="node-native-chunk-1",profile=p,height=i,previous=prev,
           seals=put(seal),receipts=put(r),checkpoints=put(cp))
    prev=put(c)
    ids=[submission.transaction_id(t) for t in seal["native_block"]["body"]["transactions"]]
    feeds.append(dict(schema="node-native-feed-2",entries=[dict(chain=initial.chain_id,height=i,cid=prev,
                  tip=cp["statement"]["block_id"],ids=ids)]))
    if i==1:
        first=put({**{k:[c[k]] for k in ("seals","receipts","checkpoints")},
                   "schema":"join-native-history-1","profile":p})
        pins=dict(cid=first,chain=initial.chain_id,pin=pin,height=1,head=sha256(canonical(cp)).hexdigest(),tip=cp["statement"]["block_id"])
Path(sys.argv[1],"test-evidence.json").write_text(json.dumps(dict(objects=objects,feeds=feeds,pins=pins,
    wire=canonical(p1).decode(),id=submission.transaction_id(p1)),separators=(",",":")))
