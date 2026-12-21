"""Disposable successor rehearsal. No AWS, network listeners or operating keys."""
from tempfile import TemporaryDirectory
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
from operator_grant_courier import make_request, operator_package, coordinator_offer, hold_locally
from private_h2_h4_run import Run, pin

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

if __name__=="__main__":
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
            height=proof["blocks"][-1]["height"]
            certified=wallet.read_json(seals/f"{height:08d}.json")["native_block"]
            return {"id":txid,"height":height,"tip":recovered.tip,"chain":chain,
                    "parent_tip":certified["body"]["parent_hash"],"native":len(certified["certificate"]),
                    "witnesses":len(cp["approvals"]),"valid_until":cp["statement"]["valid_until"],
                    "persisted":[seat for seat in seats if fixture.status(seat,height)["tip"]==recovered.tip],
                    "balances":{n:r["balance"] for n,r in recovered.state["accounts"].items()},
                    "supply":sum(r["balance"] for r in recovered.state["accounts"].values())}
    
        def restart_journal():
            return Journal(root/"offers.sqlite",chain,view.current,submit_wire,certified_receipt)
    
        j=restart_journal()
        scope={"chain":chain,"floor_height":2,"floor_tip":preserved,
            "sponsor":"sponsor","sponsor_policy_sha256":sha256(canonical(policy("sponsor"))).hexdigest(),
            "first_nonce":0,"amount":100,"registration_fee":14,"grants":1,"ttl_blocks":6}
        scope_pin=sha256(canonical(scope)).hexdigest()
        signatures=[]
        def sign_local(msg):
            signatures.append(1)
            return wallet.sign_message(crypto,keys["sponsor"],msg)
        def reopen_sponsor():
            return SponsorHandoff(root/"sponsor",scope=scope,expected_scope_sha256=scope_pin,
                verified_view=view.current,tip_at=view.history.tip_at,enqueue_once=hold_locally,
                verify_receipt=certified_receipt,sign_sponsor=sign_local)
        handoff=reopen_sponsor()

        for invalid_count in (True, False, 0, 3, 1.0):
            invalid_scope={**scope,"grants":invalid_count}
            invalid_pin=scope_pin if type(invalid_count) is float else sha256(canonical(invalid_scope)).hexdigest()
            try:
                SponsorHandoff(root/"scope-refusal",scope=invalid_scope,expected_scope_sha256=invalid_pin,
                    verified_view=view.current,tip_at=view.history.tip_at,enqueue_once=hold_locally,
                    verify_receipt=certified_receipt,sign_sponsor=sign_local)
                raise AssertionError("invalid grant count accepted")
            except ValueError as error:
                assert str(error)=="local sponsor scope does not match the reviewed pin"
        field_plan={"chain":chain,"floor_tip":preserved,"seats":list(seats),"gateway":"fixture-gateway",
                    "alice":"alice","grant_scope_sha256":scope_pin,"deadline_utc":int(time())+600}
        arming={"plan_pin":pin(field_plan),"deadline_utc":field_plan["deadline_utc"],
                "stop_cleanup_armed":True,"covered":list(seats)+["fixture-gateway"],
                "cash_increment_zero":True,"private_https_authenticated":True}
        def reopen_run():
            return Run(root/"run",field_plan,pin(field_plan),scope,lambda:arming,
                       view.current,view.history.tip_at,certified_receipt)
        field=reopen_run()
        def read_anchor():
            cp=wallet.read_json(bundle)
            h,_=history.authenticate(wpolicy,digest,cp,at_unix=int(time()),backend=crypto)
            return {"chain":h["chain_id"],"height":h["height"],"tip":h["block_id"],
                    "witnesses":len(cp["approvals"]),"valid_until":cp["statement"]["valid_until"]}
        field.accept_h2_renewal(read_anchor)
        def read_four_restored():
            return {"chain":chain,"height":2,"tip":preserved,"pending":0,"active_round":False,
                    "persisted":[seat for seat in seats if fixture.status(seat,2)["tip"]==preserved]}
        field.accept_h2_restore(read_four_restored)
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
                exchange=root/"authenticated-fixture-exchange"
                exchange.mkdir(mode=0o700)
                request_path=exchange/"request.json"
                response_path=exchange/"operator-response.json"
                gateway={"body":body,"proof":proof}
                gateway_id=pin(gateway)
                request_id=field.stage_browser_grant(canonical({**gateway,"id":gateway_id}),request_path)
                request=make_request(scope,body,proof)
                assert request["request_id"]==request_id
                bad=exchange/"changed-request.json"
                wallet.write_json(bad,{**request,"body":{**body,"nonce":1}})
                try:
                    operator_package(handoff,bad,request_id,response_path)
                    raise AssertionError("changed inbound request accepted")
                except ValueError:
                    assert not signatures and not response_path.exists()
                noncanonical=exchange/"noncanonical.json"
                noncanonical.write_bytes(b" "+request_path.read_bytes())
                noncanonical.chmod(0o600)
                try:
                    operator_package(handoff,noncanonical,request_id,response_path)
                    raise AssertionError("noncanonical inbound request accepted")
                except ValueError:
                    assert not signatures and not response_path.exists()
                staged=operator_package(handoff,request_path,request_id,response_path)
                original_response=response_path.read_bytes()
                handoff=reopen_sponsor()
                assert operator_package(handoff,request_path,request_id,response_path)==staged
                assert response_path.read_bytes()==original_response and len(signatures)==1 and not accepted
                tampered_output=exchange/"conflicting-operator-output.json"
                wallet.write_json(tampered_output,{"unexpected":True})
                try:
                    operator_package(handoff,request_path,request_id,tampered_output)
                    raise AssertionError("conflicting output overwritten")
                except ValueError as error:
                    assert str(error)=="a different signed output is already staged"
                    assert len(signatures)==1 and not accepted
                def dispatch(path=response_path):
                    return coordinator_offer(scope,request_path,request_id,path,root/"claims",
                        view.current,view.history.tip_at,submit_wire,handoff.status)
                response=wallet.read_json(response_path)
                changed=exchange/"tampered-response.json"
                wallet.write_json(changed,{**response,"request_id":"0"*64})
                try:
                    dispatch(changed)
                    raise AssertionError("wrong request ID accepted")
                except ValueError:
                    assert not accepted
                forged=exchange/"invalid-native-signature.json"
                malformed={**response["envelope"],"signatures":{}}
                wallet.write_json(forged,{**response,"envelope":malformed,
                                         "txid":submission.transaction_id(malformed)})
                try:
                    dispatch(forged)
                    raise AssertionError("invalid native signatures accepted")
                except ValueError:
                    assert not accepted and not (root/"claims"/(request_id+".json")).exists()
                def operate():
                    return field.grant_once(request_path,request_id,response_path,submit_wire)
                if i==0:
                    bad={**body,"nonce":1}
                    try:
                        handoff.grant({"body":bad,"proof":proof})
                        raise AssertionError("second grant allowed before the first was certified")
                    except ValueError as error:
                        assert str(error)=="outside the authorized sponsor operations"
                    assert len(signatures)==1
                    try:
                        handoff.grant({"body":body,"proof":{}})
                        raise AssertionError("empty wallet possession proof accepted")
                    except ValueError:
                        assert len(signatures)==1
            else:
                item=signed(sender,"transfer",{"to":recipient,"amount":7})
                def operate(): return field.payment_once(canonical(item),submit_wire)
            if i<1:
                issued=operate()
                txid=accepted[-1]
                assert issued=={"id":txid,"status":"Unknown"}
                handoff=reopen_sponsor()
                field=reopen_run()
                assert operate()==issued and len(accepted)==i+1
                assert len(signatures)==i+1
                assert handoff.status(txid)==issued
            else:
                answer=operate()
                txid=accepted[-1]
                assert answer=={"id":txid,"status":"Unknown"}
                field=reopen_run()
                assert operate()==answer and len(accepted)==i+1
                assert field.status(txid)==answer
            step=pool.drive_native(relay.snapshot,relay.offer,trust,batch=False)
            assert step=={"state":"delivery-attempted","id":txid,"peer_accepted":True}
            if i<1:
                assert handoff.status(txid)=={"id":txid,"status":"Unknown"}
            else:
                assert field.status(txid)["status"]=="Unknown"
            publish()
            if i<1:
                assert handoff.status(txid)=={"id":txid,"status":"Finalized"}
                assert field.accept_h3(lambda:certified_receipt(txid))["height"]==3
                assert field.publish_browser_status(gateway_id,root/"status")=={"id":gateway_id,"status":"Finalized"}
            else:
                assert field.accept_h4(lambda:certified_receipt(txid))["height"]==4
                assert field.publish_browser_status(txid,root/"status")=={"id":txid,"status":"Finalized"}
                try:
                    field.accept_safari(lambda:{"browser":"local-webkit","native_verified":True,
                                                "id":txid,"tip":fixture.ledger.tip})
                    raise AssertionError("local browser incorrectly satisfied the physical Safari gate")
                except ValueError as err:
                    assert str(err)=="exact physical Safari verification is absent"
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
        def apply_stop():
            fixture.__exit__(None,None,None)
        def read_stop():
            assert not fixture.members and all(sock.fileno()==-1 for sock in fixture.sockets.values())
            return {"stopped":list(seats)+["fixture-gateway"],"temporary_access_removed":True,
                    "temporary_controls_retired":True}
        assert field.stop(apply_stop,read_stop)["temporary_access_removed"]
        try:
            field.payment_once(canonical(item),submit_wire)
            raise AssertionError("field coordinator accepted input after STOP")
        except ValueError as err:
            assert str(err)=="run is stopped or has begun shutdown"
        print("PASS DURABLE H2-H4 PRIVATE COORDINATOR | H2 FLOOR -> H3 NEW WALLET -> H4 PAYMENT TO ALICE | verified native mirror + stock pool/single relay | noncanonical request and tampered response/signature refused; two lost ACKs; no duplicate signing or enqueue; exact-ID public status | 3/4 + 2/3 | supply 10000 | four loopback TLS peers agree at H4 and STOP; physical Safari gate still held")
    
