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
from guarded_h2_round import GuardedRound, GuardedChannelHalt, FIELDS, RUNTIME
from field_h24 import stage_receipts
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

def checkpoint(*,at=None):
    now=int(time()) if at is None else at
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

    # Fault injections are disposable transport substitutes. The original claim
    # must fence re-instantiation, including an ACK lost after remote mutation.
    def boundary_case(name, expected_phase, expected_boundary):
        trial=root/name
        trial.mkdir(mode=0o700)
        attempts=[]
        maybe_applied=[]
        class Cut:
            def __init__(self,seat): self.seat=seat
            def call(self,op,*args,remaining):
                assert remaining>0
                attempts.append((self.seat,op))
                if name=="poll-frame" and op=="poll":
                    return {"frame":"{}"}
                assert op=="admit"
                if self.seat=="seat-b":
                    if name=="lost-ack":
                        maybe_applied.append(self.seat)
                        raise GuardedChannelHalt("reply-read-unconfirmed")
                    if name=="refusal":
                        return {"accepted":False,"duplicate":False,"reason":"DO-NOT-LOG"}
                maybe_applied.append(self.seat)
                return {"accepted":True,"duplicate":False,"id":digest("unified-live-transfer-v1",args[0])}
        def fresh_round():
            return GuardedRound(trial/"native",{n:Cut(n) for n in seats},seat_ids,profile,package,now+900)
        txid=transaction_id(grant); wire=canonical(grant)
        fail(lambda:fresh_round().offer_exact(parent,wire,txid,visitor,witness_keys))
        if name=="lost-ack":
            assert attempts==[("seat-a","admit"),("seat-b","admit")] and maybe_applied==["seat-a","seat-b"]
        elif name=="refusal":
            assert attempts==[("seat-a","admit"),("seat-b","admit")] and maybe_applied==["seat-a"]
        else:
            assert attempts==[(n,"admit") for n in seats]+[("seat-a","poll")]
        before=attempts[:]
        fail(lambda:fresh_round().offer_exact(parent,wire,txid,visitor,witness_keys))
        assert before==attempts
        got=stage_receipts(trial,txid)
        assert got["id"]==txid and "not settlement" in got["scope"]
        assert stage_receipts(trial,"0"*64)["receipts"]==[]
        observed={x["record"]:x for x in got["receipts"][0]["observed"]}
        assert observed["admit-seat-a-ack"]["boundary"]=="validated-ack"
        assert observed["first-failure"]["phase"]==expected_phase
        assert observed["first-failure"]["boundary"]==expected_boundary
        if name in ("lost-ack","refusal"):
            assert "admit-seat-b-start" in observed and "admit-seat-b-ack" not in observed
            assert "admit-seat-c-start" not in observed and "consensus-start" not in observed
        else:
            assert "consensus-start" in observed and "seal-received" not in observed
        assert not (trial/"native/grant-seal.json").exists()
        assert all(b"DO-NOT-LOG" not in p.read_bytes() for p in (trial/"native/grant-stage-receipts").iterdir())

    boundary_case("lost-ack","admit","reply-read-unconfirmed")
    boundary_case("refusal","admit","refused-reply")
    boundary_case("poll-frame","consensus","invalid-progress-frame")

    # Receipt-storage failure after an actual successful admit cannot transform
    # that admit into a refusal, continue to another seat, or permit replay.
    storage=root/"receipt-write-failure"
    storage.mkdir(mode=0o700)
    written=[]
    class Reply:
        def __init__(self,n): self.n=n
        def call(self,op,*args,remaining):
            assert op=="admit" and remaining>0
            written.append(self.n)
            return {"accepted":True,"duplicate":False,"id":digest("unified-live-transfer-v1",args[0])}
    def storage_run():
        return GuardedRound(storage/"native",{n:Reply(n) for n in seats},seat_ids,profile,package,now+900)
    original=wallet.write_json
    def reject_ack(path,*args,**kw):
        if Path(path).name=="admit-seat-a-ack.json":
            raise OSError("simulated write or fsync failure after validated reply")
        return original(path,*args,**kw)
    txid=transaction_id(grant); wire=canonical(grant)
    try:
        wallet.write_json=reject_ack
        try: storage_run().offer_exact(parent,wire,txid,visitor,witness_keys)
        except OSError: pass
        else: raise AssertionError("failed ACK persistence did not stop transport")
    finally: wallet.write_json=original
    assert written==["seat-a"]
    fail(lambda:storage_run().offer_exact(parent,wire,txid,visitor,witness_keys))
    assert written==["seat-a"]
    local=stage_receipts(storage,txid)
    assert [e["boundary"] for e in local["receipts"][0]["observed"]]==["attempt-began"]
    assert local["scope"]=="local-observation-only; not settlement or proof of non-admission"
    assert (storage/"native/grant-admit-claimed.json").is_file()

    def play(base,item,prev):
        txid=transaction_id(item); wire=canonical(item)
        assert txid!=prior_id
        advanced,seal=run.offer_exact(base,wire,txid,visitor,witness_keys)
        stage="grant" if base.height==2 else "payment"
        events=run.root/(stage+"-stage-receipts")
        assert all(wallet._read_regular(events/f"admit-{n}-ack.json",private=True)["id"]==txid for n in seats)
        assert wallet._read_regular(events/"seal-persisted.json",private=True)["boundary"]=="native-seal-file-written"
        assert not (events/"first-failure.json").exists()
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
    # Persist a disposable certified H3 on the previously checked scratch seat.
    floor,issued=checkpoint()
    from h3_payment_readback import certified_funded_floor
    profile_wire=canonical({"genesis":genesis,"chain":chain,"pin":witness_pin,"policy":wpolicy})
    parts=[canonical(s,max_bytes=h3.round_envelope_budget) for s in fixture.seals]
    witness_parts=[history._sign(w,keys[w],floor["statement"],wpolicy,crypto) for w in witnesses[:2]]
    witness_wire=canonical({"schema":"community-00001-owner-proof/1","height":3,
            "tip":h3.tip,"txid":transaction_id(grant),"checkpoint":history.assemble(witness_parts),
            "witness_fragments":witness_parts})
    pins={"profile":sha256(profile_wire).hexdigest(),"seals":[sha256(x).hexdigest() for x in parts],
          "owner_proof":sha256(witness_wire).hexdigest(),"genesis":sha256(canonical(genesis)).hexdigest(),
          "h2_tip":parent.tip,"h3_tip":h3.tip,"grant":transaction_id(grant)}
    def keyless(proofs=parts,**changes):
        return certified_funded_floor(profile_wire,proofs,witness_wire,pins|changes,crypto)
    from h3_return_binding import verified_return_binding
    browser_request={"body":grant["body"],"proof":grant["proof"]}
    browser_request["id"]=sha256(canonical(browser_request)).hexdigest()
    distinct=verified_return_binding(keyless(),canonical(browser_request))
    assert distinct["visitor_return"]=={"id":browser_request["id"],"account":visitor}
    assert distinct["native_grant_txid"]==transaction_id(grant)!=browser_request["id"]
    fail(lambda:verified_return_binding(keyless(),canonical(browser_request|{"id":transaction_id(grant)})))
    fail(lambda:verified_return_binding(keyless(),canonical(browser_request|{"proof":{}})))
    from h3_return_binding import verified_courier_return_projection
    courier=dict(kind="community-test-grant-request-v1",chain=chain,
                 floor={"height":2,"tip":parent.tip},body=grant["body"],proof=grant["proof"])
    courier["request_id"]=sha256(canonical(courier)).hexdigest()
    marker=dict(run_id="a"*64,request_id=courier["request_id"])
    scope_pin="a"*64
    bound,projection,status=verified_courier_return_projection(keyless(),canonical(courier),canonical(marker),expected_run=scope_pin)
    assert bound==distinct and projection==canonical(browser_request)
    assert status=={"id":browser_request["id"],"status":"Finalized"}
    fail(lambda:verified_courier_return_projection(keyless(),canonical(courier),canonical(marker),expected_run="b"*64))
    fail(lambda:verified_courier_return_projection(keyless(),canonical(courier|{"floor":{"height":2,"tip":"wrong"}}),canonical(marker),expected_run=scope_pin))
    fail(lambda:verified_courier_return_projection(keyless(),canonical(courier),canonical(marker|{"request_id":"0"*64}),expected_run=scope_pin))
    assert keyless()["grant_account"]==visitor
    assert keyless()["proposal"]==dict(amount=7,fee=9,recipient="alice",spend_nonce=0)
    fail(lambda:keyless(grant="0"*64))
    fail(lambda:keyless(h3_tip=parent.tip))
    fail(lambda:keyless(parts[:2]+[parts[2]+b"\n"]))
    third=fixture.seals[2]["native_block"]
    stored3=[*stored,(3,ledger.block_id(third["body"]),canonical(third).decode())]
    with sqlite3.connect(path) as test_db:
        test_db.execute("INSERT INTO blocks VALUES (?,?,?)",stored3[-1])
        test_db.execute("INSERT INTO votes VALUES (3)")
    floor3=sha256(canonical(floor)).hexdigest()
    wallet.write_json(home/"floor.json",floor3,replace=True)
    saved3=(path.read_bytes(),qp.read_bytes())
    def inspect3():
        return inspect_retained(home,seat,binding=h2_binding,genesis=genesis,chain=chain,
                blocks=stored3,stored_floor=floor3,snapshot=sql_snapshot,native_encode=canonical,height=3)
    assert inspect3()["height"]==3 and inspect3()["pending"]==0
    assert (path.read_bytes(),qp.read_bytes())==saved3
    future=home/seat/"round-4.db"
    future.touch(mode=0o600)
    fail(inspect3)
    future.unlink()
    with sqlite3.connect(path) as test_db:
        test_db.execute("INSERT INTO votes VALUES (4)")
    fail(inspect3)
    with sqlite3.connect(path) as test_db:
        test_db.execute("DELETE FROM votes WHERE height=4")
    assert inspect3()["height"]==3
    renewed,_=checkpoint(at=issued+1)
    origin=sha256(canonical(floor)).hexdigest()
    from h3_payment_readback import verified_h3_renewal
    scope=dict(tip_pin=h3.tip,retained_pin=origin,witness_policy=wpolicy,
               witness_pin=witness_pin,backend=crypto,now=issued+1,stop=issued+800)
    assert verified_h3_renewal(h3,floor,renewed,**scope)[0]["block_id"]==h3.tip
    fail(lambda:verified_h3_renewal(h3,floor,floor,**scope))
    fail(lambda:verified_h3_renewal(h3,floor,renewed,**(scope|{"now":issued})))
    fail(lambda:verified_h3_renewal(h3,floor,renewed,**(scope|{"stop":renewed["statement"]["valid_until"]})))
    restored.clear()
    class H3Pipe(HarnessPipe):
        def preflight(self,left):
            row=super().preflight(left)
            if self.n=="seat-d" and dirty_h3: row["pending"]=["unexpected-op"]
            return row
    def h3_round(where):
        return GuardedRound(where,{n:H3Pipe(n) for n in seats},seat_ids,profile,package,
                            issued+800,clock=lambda:issued+1)
    def restore_exact(r,**changes):
        kw=dict(tip_pin=h3.tip,retained_pin=origin,witness_policy=wpolicy,witness_pin=witness_pin,backend=crypto)
        kw.update(changes)
        return r.restore_h3_payment_floor(h3,{},floor,renewed,**kw)
    dirty_h3=True
    bad=h3_round(root/"dirty-h3-restore")
    fail(lambda:restore_exact(bad))
    assert restored==[] and not (bad.root/"restore-h3-claimed.json").exists()
    dirty_h3=False
    valid=h3_round(root/"clean-h3-restore")
    fail(lambda:restore_exact(valid,tip_pin=parent.tip))
    assert restored==[]
    from field_h34_payment_only import finish_current_payment
    payload=canonical(signed(visitor,"transfer",{"to":"alice","amount":7}))
    calls=[]
    def allowed(): calls.append("verified-window")
    def ready(row,proposal):
        assert row["persisted"]==list(seats) and proposal==keyless()["proposal"] and restored==list(seats)
        assert sent[2]==list(seats) and sent[3]==[]
        calls.append("serve-paid-wallet")
    def pay_once():
        assert calls.count("serve-paid-wallet")==1 and "received" not in calls
        calls.append("received")
        return payload
    def witnessed_once(txid,seal,tip):
        assert "witness" not in calls and advanced_tip_at_fixture(tip)
        assert (valid.root/"payment-seal.json").is_file()
        assert txid==transaction_id(loads(payload))
        calls.append("witness")
        from h3_payment_readback import verified_h4_for_witness
        sr=canonical(seal,max_bytes=h3.round_envelope_budget)+b"\n"
        request={"run_id":"1"*64,"height":4,"before_tip":h3.tip,
                 "seal_sha256":sha256(sr).hexdigest(),"txid":txid}
        request["request_id"]=sha256(canonical(request)).hexdigest()
        assert verified_h4_for_witness(funded,sr,request,"1"*64,txid,h3.tip)[0].tip==tip
        fail(lambda:verified_h4_for_witness(funded,sr,request,"2"*64,txid,h3.tip))
        fail(lambda:verified_h4_for_witness(funded,sr,request,"1"*64,transaction_id(grant),h3.tip))
        fail(lambda:verified_h4_for_witness(funded,sr+b"\n",request,"1"*64,txid,h3.tip))
        from owner_h4_witness import witnessed_payment_once
        spool=root/"witness-h4-spool";spool.mkdir(mode=0o700)
        scope={"run_id":"1"*64,"h3_tip":h3.tip,"payment_id":txid,"stop":issued+800}
        scope_pin=sha256(canonical(scope)).hexdigest()
        signatures=[]
        def sign_witnesses(head,now):
            assert head.tip==tip and now==issued+2
            signatures.append(head.tip)
            from owner_local_h4 import make_fragments, authority
            # Delegation cannot change the approved owner duration or run.
            a=dict(schema="community-00001-witness-only-h4/1",run_id="1"*64,
                   not_before=issued,stop=issued+800,proofs=pins,decision="5"*64,retained_pin=origin)
            wire=canonical(a)
            assert authority(wire,sha256(wire).hexdigest(),now)==a
            fail(lambda:authority(wire,"0"*64,now))
            fail(lambda:authority(wire,sha256(wire).hexdigest(),a["stop"]))
            from unittest.mock import patch
            local={w:keys[w] for w in witnesses[:2]}
            with patch("owner_local_h4.WITNESSES",tuple(witnesses[:2])):
                fail(lambda:make_fragments(funded,head,local,crypto,now,now+wpolicy["maximum_age_seconds"]))
                return make_fragments(funded,head,local,crypto,now,a["stop"])
        def witness(**change):
            options=dict(retained_pin=origin,scope=scope,scope_pin=scope_pin,
                         request=request,seal_raw=sr,backend=crypto,clock=lambda:issued+2,
                         verify_window=allowed,sign_witnesses=sign_witnesses)
            return witnessed_payment_once(spool,funded,renewed,**(options|change))
        fail(lambda:witness(scope_pin="0"*64))
        fail(lambda:witness(request=request|{"txid":transaction_id(grant)}))
        fail(lambda:witness(clock=lambda:issued+1))
        assert signatures==[] and not list(spool.iterdir())
        response=witness()
        fail(witness)
        assert signatures==[tip] and len(list(spool.iterdir()))==2
        return response
    def advanced_tip_at_fixture(tip): return fixture.ledger.height==4 and fixture.ledger.tip==tip
    # Use exact assembled retained witness bytes, not an independently re-signed
    # equivalent statement. Its bytes are the floor committed in this run.
    funded=keyless()
    origin=sha256(canonical(funded["retained"])).hexdigest()
    import threading
    from pending_remote import Frames
    from payment_provider_stdio import Guest, RemoteCohort, digest as scope_digest
    from payment_seat_mount import PaymentMount
    provider_scope=dict(run="1"*64,stop=int(time())+120,h3_tip=h3.tip,
                   devices={n:str(i)*64 for i,n in enumerate(seats,1)},decision="2"*64)
    sp=scope_digest(provider_scope)
    staged=[]
    claims=[]
    streams={}
    threads=[]
    errors=[]
    def stage(doc):
        assert list(sorted(doc["seats"]))==list(seats)
        got=scope_digest(doc)
        staged.append(got)
        return got
    def assert_provider_window():
        assert time()<provider_scope["stop"]
    def claim(run,seat,commitment,receipt):
        assert run==provider_scope["run"] and commitment==staged[-1] and seat not in claims
        claims.append(seat)
    class DisposableMount:
        mode="ro"
        def __init__(self,device):self.device=device
        def observe(self):return dict(device=self.device,mode=self.mode)
        def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
            consume_barrier();recheck_ro();self.mode="rw";return open_fixed_stock()
        def close(self):self.mode="closed"
    class DisposableStock(HarnessPipe):
        def close(self):pass
    def run_guest(g,channel,read_fd,write_fd):
        try:g.serve(channel)
        except Exception as exc:errors.append(exc)
        finally:os.close(read_fd);os.close(write_fd)
    for n in seats:
        def attest(n=n):
            return {**HarnessPipe(n).preflight(1),"mount_read_only":True,"binding":"3"*64,"approval_sha256":"4"*64}
        def opener(approval,n=n):
            assert approval=="4"*64 and n in claims
            return DisposableStock(n)
        device=provider_scope["devices"][n]
        wrapper=PaymentMount(n,DisposableMount(device),attest,opener,device_pin=device,approval_pin="4"*64,
                             approved_binding="3"*64,verify_window=assert_provider_window)
        g=Guest(n,wrapper,provider_scope,sp,independent_pin=lambda:staged[-1],consume_claim=claim,
                attach_inputs=dict(check_renewal=assert_provider_window,stock_restore=({},{"retained":funded["retained"],"renewed":renewed}),
                    funded_wallet=visitor,chain=chain,payment_id_lookup=lambda:transaction_id(loads(payload))),
                verify_window=assert_provider_window)
        gr,cw=os.pipe();cr,gw=os.pipe()
        c=Frames(cr,cw,max_frame=3<<20,stop=provider_scope["stop"])
        def disconnect(cr=cr,cw=cw):os.close(cr);os.close(cw)
        streams[n]=(c,disconnect)
        server=Frames(gr,gw,max_frame=3<<20,stop=provider_scope["stop"])
        th=threading.Thread(target=run_guest,args=(g,server,gr,gw),daemon=True);th.start();threads.append(th)
    remotes=RemoteCohort(streams,provider_scope,sp,stage,assert_provider_window)
    valid.channels=remotes.channels
    valid.clock=lambda:issued+2
    def complete_payment():
        return finish_current_payment(valid,funded,{},renewed,tip_pin=h3.tip,retained_pin=origin,
                 backend=crypto,verify_window=allowed,ready_for_safari=ready,
                 receive_payment_once=pay_once,witness_h4_once=witnessed_once)
    try:
        h4,a4,r4=complete_payment()
        fail(complete_payment)
    finally:
        remotes.close()
        for th in threads:th.join(timeout=5)
    assert not errors and claims==list(seats) and not any(th.is_alive() for th in threads)
    print("PASS FRAMED H4 INTEGRATION | four real pipes, original-device barrier fixture, native payment and confirmed close")
    assert restored==list(seats) and calls.count("received")==calls.count("witness")==1
    print("PASS COLD H3 PAYMENT ONLY | no second grant, single payment after four restores and two witnesses")
    assert r4["balances"][visitor]==84 and r4["balances"]["alice"]==96 and r4["supply"]==10000
    assert all(s==list(seats) for s in (*sent.values(),*accepted.values())) and h4.height==4
    print("PASS GUARDED H2→H4 STOCK ROUND | exact offline H2 disk copy; active/future state refusal; one grant and one transfer; two external witness handoffs; four measurements each; duplicate admit/accept and prior ID refused")
