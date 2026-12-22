"""Guarded stock-stdio H2 restore and two exact next-operation callbacks.

No AWS/API client, signing function, network listener, or peer credentials.
The caller supplies the four existing independently authenticated stdio pipes
and verified operational deadline, and owns the independent shutdown path.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import time

from cryptogenesis import history, wallet
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import private_directory
from qualification.live_admission import LiveRoutes
from qualification.unified_network import verify_certified

SEATS=("seat-a","seat-b","seat-c","seat-d")
RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
FIELDS={"anchor","timeout","announcement","prevote","prior","decision","messages"}


def ensure(ok,message):
    if not ok: raise ValueError(message)


class GuardedChannelHalt(ValueError):
    """Static local boundary label; never retains command, reply or exception text."""
    def __init__(self,boundary):
        super().__init__("guarded channel did not provide a validated result")
        self.boundary=boundary


def outcome(exc):
    boundaries={"before-transport","command-write-unconfirmed","reply-read-unconfirmed","reply-decode-failed"}
    if isinstance(exc,GuardedChannelHalt) and exc.boundary in boundaries:
        return exc.boundary
    return "no-validated-response"


class GuardedRound:
    def __init__(self, directory, channels, ids, profile, kit_digest, deadline, *, clock=time.time):
        ensure(set(channels)==set(ids)==set(SEATS) and len(set(ids.values()))==4,
               "four original authenticated stock pipes are required")
        self.root=private_directory(directory,"private evidence directory required")
        self.channels,self.ids,self.profile,self.kit_digest,self.deadline,self.clock=(
            channels,ids,profile,kit_digest,deadline,clock)

    def left(self):
        seconds=self.deadline-self.clock()
        ensure(seconds>0,"operating stop time reached")
        return seconds

    def call(self, seat, operation, *args):
        try:
            remaining=self.left()
        except ValueError:
            raise GuardedChannelHalt("before-transport") from None
        return self.channels[seat].call(operation,*args,remaining=remaining)

    def measure(self, seat, ledger, measured=None):
        m=measured if measured is not None else self.call(seat,"measure")
        expect={"seat":seat,"runtime":RUNTIME,"profile":self.profile,"identity":self.ids[seat],
                "height":ledger.height,"tip":ledger.tip,"state":ledger.state_commitment(),"pending":[]}
        ensure(all(m.get(k)==v for k,v in expect.items()),"stock native seat measurement differs")
        return expect

    def restore_h2(self, ledger, roster, retained, renewed):
        ensure(ledger.height==2,"restore only the exact old H2 chain")
        for n in SEATS:
            read=self.channels[n].preflight(self.left())
            expect={"seat":n,"runtime":RUNTIME,"profile":self.profile,"identity":self.ids[n],
                 "status":"verified","authority":False,"package_sha256":self.kit_digest,
                 "chain":ledger.chain_id,"height":2,"tip":ledger.tip,"state":ledger.state_commitment(),
                 "pending":[],"active_round":False,"runtime_inventory_verified":True,
                 "local_fence_verified":True}
            ensure(all(read.get(k)==v for k,v in expect.items()),"H2 guest preflight did not match the pin")
        # Do not try to reopen a half-restored cohort after any failure.
        wallet.write_json(self.root/"restore-claimed.json",{"height":2,"tip":ledger.tip})
        wallet.write_json(self.root/"retained-h2.json",retained)
        wallet.write_json(self.root/"renewed-h2.json",renewed)
        for n in SEATS:
            observed=self.call(n,"restore",roster,{"retained":retained,"renewed":renewed})
            self.measure(n,ledger,observed)
        row={"chain":ledger.chain_id,"height":2,"tip":ledger.tip,"pending":0,
             "active_round":False,"persisted":list(SEATS)}
        wallet.write_json(self.root/"restored-h2.json",row)
        return row

    def restore_h3_payment_floor(self, head, roster, retained, renewed, *,
                                 tip_pin, retained_pin, witness_policy, witness_pin, backend):
        """Restore only an already-certified H3; does not admit a grant or payment."""
        ensure(head.height==3 and head.tip==tip_pin
               and sha256(canonical(retained)).hexdigest()==retained_pin,
               "restore requires the exact certified H3 floor")
        history.require_dual_family_witnesses(witness_policy)
        ensure(witness_policy["witness_threshold"]==2 and len(witness_policy["witnesses"])==3
               and len(retained["approvals"])==len(renewed["approvals"])==2,
               "expected two distinct history witnesses")
        previous,_=history.authenticate(witness_policy,witness_pin,retained,
                at_unix=retained["statement"]["issued_at"],minimum_height=3,backend=backend)
        current,_=history.authenticate(witness_policy,witness_pin,renewed,at_unix=int(self.clock()),
                minimum_height=3,previous=previous,backend=backend)
        ensure(all(x["height"]==3 and x["block_id"]==tip_pin
                   and x["state_root"]==head.state_commitment() for x in (previous,current))
               and current["issued_at"]>previous["issued_at"]
               and self.deadline<renewed["statement"]["valid_until"],
               "witness renewal must preserve the exact H3 floor and cover the run")
        for n in SEATS:
            read=self.channels[n].preflight(self.left())
            expect={"seat":n,"runtime":RUNTIME,"profile":self.profile,"identity":self.ids[n],
                    "status":"verified","authority":False,"package_sha256":self.kit_digest,
                    "chain":head.chain_id,"height":3,"tip":tip_pin,"state":head.state_commitment(),
                    "pending":[],"active_round":False,"runtime_inventory_verified":True,
                    "local_fence_verified":True}
            ensure(all(read.get(k)==v for k,v in expect.items()),"H3 guest preflight did not match the pin")
        self.left()
        stamp={"height":3,"tip":tip_pin,"retained":retained_pin,
               "renewed":sha256(canonical(renewed)).hexdigest()}
        fd=os.open(self.root/"restore-h3-claimed.json",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(stamp)+b"\n");f.flush();os.fsync(f.fileno())
        wallet.sync_directory(self.root)
        for n in SEATS:
            observed=self.call(n,"restore",roster,{"retained":retained,"renewed":renewed})
            self.measure(n,head,observed)
        row={"chain":head.chain_id,"height":3,"tip":tip_pin,"pending":0,
             "active_round":False,"persisted":list(SEATS)}
        wallet.write_json(self.root/"restored-h3.json",row)
        return row

    def offer_exact(self, parent, wire, expected_id, visitor, witness_keys, *, pause=time.sleep):
        """Offer one immutable operation to each seat, then poll only round frames."""
        ensure(parent.height in (2,3),"outside the exact H2→H4 run")
        stage="grant" if parent.height==2 else "payment"
        item=loads(wire,max_bytes=parent.round_envelope_budget)
        body=item.get("body",{})
        payload=body.get("payload",{})
        ensure(set(item)=={"body","signatures","proof","approvals"}
               and body.get("chain_id")==parent.chain_id and canonical(item)==wire
               and transaction_id(item)==expected_id and item["approvals"]=={},"wrong exact operation")
        if stage=="grant":
            ensure(body.get("actor")=="sponsor" and body.get("kind")=="sponsor_account"
                   and payload.get("account")==visitor and payload.get("amount")==100
                   and payload.get("fee")==14,"outside approved visitor grant")
        else:
            ensure(body.get("actor")==visitor and body.get("kind")=="transfer" and body.get("nonce")==0
                   and item["proof"]=={} and payload=={"to":"alice","amount":7,"fee":9},
                   "outside approved visitor payment")
        preview_at_head(parent,[item])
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
        return advanced,seal

    def accept_witnessed(self, parent, seal, witness_response, policy, witness_pin, previous, backend,
                         expected_id):
        """Verify exact local witness response and advance all four stock durable stores."""
        stage="grant" if parent.height==2 else "payment" if parent.height==3 else None
        ensure(stage is not None,"outside the exact H2→H4 run")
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
        self.left()
        wallet.write_json(self.root/(stage+"-witnessed.json"),witness_response)
        # Do not re-apply a partly committed witness response after restart.
        wallet.write_json(self.root/(stage+"-accept-claimed.json"),{"id":expected_id,"tip":advanced.tip})
        receipt=None
        for n in SEATS:
            result=self.call(n,"accept",seal,fragments)
            ensure(result["height"]==advanced.height and result["tip"]==advanced.tip
                   and result["ids"]==[expected_id] and result["checkpoint"]==cp
                   and type(result["receipts"]) is list and len(result["receipts"])==1,
                   "guarded seat did not persist the exact witnessed block")
            if receipt is None: receipt=result["receipts"][0]
            ensure(result["receipts"]==[receipt],"guarded seat settlement proofs disagree")
            self.measure(n,advanced)
        state={n:x["balance"] for n,x in advanced.state["accounts"].items()}
        row={"id":expected_id,"parent_tip":parent.tip,"chain":parent.chain_id,"height":advanced.height,
             "tip":advanced.tip,"native":len(block["certificate"]),"witnesses":len(cp["approvals"]),
             "valid_until":cp["statement"]["valid_until"],"persisted":list(SEATS),
             "balances":state,"supply":sum(state.values())}
        wallet.write_json(self.root/(stage+"-complete.json"),row)
        return advanced,anchored,row




KEYS=('frame','seal','round','own','decided')
def pairs(items):
    result={}
    for k,v in items:
        if k in result: raise ValueError("duplicate poll keys")
        result[k]=v
    return result
def reject(_):
    raise ValueError("invalid poll number")
def decode_stock_poll(reply,budget,transport):
    cap=min(transport,3*budget+256)
    if type(reply) is not bytes or not (1<len(reply)<=cap) or not reply.endswith(b'\n') or reply.count(b'\n')!=1:
        raise ValueError("invalid poll framing")
    data=json.loads(reply[:-1].decode('ascii'),object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
    if type(data) is not dict or tuple(data)!=KEYS or type(data['frame']) is not str or not data['frame'].isascii():
        raise ValueError("unexpected poll fields")
    # The authenticated stock writer uses exactly json.dumps(result) plus LF.
    if json.dumps(data).encode('ascii')+b'\n'!=reply:
        raise ValueError("noncanonical stock poll control record")
    other={k:v for k,v in data.items() if k!='frame'}
    if (type(other['round']) is not int or other['round']<0 or type(other['decided']) is not bool
        or type(other['own']) is not list or not all(type(x) is str for x in other['own'])
        or (other['seal'] is not None and type(other['seal']) is not dict)):
        raise ValueError("invalid stock poll metadata")
    canonical(other,max_bytes=budget)
    decoded=loads(data['frame'].encode('ascii'),max_bytes=budget)
    if canonical(decoded,max_bytes=budget)!=data['frame'].encode('ascii'):
        raise ValueError("noncanonical native progress frame")
    return data


def guarded_stdio_seats(decision_raw, expected_sha256, manifest, cwd, stack, budget):
    """Bind the exact SHA-pinned local operator plan to the preserved stock Pipe."""
    import os
    from contextlib import ExitStack
    from cryptogenesis.codec import MAX_BYTES
    from field_driver import Pipe, argv_shape, RESPONSE_LIMIT
    ensure(type(decision_raw) is bytes and sha256(decision_raw).hexdigest()==expected_sha256,
           "wrong independently pinned private channel decision")
    decision=loads(decision_raw,max_bytes=65536)
    ensure(set(decision)=={"seats","profile","stop_at"} and set(decision["seats"])==set(SEATS)
           and type(decision["stop_at"]) is int,"invalid private channel decision")
    expected={"identity","readback_sha256","preflight_argv","seat_argv"}
    vectors=[]
    for seat, entry in decision["seats"].items():
        ensure(set(entry)==expected,"wrong guarded channel fields")
        vectors.extend((argv_shape(entry["preflight_argv"]),argv_shape(entry["seat_argv"])))
    ensure(len(set(vectors))==8 and len({r["identity"] for r in decision["seats"].values()})==4
           and len({r["readback_sha256"] for r in decision["seats"].values()})==4,
           "shared private channel or seat binding")

    class Seat:
        def __init__(self, name, entry):
            self.name,self.entry=name,entry
            self.ready=self.started=False

        def preflight(self, remaining):
            ensure(not self.started and not self.ready,"seat preflight cannot repeat")
            deadline=time.monotonic()+remaining
            with ExitStack() as closers:
                pipe=Pipe(self.entry["preflight_argv"],cwd)
                closers.callback(pipe.close)
                pipe.p.stdin.close()
                raw=pipe.response(deadline,MAX_BYTES)
                ensure(sha256(raw).hexdigest()==self.entry["readback_sha256"]
                       and pipe.p.wait(timeout=max(0,deadline-time.monotonic()))==0
                       and os.read(pipe.p.stdout.fileno(),1)==b"","wrong or extra authenticated readback")
            row=loads(raw[:-1])
            fields={"status","authority","seat","runtime","package_sha256","review_sha256","identity",
                    "profile","binding","stop_at","chain","height","tip","state","pending","active_round",
                    "runtime_inventory_verified","local_fence_verified"}
            ensure(set(row)==fields and row["seat"]==self.name and row["identity"]==self.entry["identity"]
                   and row["binding"]==manifest["seat_bindings"][self.name]
                   and row["profile"]==decision["profile"] and row["stop_at"]==decision["stop_at"],
                   "H2 guest readback differs from pinned seat and cutoff")
            self.ready=True
            return row

        def call(self, op, *args, remaining):
            end=time.monotonic()+remaining
            if op=="restore":
                ensure(self.ready and not self.started,"seat cannot reopen")
                self.started=True
                self.pipe=Pipe(self.entry["seat_argv"],cwd)
                stack.callback(self.pipe.close)
            ensure(self.started and op in {"restore","admit","poll","accept","measure"},
                   "outside the five stock seat operations")
            try: request=canonical([op,*args],max_bytes=budget+MAX_BYTES+128)+b"\n"
            except Exception: raise GuardedChannelHalt("before-transport") from None
            try: self.pipe.write(request,end)
            except Exception: raise GuardedChannelHalt("command-write-unconfirmed") from None
            try: native=self.pipe.response(end)
            except Exception: raise GuardedChannelHalt("reply-read-unconfirmed") from None
            try:
                if op=="poll": return decode_stock_poll(native,budget,RESPONSE_LIMIT)
                return loads(native[:-1],max_bytes=budget+MAX_BYTES+128)
            except Exception: raise GuardedChannelHalt("reply-decode-failed") from None

    return {n:Seat(n,decision["seats"][n]) for n in SEATS}

