"""Disposable successor rehearsal. No AWS, network listeners or operating keys."""
from tempfile import TemporaryDirectory
from pathlib import Path
from time import time
from hashlib import sha256

from cryptogenesis import archive, history, history_renewal, ledger, submission, wallet
from cryptogenesis.codec import canonical, loads
from qualification.native_relay import PeerRelay
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from guarded_h2_round import GuardedRound, FIELDS, RUNTIME
from seat_resume_h2 import inspect_retained
from qualification.live_admission import LiveRoutes
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from reconcile import sql_snapshot
import sqlite3, os, json

crypto = StandardCrypto()
seats = ("seat-a","seat-b","seat-c","seat-d")
gov = tuple(f"governor-{i}" for i in range(4))
witnesses = tuple(f"witness-{i}" for i in range(3))
accounts = {"alice":100,"bob":100,"fees":0,"sponsor":9799,"recipient":1}
keys = {n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        for n in (*seats,*gov,*witnesses,*accounts)}

def policy(n): return ledger.make_policy(keys[n].values())

genesis=ledger.make_genesis({n:{"balance":b,"policy":policy(n)} for n,b in accounts.items()},
    {n:policy(n) for n in seats},name="Disposable Block 2 successor rehearsal",pq_only=True,
    validator_replacement=True,validator_capacity="valueless-bounded-validator-expansion-v2",
    native_rounds=True,sustained_rounds=True,governors={n:policy(n) for n in gov},
    native_asset={"symbol":"TEST","decimals":0},
    native_fees={"collector":"fees","transfer":9,"registration":14})
fixture=SealingFixture(StandardNativeLedger(genesis,crypto),seats,keys)
chain=fixture.ledger.chain_id
wpolicy=dict(schema=history.POLICY,chain_id=chain,version=1,witness_threshold=2,minimum_height=1,
    maximum_age_seconds=900,witnesses={n:{k:v for k,v in policy(n).items() if k!="version"} for n in witnesses})
witness_pin=history.policy_digest(wpolicy)

def signed(actor, kind, payload, *, valid_for=6):
    body=fixture.ledger.transaction(kind,actor,payload,valid_for=valid_for)
    return ledger.envelope(body,wallet.sign_message(crypto,keys[actor],ledger.tx_message(body)))

def checkpoint():
    now=int(time())
    node=fixture.ledger
    stmt=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=witness_pin,policy_version=1,
        height=node.height,block_id=node.tip,state_root=node.state_commitment(),
        issued_at=now,valid_until=now+wpolicy["maximum_age_seconds"])
    cp=history.assemble([history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]])
    anchor,wkeys=history.authenticate(wpolicy,witness_pin,cp,at_unix=now,backend=crypto)
    history._observes_history(wkeys,anchor)(node,fixture.seals[-1]["native_block"])
    return cp,now


fixture.include(signed("alice","transfer",{"to":"bob","amount":7}))
fixture.include(signed("bob","transfer",{"to":"alice","amount":5}))
parent=fixture.ledger
retained,now=checkpoint()
retained_anchor,witness_keys=history.authenticate(wpolicy,witness_pin,retained,at_unix=now,backend=crypto)
prior_id=submission.transaction_id(fixture.seals[-1]["native_block"]["body"]["transactions"][0])
profile=sha256(b"fixture profile").hexdigest()
package=sha256(b"fixture package").hexdigest()
seat_ids={seat:sha256(seat.encode()).hexdigest() for seat in seats}
def fail(call):
    try: call()
    except (ValueError,FileExistsError): return
    raise AssertionError("unsafe transition accepted")
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    home=root/"fake-seat-volume"
    home.mkdir(mode=0o700)
    seat=seats[0]
    local=home/seat/"local"
    local.mkdir(mode=0o700,parents=True)
    (home/seat).chmod(0o700)
    h2_binding=sha256(b"fixture binding").hexdigest()
    stored_floor=sha256(canonical(retained)).hexdigest()
    for n,v in (("approval.json",{}),("vote.json",{}),("binding.json",h2_binding),
                ("consumed.json",h2_binding),("floor.json",stored_floor)):
        wallet.write_json(home/n,v)
    # Privately constructed disposable copies of the exact stock DB schemas.
    path=local/"ledger.sqlite3"
    db=sqlite3.connect(path)
    db.execute("CREATE TABLE metadata(key,value)")
    db.execute("CREATE TABLE blocks(height,id,data)")
    db.execute("CREATE TABLE votes(height)")
    db.executemany("INSERT INTO metadata VALUES (?,?)",[
        ("genesis",canonical(genesis).decode()),("validator",seat)])
    stored=[(i,ledger.block_id(s["native_block"]["body"]),canonical(s["native_block"]).decode())
            for i,s in enumerate(fixture.seals,1)]
    db.executemany("INSERT INTO blocks VALUES (?,?,?)",stored)
    db.execute("INSERT INTO votes VALUES (2)")
    db.commit(); db.close(); path.chmod(0o600)
    qp=home/seat/"pending.db"
    db=sqlite3.connect(qp)
    db.execute("CREATE TABLE chain(slot,id)")
    db.execute("INSERT INTO chain VALUES (1,?)",(chain,))
    db.execute("CREATE TABLE pending(id,actor,nonce,envelope)")
    db.commit(); db.close(); qp.chmod(0o600)
    base_bytes=(path.read_bytes(),qp.read_bytes())
    def inspect():
        return inspect_retained(home,seat,binding=h2_binding,genesis=genesis,chain=chain,
            blocks=stored,stored_floor=stored_floor,snapshot=sql_snapshot,native_encode=canonical)
    assert inspect()["tip"]==parent.tip and (path.read_bytes(),qp.read_bytes())==base_bytes
    wallet.write_json(home/"active.json",3)
    fail(inspect)
    (home/"active.json").unlink()
    dp=home/seat/"round-3.db"
    dp.touch(mode=0o600)
    fail(inspect)
    dp.unlink()
    assert inspect()["pending"]==0

    sent={2:[],3:[]}; accepted={3:[],4:[]}; restored=[]
    candidate={"seal":None}
    def measure(n):
        h=fixture.ledger
        return {"seat":n,"runtime":RUNTIME,"profile":profile,"identity":seat_ids[n],
                "height":h.height,"tip":h.tip,"state":h.state_commitment(),"pending":[]}

    class HarnessPipe:
        def __init__(self,n): self.n=n
        def preflight(self,left):
            assert left>0
            return {**measure(self.n),"status":"verified","authority":False,"chain":chain,
                    "package_sha256":package,"active_round":False,
                    "runtime_inventory_verified":True,"local_fence_verified":True}
        def call(self,op,*args,remaining):
            assert remaining>0
            if op=="restore":
                assert self.n not in restored; restored.append(self.n)
                return measure(self.n)
            if op=="measure": return measure(self.n)
            if op=="admit":
                item=args[0]; h=fixture.ledger.height
                assert self.n not in sent[h]
                sent[h].append(self.n)
                candidate["item"]=item; candidate["base"]=fixture.ledger; candidate["seal"]=None
                return {"accepted":True,"duplicate":False,"id":digest("unified-live-transfer-v1",item)}
            if op=="poll":
                h=candidate["base"]
                assert sent[h.height]==list(seats)
                frame={k:None for k in FIELDS}
                frame.update(anchor=LiveRoutes(h,governed=True).anchor,messages=[])
                if candidate["seal"] is None:
                    fixture.include(candidate["item"])
                    candidate["seal"]=fixture.seals[-1]
                return {"frame":canonical(frame).decode(),"seal":candidate["seal"]}
            assert op=="accept"
            next_seal,parts=args
            advanced=fixture.ledger
            assert self.n not in accepted[advanced.height]
            accepted[advanced.height].append(self.n)
            cp=history.assemble(parts)
            txid=transaction_id(next_seal["native_block"]["body"]["transactions"][0])
            packet=submission.browser_settlement(advanced,cp,
                lambda k:fixture.seals[k-1]["native_block"]["body"],txid,advanced.height)
            return {"height":advanced.height,"tip":advanced.tip,"ids":[txid],"checkpoint":cp,
                    "receipts":[{"certificate":next_seal["native_block"]["certificate"],"packet":packet}]}

    run=GuardedRound(root/"closed-round",{n:HarnessPipe(n) for n in seats},seat_ids,profile,package,now+900)
    assert run.restore_h2(parent,{},retained,retained)["persisted"]==list(seats)
    fresh=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
    p=ledger.make_policy(fresh.values())
    visitor="wallet-"+sha256(canonical(p)).hexdigest()[:40]
    keys[visitor]=fresh
    body=parent.transaction("sponsor_account","sponsor",{"account":visitor,"amount":100,"policy":p},valid_for=6)
    grant=ledger.envelope(body,wallet.sign_message(crypto,keys["sponsor"],ledger.tx_message(body)),
                         proof=wallet.sign_message(crypto,fresh,ledger.proof_message(body)))

    def play(base,item,prev):
        txid=transaction_id(item); wire=canonical(item)
        assert txid!=prior_id
        advanced,seal=run.offer_exact(base,wire,txid,visitor,witness_keys)
        fail(lambda:run.offer_exact(base,wire,txid,visitor,witness_keys))
        cp,_=checkpoint()
        statement=cp["statement"]
        parts=[history._sign(w,keys[w],statement,wpolicy,crypto) for w in witnesses[:2]]
        response={"schema":"community-00001-next-checkpoint/1","txid":txid,
            "seal_digest":sha256(canonical(seal,max_bytes=base.round_envelope_budget)).hexdigest(),
            "witness_fragments":parts,"checkpoint":history.assemble(parts)}
        fail(lambda:run.accept_witnessed(base,seal,{**response,"txid":prior_id},wpolicy,witness_pin,prev,crypto,txid))
        nxt,anchor,row=run.accept_witnessed(base,seal,response,wpolicy,witness_pin,prev,crypto,txid)
        fail(lambda:run.accept_witnessed(base,seal,response,wpolicy,witness_pin,prev,crypto,txid))
        return nxt,anchor,row

    h3,a3,r3=play(parent,grant,retained_anchor)
    assert r3["balances"][visitor]==100 and r3["height"]==3
    h4,a4,r4=play(h3,signed(visitor,"transfer",{"to":"alice","amount":7}),a3)
    assert r4["balances"][visitor]==84 and r4["balances"]["alice"]==96 and r4["supply"]==10000
    assert all(s==list(seats) for s in (*sent.values(),*accepted.values())) and h4.height==4
    print("PASS GUARDED H2→H4 STOCK ROUND | exact offline H2 disk copy; active/future state refusal; one grant and one transfer; two external witness handoffs; four measurements each; duplicate admit/accept and prior ID refused")
