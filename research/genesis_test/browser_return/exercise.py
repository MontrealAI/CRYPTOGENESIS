"""Disposable TEST fixture derived from #292 make_fixture.py. No sockets or AWS."""
from hashlib import sha256
from pathlib import Path
import subprocess, importlib.util
from trial_grants import checked_message
from time import time
import sys
import json
from cryptogenesis import history,ledger,submission,wallet
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
import trial_grants
web=Path(sys.argv[1]).resolve()
for path,pin in (
    (web/"port.py","d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658"),
    (web/"worker.js","279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01"),
    (Path(trial_grants.__file__),"e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b")):
    assert sha256(path.read_bytes()).hexdigest()==pin
crypto=StandardCrypto()
seats=tuple(f"validator-{i}" for i in range(4))
gov=tuple(f"governor-{i}" for i in range(4))
witnesses=tuple(f"witness-{i}" for i in range(3))
accounts={"alice":100,"bob":100,"fees":0,"sponsor":9799,"recipient":1}
keys={n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for n in (*seats,*gov,*witnesses,*accounts)}
def policy(n): return ledger.make_policy(keys[n].values())
genesis=ledger.make_genesis({n:{"balance":b,"policy":policy(n)} for n,b in accounts.items()},
    {n:policy(n) for n in seats},name="Disposable browser return TEST",pq_only=True,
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
rows.append(include(sign("alice","bob",7)))
spec=importlib.util.spec_from_file_location("stock_port",web/"port.py")
port=importlib.util.module_from_spec(spec)
spec.loader.exec_module(port)
pins=dict(chain=initial.chain_id,pin=pin,height=1,head=sha256(canonical(rows[0][0])).hexdigest(),
          tip=fixture.ledger.tip)
def parts():
    return dict(profile=canonical(profile).decode(),
        seals=[canonical(s,max_bytes=3145728).decode() for s in fixture.seals],
        receipts=[canonical(r).decode() for _,r in rows],
        checkpoints=[canonical(cp).decode() for cp,_ in rows])
def snapshot():
    latest=dict(pins,height=fixture.ledger.height,tip=fixture.ledger.tip,head=sha256(canonical(rows[-1][0])).hexdigest())
    payload=parts()
    return dict(payload=payload,rows=port.Reader(port.decode_parts(payload),latest).rows)
def call(slot,kind,**kw):
    if kind in ("grant","pay"):
        kw.update(history=snapshot(),floor=pins)
    client.stdin.write(json.dumps(dict(slot=slot,chain=initial.chain_id,request=dict(kind=kind,**kw)))+"\n")
    client.stdin.flush()
    return json.loads(client.stdout.readline())
if __name__ == "__main__":
    with subprocess.Popen(["node",str(Path(__file__).with_name("exercise.mjs")),str(web/"pq.js")],
                          text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as client:
        wallets=[call(i,"identify") for i in range(2)]
        roster=[(x["account"],x["policy"]) for x in wallets]
        for i,(account,_) in enumerate(roster):
            result=call(i,"grant",account=account)
            message=checked_message(fixture.ledger,initial.chain_id,roster,result["body"],result["proof"])
            item=ledger.envelope(result["body"],wallet.sign_message(crypto,keys["sponsor"],message),proof=result["proof"])
            rows.append(include(item))
        sender,recipient=[name for name,_ in roster]
        proofs=[]
        for nonce,amount in enumerate((7,5)):
            if nonce:
                assert call(0,"identify")==wallets[0]
                assert port.payment_receipt(parts(),pins,proofs[0]["id"])==proofs[0]
            result=call(0,"pay",nonce=nonce,amount=amount,fee=9,to=recipient,**{"from":sender})
            item=json.loads(result["wire"])
            assert result["wire"]==canonical(item).decode() and submission.transaction_id(item)==result["id"]
            rows.append(include(item))
            proofs.append(port.payment_receipt(parts(),pins,result["id"]))
            assert proofs[-1]["signed"]==3 and proofs[-1]["amount"]==amount and proofs[-1]["fee"]==9
        assert proofs[0]["id"]!=proofs[1]["id"]
        assert port.payment_receipt(parts(),pins,proofs[0]["id"])==proofs[0]
        data=port.decode_parts(parts())
        latest=dict(pins,height=5,tip=fixture.ledger.tip,head=sha256(canonical(rows[-1][0])).hexdigest())
        history_rows=port.Reader(data,latest).rows
        assert history_rows[-1]["accounts"][sender]==[70,2]
        assert history_rows[-1]["accounts"][recipient]==[112,0]
        assert sum(a[0] for a in history_rows[-1]["accounts"].values())==10000
        call(0,"check",anchor=pins,history=dict(rows=history_rows,payload=dict(profile=parts()["profile"])),proofs=proofs,
             floor=dict(chain=initial.chain_id,height=4,tip=proofs[0]["tip"]))
        client.stdin.close()
        assert client.wait()==0
        print("PASS disposable native TEST | two grants | 7 then 5 TEST | 3/4 + 2/3 | both receipts | sender 70 | recipient 112 | supply 10000 | simulated route withdrawal and stale prefix")
