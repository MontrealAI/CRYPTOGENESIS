"""Disposable successor rehearsal. No AWS, network listeners or operating keys."""
from tempfile import TemporaryDirectory
import ast, getpass, json, os, pty, select, secrets, subprocess, sys, warnings
from contextlib import ExitStack
from pathlib import Path
from time import time
from hashlib import sha256

from cryptogenesis import archive, history, history_renewal, ledger, submission, wallet
from cryptogenesis.codec import canonical, loads
from qualification.native_relay import PeerRelay
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.live_admission_campaign import LiveNetwork
from qualification.live_admission import submit
from adapter import Journal
from operator_sponsor_handoff import SponsorHandoff
from operator_vault_binding import bind_sponsor

crypto = StandardCrypto()
seats = tuple(f"validator-{i}" for i in range(4))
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
initial=StandardNativeLedger(genesis,crypto)
chain=initial.chain_id
wpolicy=dict(schema=history.POLICY,chain_id=chain,version=1,witness_threshold=2,minimum_height=1,
    maximum_age_seconds=900,witnesses={n:{k:v for k,v in policy(n).items() if k!="version"} for n in witnesses})
digest=history.policy_digest(wpolicy)

def signed(actor, kind, payload, *, valid_for=6):
    body=fixture.ledger.transaction(kind,actor,payload,valid_for=valid_for)
    return ledger.envelope(body,wallet.sign_message(crypto,keys[actor],ledger.tx_message(body)))

def checkpoint():
    now=int(time())
    node=fixture.ledger
    stmt=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=digest,policy_version=1,
        height=node.height,block_id=node.tip,state_root=node.state_commitment(),
        issued_at=now,valid_until=now+wpolicy["maximum_age_seconds"])
    cp=history.assemble([history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]])
    anchor,wkeys=history.authenticate(wpolicy,digest,cp,at_unix=now,backend=crypto)
    history._observes_history(wkeys,anchor)(node,fixture.seals[-1]["native_block"])
    return cp,now

def exercise(fixture_passphrase, ceremony_source):
    global fixture
    with ExitStack() as resources:
        d=resources.enter_context(TemporaryDirectory())
        root=Path(d)
        fixture=resources.enter_context(LiveNetwork(root/'peers',initial,{k:keys[k] for k in seats},tls=True))
        fixture.start(seats)
        ingress=root/'peers'/seats[0]
        def include(item):
            assert submit(ingress,item,standard=True)['accepted']
            fixture.collect(fixture.ledger.height+1,seats)
        trust=root/"witness"
        head=root/"public"/"head.json"
        seals=root/"public"/"seals"
        bundle=root/"public"/"checkpoint.json"
        all_delivered=[]
        expected=[(3,"sponsor_account"),(4,"transfer")]
        accepted=[]
        include(signed("alice","transfer",{"to":"bob","amount":7}))
        include(signed("bob","transfer",{"to":"alice","amount":5}))
        preserved=fixture.ledger.tip
        preserved_id=submission.transaction_id(fixture.seals[1]["native_block"]["body"]["transactions"][0])
    
        def publish(first=False):
            h=fixture.ledger.height
            for i in ([1,2] if first else [h]):
                wallet.write_json(seals/f"{i:08d}.json",fixture.seals[i-1],max_bytes=3145728)
            arc=root/f"history-{h}.jsonl"
            archive.write_archive(arc,genesis,[x["native_block"] for x in fixture.seals])
            cp,at=checkpoint()
            if first:
                history_renewal.bootstrap(trust,arc,wpolicy,digest,cp,at_unix=at,minimum_height=2)
            else:
                history_renewal.advance(trust,arc,cp,at_unix=at)
            wallet.write_json(bundle,cp,replace=not first)
            wallet.write_json(head,{"height":h,"tip":fixture.ledger.tip},replace=not first)
    
        publish(first=True)
        view=submission.NativeWitnessedView(genesis,chain,trust,head,seals)
        pool=submission.TransactionPool(root/"pool",chain)
    
        def offer(item):
            txid=submission.transaction_id(item)
            pos=len(all_delivered)
            assert expected[pos]==(fixture.ledger.height+1,item["body"]["kind"])
            assert txid not in all_delivered and txid!=preserved_id
            all_delivered.append(txid)
            include(item)
            return {"accepted":True}
    
        class FixtureIntake:
            @staticmethod
            def offer(item):
                return offer(item)
    
        relay=PeerRelay(genesis,chain,head=head,seals=seals,intake=FixtureIntake())
    
        def submit_wire(raw):
            item=loads(raw)
            queued=pool.submit(item,view.current())
            assert queued["admitted_height"]==fixture.ledger.height
            assert queued["state"]=="queued"
            accepted.append(queued["id"])
            raise ConnectionError("acknowledgment deliberately lost after durable admission")
    
        def certified_receipt(txid):
            recovered=view.current()
            cp=wallet.read_json(bundle)
            anchor,_=history.authenticate(wpolicy,digest,cp,at_unix=int(time()),backend=crypto)
            assert anchor["height"]==recovered.height and anchor["block_id"]==recovered.tip
            proof=submission.browser_settlement(recovered,cp,
                lambda height: wallet.read_json(seals/f"{height:08d}.json")["native_block"]["body"],txid)
            assert proof["id"]==txid
            return {"id":txid,"height":proof["blocks"][-1]["height"],"tip":recovered.tip}
    
        def restart_journal():
            return Journal(root/"offers.sqlite",chain,view.current,submit_wire,certified_receipt)
    
        j=restart_journal()
        scope={"chain":chain,"floor_height":2,"floor_tip":preserved,
            "sponsor":"sponsor","sponsor_policy_sha256":sha256(canonical(policy("sponsor"))).hexdigest(),
            "first_nonce":0,"amount":100,"registration_fee":14,"grants":1,"ttl_blocks":6}
        scope_pin=sha256(canonical(scope)).hexdigest()
        signatures=[]
        encrypted=seal_fixture(wallet.wallet_document(keys["sponsor"]),fixture_passphrase,root)
        # Execute only the audited loader function; never run the ceremony main.
        unlock=audited_loader(ceremony_source)
        unlocked=unlock(encrypted,root)
        signer=bind_sponsor(unlocked,crypto,scope["sponsor_policy_sha256"])
        try:
            bind_sponsor(unlocked,crypto,"0"*64)
            raise AssertionError("wrong native sponsor policy was accepted")
        except ValueError as error:
            assert str(error)=="local sponsor wallet does not match the reviewed public policy"
        del unlocked
        def sign_local(msg):
            signatures.append(1)
            return signer(msg)
        def reopen_sponsor():
            return SponsorHandoff(root/"sponsor",scope=scope,expected_scope_sha256=scope_pin,
                verified_view=view.current,tip_at=view.history.tip_at,enqueue_once=submit_wire,
                verify_receipt=certified_receipt,sign_sponsor=sign_local)
        handoff=reopen_sponsor()

        for invalid_count in (True, False, 0, 3, 1.0):
            invalid_scope={**scope,"grants":invalid_count}
            invalid_pin=scope_pin if type(invalid_count) is float else sha256(canonical(invalid_scope)).hexdigest()
            try:
                SponsorHandoff(root/"scope-refusal",scope=invalid_scope,expected_scope_sha256=invalid_pin,
                    verified_view=view.current,tip_at=view.history.tip_at,enqueue_once=submit_wire,
                    verify_receipt=certified_receipt,sign_sponsor=sign_local)
                raise AssertionError("invalid grant count accepted")
            except ValueError as error:
                assert str(error)=="local sponsor scope does not match the reviewed pin"
        expected_sponsor=9799
        recipient="alice"
        for i in range(2):
            if i<1:
                visitor=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
                p=ledger.make_policy(visitor.values())
                who="wallet-"+sha256(canonical(p)).hexdigest()[:40]
                keys[who]=visitor
                sender=who
                body=view.current().transaction("sponsor_account","sponsor",
                    {"account":who,"policy":p,"amount":100},valid_for=6)
                proof=wallet.sign_message(crypto,visitor,ledger.proof_message(body))
                def operate(): return handoff.grant({"body":body,"proof":proof})
                if i==0:
                    bad={**body,"nonce":1}
                    try:
                        handoff.grant({"body":bad,"proof":proof})
                        raise AssertionError("second grant allowed before the first was certified")
                    except ValueError as error:
                        assert str(error)=="outside the authorized sponsor operations"
                    assert not signatures
                    try:
                        handoff.grant({"body":body,"proof":{}})
                        raise AssertionError("empty wallet possession proof accepted")
                    except ValueError:
                        assert not signatures
            else:
                item=signed(sender,"transfer",{"to":recipient,"amount":7})
                def operate(): return j.payment(canonical(item))
            if i<1:
                issued=operate()
                txid=accepted[-1]
                assert issued=={"id":txid,"status":"Unknown"}
                handoff=reopen_sponsor()
                assert operate()==issued and len(accepted)==i+1
                assert len(signatures)==i+1
                assert handoff.status(txid)==issued
            else:
                try:
                    operate()
                    raise AssertionError("expected deliberately lost acknowledgement")
                except ConnectionError:
                    pass
                txid=accepted[-1]
                j=restart_journal()
                assert operate()==txid and len(accepted)==i+1
                assert j.reconcile(txid)=={"id":txid,"status":"Unknown"}
            step=pool.drive_native(relay.snapshot,relay.offer,trust,batch=False)
            assert step=={"state":"delivery-attempted","id":txid,"peer_accepted":True}
            if i<1:
                assert handoff.status(txid)=={"id":txid,"status":"Unknown"}
            else:
                assert j.reconcile(txid)["status"]=="Unknown"
            publish()
            if i<1:
                assert handoff.status(txid)=={"id":txid,"status":"Finalized"}
            else:
                assert j.reconcile(txid)["receipt"]["height"]==i+3
            assert pool.drive_native(relay.snapshot,relay.offer,trust,batch=False)["state"]=="idle"
            assert pool.receipt(txid)["state"]=="certified"
        state=view.current().state["accounts"]
        assert view.history.tip_at(2)==preserved and fixture.ledger.height==4
        assert len(set(all_delivered))==2 and all_delivered==accepted
        assert state[sender]["balance"]==84 and state[recipient]["balance"]==96
        assert state["sponsor"]["balance"]==expected_sponsor-(100+14)
        assert state["fees"]["balance"]==14+3*9
        assert sum(account["balance"] for account in state.values())==10_000
        for seat in seats:
            status=fixture.status(seat,4)
            assert status['height']==4 and status['tip']==fixture.ledger.tip
        fixture.__exit__(None,None,None)
        assert not fixture.members and all(sock.fileno()==-1 for sock in fixture.sockets.values())
        print("PASS DISPOSABLE GPG VAULT + LOCAL SPONSOR | H2 FLOOR -> H3 NEW WALLET -> H4 PAYMENT TO ALICE | verified native mirror + stock pool/single relay | two lost ACKs; exact-ID public status; one-grant and Boolean scope guards | 3/4 + 2/3 | supply 10000 | four loopback TLS peer subprocesses agree at H4 and STOP confirmed")
    



def audited_loader(path):
    source=Path(path).read_text(); program=ast.parse(source)
    fn=next(x for x in program.body if isinstance(x,ast.FunctionDef) and x.name=="unlock")
    assert sha256(ast.get_source_segment(source,fn).encode()).hexdigest()==(
        "6cd14550894e3428e6e89ec718f7bfe1171feb3e8dd4fdf607d1537e2471d0bd")
    def require(condition):
        if not condition: raise ValueError("ceremony unlock refused")
    env={n:globals()[n] for n in ("getpass","json","os","subprocess","sys","tempfile","warnings")}
    env["require"]=require
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),
                 "<pinned local unlock function>","exec"),env)
    return env["unlock"]


def seal_fixture(document, passphrase, root):
    home=root/"fixture-encrypt-gpg"
    home.mkdir(mode=0o700)
    read,write=os.pipe()
    try:
        with os.fdopen(write,"wb") as secret:
            secret.write(passphrase.encode()+b"\n")
        result=subprocess.run(["/usr/bin/gpg","--no-options","--homedir",str(home),"--batch","--no-tty",
            "--pinentry-mode","loopback","--no-symkey-cache","--passphrase-fd",str(read),
            "--cipher-algo","AES256","--symmetric"],pass_fds=(read,),
            input=canonical({"wallets":{"sponsor":document}}),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            timeout=30,check=True)
        return result.stdout
    finally:
        os.close(read)


if __name__=="__main__":
    import tempfile
    if len(sys.argv)!=2:
        raise SystemExit("supply the reviewed ceremony source path, never a vault path")
    fixture_passphrase=secrets.token_urlsafe(32)
    pid, terminal=pty.fork()
    if pid==0:
        try:
            exercise(fixture_passphrase,sys.argv[1])
        except BaseException:
            import traceback
            traceback.print_exc()
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(1)
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)
    from time import monotonic
    stop=monotonic()+180
    pending=b""
    response=False
    while monotonic()<stop:
        if not select.select([terminal],[],[],max(0,stop-monotonic()))[0]:
            break
        try:
            chunk=os.read(terminal,65536)
        except OSError as error:
            if error.errno!=5: raise
            break
        if not chunk: break
        pending+=chunk
        if not response and b"Ubuntu TEST vault passphrase" in pending:
            os.write(terminal,fixture_passphrase.encode()+b"\n")
            response=True
    os.close(terminal)
    if monotonic()>=stop:
        os.kill(pid,9)
    _,status=os.waitpid(pid,0)
    if not response or os.waitstatus_to_exitcode(status)!=0:
        raise SystemExit("disposable unlock qualification failed: "+pending.decode("utf-8","replace").replace(fixture_passphrase,"[redacted]"))
    passed=[line.strip() for line in pending.decode().splitlines() if line.strip().startswith("PASS ")]
    if len(passed)!=1: raise SystemExit("missing isolated acceptance output")
    print(passed[0])

