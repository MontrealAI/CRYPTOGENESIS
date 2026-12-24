"""One serialized operation at a time, four independent durable acknowledgements."""
from hashlib import sha256
import time
from cryptogenesis import history, wallet
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import private_directory
from qualification.live_admission import LiveRoutes
from qualification.unified_network import verify_certified
from guarded_h2_round import GuardedRound, SEATS, FIELDS, ensure, outcome, RUNTIME
from community_h5_policy import check, validate_head, pin, TIP
from community_public_seat import authorize, verify_floor


def retain(root,stage,seat,result,limit):
    path=root/(stage+"-"+seat+"-accepted.json")
    wallet.write_json(path,result,max_bytes=limit)
    check(wallet._read_regular(path,private=True,max_bytes=limit)==result)
    return sha256(canonical(result,max_bytes=limit)).hexdigest()


class PublicRound(GuardedRound):
    def restore_h2(self,*args,**kwargs):
        raise ValueError("not an H2 window")

    def restore_h3_payment_floor(self,*args,**kwargs):
        raise ValueError("not an H3 window")

    def restore_public(self,head,roster,retained,renewed,profile,backend,*,floor_tip):
        check(not hasattr(self,"cursor") and pin(floor_tip)==TIP)
        self.cursor = None
        anchor,keys = verify_floor(head,retained,renewed,profile,backend,int(self.clock()),self.deadline)
        for seat in SEATS:
            report=self.channels[seat].preflight(self.left())
            self.measure(seat,head,report)
            check(report["status"]=="verified" and report["authority"] is False
                  and report["package_sha256"]==self.kit_digest and report["chain"]==head.chain_id
                  and report["active_round"] is False and report["runtime_inventory_verified"] is True
                  and report["local_fence_verified"] is True)
        wallet.write_json(self.root/"public-restore-claimed.json",dict(tip=head.tip,height=head.height))
        for seat in SEATS:
            self.measure(seat,head,self.call(seat,"restore",roster,dict(retained=retained,renewed=renewed)))
        self.cursor = (head.height,head.tip)
        self.pending = None
        return anchor,keys

    def offer_exact(self,parent,wire,expected_id,witness_keys,*,pause=time.sleep):
        check(self.cursor==(parent.height,parent.tip) and self.pending is None)
        self.left()
        check(type(wire) is bytes and 0<len(wire)<=parent.round_envelope_budget)
        item=loads(wire,max_bytes=parent.round_envelope_budget)
        check(canonical(item)==wire and authorize(parent,item)==expected_id)
        stage="h"+str(parent.height+1)
        self.cursor=None
        # Atomic fence precedes all admission. No retry or reopen if any response is uncertain.
        wallet.write_json(self.root/(stage+"-admit-claimed.json"),{"id":expected_id,"parent":parent.tip})
        events=private_directory(self.root/(stage+"-stage-receipts"),"private stage receipt directory required")
        def note(name,phase,boundary,seat=None):
            # All names, phase, boundary and seats are local bounded enums.  A started
            # receipt means attempt begun, not bytes written or native application.
            wallet.write_json(events/(name+".json"),
                {"schema":"community-00001-stage-receipt/1","id":expected_id,"parent":parent.tip,
                 "phase":phase,"boundary":boundary,"seat":seat})
        def fault(phase,boundary,seat=None):
            note("first-failure",phase,boundary,seat)

        peer_id=digest("unified-live-transfer-v1",item)
        for n in SEATS:
            note("admit-"+n+"-start","admit","attempt-began",n)
            try:
                result=self.call(n,"admit",item)
            except (Exception,KeyboardInterrupt) as exc:
                fault("admit",outcome(exc),n)
                raise
            valid=(isinstance(result,dict) and result.get("accepted") is True
                   and result.get("duplicate") is False and result.get("id")==peer_id)
            if not valid:
                boundary="unexpected-reply"
                if isinstance(result,dict) and result.get("duplicate") is True:
                    boundary="duplicate-reply"
                elif isinstance(result,dict) and result.get("accepted") is False and result.get("duplicate") is False:
                    boundary="refused-reply"
                fault("admit",boundary,n)
                raise ValueError("stock seat did not admit exact fresh operation")
            note("admit-"+n+"-ack","admit","validated-ack",n)
        note("consensus-start","consensus","all-admit-acks")
        try: anchor=LiveRoutes(parent,governed=True).anchor
        except Exception:
            fault("consensus","local-anchor-failed")
            raise
        frames={}
        observed=set()
        seal=None
        sealed_by=None
        while seal is None:
            for n in SEATS:
                inbound=[frames[x] for x in SEATS if x!=n and x in frames]
                for frame in inbound or [[]]:
                    try:
                        reply=self.call(n,"poll",frame)
                    except (Exception,KeyboardInterrupt) as exc:
                        fault("consensus",outcome(exc),n)
                        raise
                    try:
                        outgoing=loads(reply["frame"].encode("ascii"),max_bytes=parent.round_envelope_budget)
                        ensure(set(outgoing)==FIELDS and canonical(outgoing["anchor"])==canonical(anchor)
                               and type(outgoing["messages"]) is list and len(outgoing["messages"])<=6,
                               "guarded seat returned different progress")
                        candidate=reply.get("seal")
                    except Exception:
                        fault("consensus","invalid-progress-frame",n)
                        raise
                    frames[n]=outgoing
                    if n not in observed:
                        note("consensus-"+n+"-first-frame","consensus","validated-frame",n)
                        observed.add(n)
                    if candidate is not None:
                        seal,sealed_by=candidate,n
                        break
                if seal is not None: break
            if seal is None:
                try: pause(min(self.left(),0.05))
                except Exception:
                    fault("consensus","poll-wait-ended")
                    raise
        note("seal-received","seal","candidate-received",sealed_by)
        try:
            block=seal["native_block"]
            ensure(block["body"]["transactions"]==[item] and len(block["certificate"])==3
                   and set(block["certificate"]).issubset(SEATS),"wrong native certified operations or quorum")
            advanced=verify_certified(parent,seal,witness_keys=witness_keys)
            ensure(advanced.height==parent.height+1 and block["body"]["parent_hash"]==parent.tip,"wrong next native block")
        except Exception:
            fault("seal","invalid-native-seal",sealed_by)
            raise
        try: wallet.write_json(self.root/(stage+"-seal.json"),seal,max_bytes=parent.round_envelope_budget)
        except Exception:
            fault("seal","seal-file-not-confirmed",sealed_by)
            raise
        note("seal-persisted","seal","native-seal-file-written",sealed_by)
        validate_head(advanced)
        self.pending=(expected_id,parent.tip,advanced.tip)
        return advanced,seal

    def accept_witnessed(self,parent,seal,witness_response,policy,witness_pin,previous,backend,expected_id):
        check(self.cursor is None and self.pending is not None and self.pending[:2]==(expected_id,parent.tip))
        stage="h"+str(parent.height+1)
        block=seal["native_block"]
        ids=[transaction_id(x) for x in block["body"]["transactions"]]
        sha=sha256(canonical(seal,max_bytes=parent.round_envelope_budget)).hexdigest()
        ensure(ids==[expected_id] and len(block["certificate"])==3
               and witness_response.get("schema")=="community-00001-next-checkpoint/1"
               and witness_response.get("txid")==expected_id and witness_response.get("seal_digest")==sha,
               "witness response differs from the exact native operation")
        claim=wallet._read_regular(self.root/(stage+"-admit-claimed.json"),private=True)
        ensure(claim=={"id":expected_id,"parent":parent.tip} and
               wallet._read_regular(self.root/(stage+"-seal.json"),private=True,
                                    max_bytes=parent.round_envelope_budget)==seal,
               "native seal differs from original guarded operation")
        fragments=witness_response["witness_fragments"]
        ensure(type(fragments) is list and len(fragments)==2,"expected exact two-of-three witness parts")
        cp=history.assemble(fragments)
        ensure(cp==witness_response["checkpoint"],"witness fragments do not reproduce the returned checkpoint")
        anchored,keys=history.authenticate(policy,witness_pin,cp,at_unix=int(self.clock()),
            minimum_height=parent.height+1,previous=previous,backend=backend)
        advanced=verify_certified(parent,seal,witness_keys=keys)
        history._observes_history(keys,anchored)(advanced,block)
        ensure(advanced.height==anchored["height"]==parent.height+1,"wrong witnessed height")
        ensure(self.pending==(expected_id,parent.tip,advanced.tip) and
               cp["statement"]["valid_until"]>self.deadline,"wrong phase or checkpoint expiry")
        self.pending=None
        self.left()
        wallet.write_json(self.root/(stage+"-witnessed.json"),witness_response)
        # Do not re-apply a partly committed witness response after restart.
        wallet.write_json(self.root/(stage+"-accept-claimed.json"),{"id":expected_id,"tip":advanced.tip})
        receipt=None
        retained={}
        for n in SEATS:
            result=self.call(n,"accept",seal,fragments)
            ensure(result["height"]==advanced.height and result["tip"]==advanced.tip
                   and result["ids"]==[expected_id] and result["checkpoint"]==cp
                   and type(result["receipts"]) is list and len(result["receipts"])==1,
                   "guarded seat did not persist the exact witnessed block")
            retained[n]=retain(self.root,stage,n,result,parent.round_envelope_budget)
            if receipt is None: receipt=result["receipts"][0]
            ensure(result["receipts"]==[receipt],"guarded seat settlement proofs disagree")
            self.measure(n,advanced)
        state={n:x["balance"] for n,x in advanced.state["accounts"].items()}
        row={"id":expected_id,"parent_tip":parent.tip,"chain":parent.chain_id,"height":advanced.height,
             "tip":advanced.tip,"native":len(block["certificate"]),"witnesses":len(cp["approvals"]),
             "valid_until":cp["statement"]["valid_until"],"persisted":list(SEATS),
             "balances":state,"supply":sum(state.values()),"acceptance_pins":retained}
        wallet.write_json(self.root/(stage+"-complete.json"),row)
        check(row["supply"]==10000)
        self.cursor=(advanced.height,advanced.tip)
        return advanced,anchored,row
