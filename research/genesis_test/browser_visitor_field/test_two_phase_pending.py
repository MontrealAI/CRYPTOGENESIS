"""Four unchanged stock disposable stdio processes. Never uses a field root or network."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json, os, signal, sys, tempfile, time, sqlite3, shutil
from unittest.mock import patch

assert sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and __debug__
public_fixture=len(sys.argv)==2
if public_fixture:
    kit=Path(sys.argv[1]).resolve(strict=True)
    stock_dir=Path(__file__).resolve().parent
    strict304=stock_dir/"disposable_poll_304.py"
else:
    kit,stock_dir,wal_src,strict304=map(lambda s:Path(s).resolve(strict=True),sys.argv[1:])
assert Path(sys.executable).resolve()==(kit/"python/bin/python3.12").resolve()
sys.path[:0]=[str(stock_dir),str(Path(__file__).resolve().parent)]
if public_fixture:
    import disposable_stock_io as reconcile_guest
else:
    import reconcile_guest
stock=reconcile_guest.load_stock(kit)
assert sha256((kit/"candidate/runtime.json").read_bytes()).hexdigest()==reconcile_guest.RUNTIME
from cryptogenesis import history, ledger, submission, wallet
from cryptogenesis.codec import canonical,loads,digest as routed_digest, MAX_BYTES, MAX_STRING
if public_fixture:
    from disposable_stock_io import Pipe, RESPONSE_LIMIT, snap, owned
else:
    from field_driver import Pipe, RESPONSE_LIMIT
from exact_id_evidence import stock_wal,reference,H
from pending_round_preflight import PendingGateHold,preflight_copy
from pending_two_phase import Cohort,PendingSeat,H as scope_digest
from qualification.live_admission import LiveRoutes
from qualification.unified_network import verify_certified

strict_bytes=strict304.read_bytes()
assert sha256(strict_bytes).hexdigest()=="6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05"
strict_ns={"__file__":str(strict304),"__name__":"pinned_stock_poll_boundary"}
exec(compile(strict_bytes,str(strict304),"exec"),strict_ns)
decode_stock_poll=strict_ns["decode_stock_poll"]


SEATS=tuple(stock["SEATS"])
crypto=stock["c"]
roles=[*SEATS,*stock["GOV"],*stock["WITNESSES"],*stock["FUNDS"]]
keys={n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for n in roles}
policy=lambda n:stock["policy"](keys[n])
roster={n:{"vote":policy(n),"govern":policy(g)} for n,g in zip(SEATS,stock["GOV"])}
roster["sponsor"]={n:policy(n) for n in stock["FUNDS"]}
roster.update({n:{k:v for k,v in policy(n).items() if k in ("threshold","keys")} for n in stock["WITNESSES"]})
cfg=stock["commission"](roster)
genesis=stock["StandardNativeLedger"](cfg["genesis"],crypto)
cap=genesis.round_envelope_budget
base=[sys.executable,"-ISB",str(kit/"candidate/service.py"),reconcile_guest.RUNTIME]
prof=stock["digest"](cfg)
if not public_fixture: snap,owned=stock_wal(wal_src)
calls=[]
poll_sizes=[]
def auth(n,mode,binding):
    return dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",
        seat=n,runtime=reconcile_guest.RUNTIME,binding=binding,mode=mode,
        capacity=cfg["genesis"]["validator_capacity"],genesis_sha256=stock["digest"](cfg["genesis"]),
        chain_id=cfg["chain"],policy_pin=cfg["pin"])
def witness(head,issued=None):
    now=int(time.time()) if issued is None else issued
    s=dict(schema=history.STATEMENT,chain_id=cfg["chain"],policy_digest=cfg["pin"],policy_version=1,
           height=head.height,block_id=head.tip,state_root=head.state_commitment(),issued_at=now,valid_until=now+900)
    parts=[history._sign(n,keys[n],s,cfg["policy"],crypto) for n in stock["WITNESSES"][:2]]
    return parts,history.assemble(parts)

class Seat:
    def __init__(self,root,n):
        self.path=root/n
        self.path.mkdir(mode=0o700)
        self.n=n
        self.binding=stock["digest"](dict(runtime=reconcile_guest.RUNTIME,seat=n,profile=prof,identity=stock["digest"](roster[n])))
        wallet.write_json(self.path/"binding.json",self.binding)
        wallet.save_wallet(self.path/"vote.json",keys[n])
        self.p=None
    def prepare(self,mode):
        self.approval=auth(self.n,mode,self.binding)
        path=self.path/"approval.json"
        wallet.write_json(path,self.approval,replace=path.is_file())
    def start(self):
        assert self.p is None
        self.p=Pipe([*base,self.n,self.binding,stock["digest"](self.approval)],self.path)
    def call(self,op,*args):
        end=time.monotonic()+30
        calls.append((self.n,op))
        self.p.write(canonical([op,*args],max_bytes=cap+MAX_BYTES+128)+b"\n",end)
        reply=self.p.response(end,RESPONSE_LIMIT)
        if op=="poll":
            result=decode_stock_poll(reply,cap,RESPONSE_LIMIT)
            poll_sizes.append((len(calls),len(result["frame"])))
            return result
        return loads(reply[:-1],max_bytes=cap+MAX_BYTES+128)
    def die(self, crash=False):
        if self.p is not None:
            if crash:
                self.p.p.send_signal(signal.SIGKILL)
                assert self.p.p.wait(timeout=5)==-signal.SIGKILL
            self.p.close()
            self.p=None

def fresh_intent(head,who,kind,payload,proof=None):
    body=head.transaction(kind,who,payload,valid_for=1)
    return ledger.envelope(body,wallet.sign_message(crypto,keys[who],ledger.tx_message(body)),
        **{} if proof is None else {"proof":wallet.sign_message(crypto,proof,ledger.proof_message(body))})
def admit_once(seats,item):
    expected=routed_digest("unified-live-transfer-v1",item)
    for n in SEATS:
        ack=seats[n].call("admit",item)
        assert ack["accepted"] is True and ack["duplicate"] is False and ack["id"]==expected
def poll_to_seal(seats,parent,item,start=None):
    # No transaction wire is sent here: only verified bounded progress frames.
    frames={} if start is None else dict(start)
    tag=canonical(LiveRoutes(parent,governed=True).anchor)
    limit=time.monotonic()+45
    while time.monotonic()<limit:
        for n in SEATS:
            for frame in [f for other,f in frames.items() if other!=n] or [[]]:
                reply=seats[n].call("poll",frame)
                msg=loads(reply["frame"].encode("ascii"),max_bytes=cap)
                assert canonical(msg["anchor"])==tag
                frames[n]=msg
                if reply["seal"] is not None:
                    result=reply["seal"]; block=result["native_block"]
                    assert block["body"]["transactions"]==[item] and len(block["certificate"])==3
                    assert set(block["certificate"])<=set(SEATS)
                    return result
        time.sleep(.02)
    raise AssertionError("stock consensus did not reach exact next seal")

def accept(seats,parent,seal,cp_prev):
    nxt=verify_certified(parent,seal)
    parts,cp=witness(nxt)
    anchor,witness_keys=history.authenticate(cfg["policy"],cfg["pin"],cp,at_unix=int(time.time()),
         minimum_height=nxt.height,
         previous=None if cp_prev is None else history.retained_anchor(cp_prev["statement"]),backend=crypto)
    independently=verify_certified(parent,seal,witness_keys=witness_keys)
    history._observes_history(witness_keys,anchor)(independently,seal["native_block"])
    assert independently.tip==nxt.tip and len(cp["approvals"])==2
    txid=submission.transaction_id(seal["native_block"]["body"]["transactions"][0])
    for n in SEATS:
        r=seats[n].call("accept",seal,parts)
        assert r["ids"]==[txid] and r["height"]==nxt.height and r["tip"]==nxt.tip and r["checkpoint"]==cp
        post=seats[n].call("measure")
        assert post["pending"]==[] and post["height"]==nxt.height and post["tip"]==nxt.tip
        assert post["state"]==nxt.state_commitment()
    return nxt,cp

os.umask(0o077)
with tempfile.TemporaryDirectory(prefix="disposable-stock-pending-") as tmp:
    root=Path(tmp)
    normal_tmp=tempfile.TemporaryDirectory
    def local_wal_scratch(*args,**kwargs):
        return normal_tmp(*args,**({"dir":root} if kwargs.get("dir")=="/run" else kwargs))
    seats={n:Seat(root,n) for n in SEATS}
    try:
        for n,s in seats.items():
            s.prepare("open");s.start()
            assert s.call("open",roster)["height"]==0
        head=genesis; floor=None; history_seals=[]
        for actor,recipient,amount in (("alice","bob",7),("bob","alice",5)):
            item=fresh_intent(head,actor,"transfer",{"to":recipient,"amount":amount})
            admit_once(seats,item)
            old_seal=poll_to_seal(seats,head,item)
            history_seals.append(old_seal)
            head,floor=accept(seats,head,old_seal,floor)
        assert head.height==2
        for s in seats.values():
            s.die();s.prepare("restore");s.start()
            assert s.call("restore",roster,floor)["pending"]==[]
        visitor_keys=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        visitor_policy=stock["policy"](visitor_keys)
        visitor="wallet-"+stock["digest"](visitor_policy)[:40]
        item=fresh_intent(head,"sponsor","sponsor_account",{"account":visitor,"amount":100,"policy":visitor_policy},visitor_keys)
        txid=submission.transaction_id(item)
        grant_start=len(calls)
        admit_once(seats,item)
        for n,s in seats.items():
            queued=s.call("measure")
            assert queued["height"]==2 and queued["tip"]==head.tip and queued["pending"]==[txid]
        # Wait for actual local protocol progress (not a fixed scheduler
        # cadence). Relay nothing between seats before interruption.
        until=time.monotonic()+45
        saw_local=False
        while not saw_local and time.monotonic()<until:
            for n in SEATS:
                nonfinal=seats[n].call("poll",[])
                assert nonfinal["seal"] is None
                f=loads(nonfinal["frame"].encode("ascii"),max_bytes=cap)
                assert f["anchor"]==LiveRoutes(head,governed=True).anchor
                saw_local = saw_local or bool(f["messages"])
            if not saw_local:time.sleep(.05)
        assert saw_local
        for s in seats.values(): s.die(crash=True)
        def inspect_native(s):
            base=s.path/s.n
            assert wallet.read_json(s.path/"active.json")==3
            journal=base/"round-3.db"
            assert journal.is_file() and journal.stat().st_size>0
            with patch("tempfile.TemporaryDirectory",local_wal_scratch):
                with closing(snap(base/"pending.db")) as db:
                    assert db.execute("SELECT slot,id FROM chain").fetchall()==[(1,cfg["chain"])]
                    rows=db.execute("SELECT id,actor,nonce,envelope FROM pending").fetchall()
                    assert rows==[(routed_digest("unified-live-transfer-v1",item),item["body"]["actor"],
                        item["body"]["nonce"],canonical(item))]
                with closing(snap(journal)) as db:
                    outbox=set(db.execute("SELECT name,record FROM peer_outbox"))
                    votes=set(db.execute("SELECT * FROM votes"))
                with closing(snap(base/"local/ledger.sqlite3")) as db:
                    assert db.execute("SELECT height,id FROM blocks ORDER BY height").fetchall()[-1]==(2,head.tip)
            return outbox,votes,journal.stat().st_ino
        before={n:inspect_native(s) for n,s in seats.items()}
        assert any(row[0] or row[1] for row in before.values())
        assert len({x[2] for x in before.values()})==4
        # Reuse the signer-free exact H2 verifier and the genuine stock WAL
        # reader. A real mount caller additionally proves host/device binding
        # and quiescence independently; test inputs are disposable closed copies.
        g1,g2,old_floor=(canonical(v,max_bytes=cap)+b"\n" for v in (*history_seals,floor))
        old_item=history_seals[-1]["native_block"]["body"]["transactions"][0]
        pins=dict(chain=head.chain_id,genesis_digest=stock["digest"](cfg["genesis"]),
                  witness_policy_pin=cfg["pin"],h1_raw_sha256=H(g1),h2_raw_sha256=H(g2),
                  h2_previous_txid=submission.transaction_id(old_item),h2_retained_sha256=H(old_floor))
        p=dict(schema="community-00001-exact-id-observation/1",query_id=txid,h2_pins=pins,renewed_sha256=None,h3=None)
        ref=reference(cfg,roster,p,H(canonical(p)),g1,g2,old_floor,crypto=crypto)
        def check_gate(path,n):
            with patch("tempfile.TemporaryDirectory",local_wal_scratch):
                return preflight_copy(path,n,ref,head,snap,owned)
        good={n:check_gate(s.path,n) for n,s in seats.items()}
        assert all(row["journal"]=="existing-bound-predecision" and not row["resubmit_authorized"] for row in good.values())
        assert len({row["commitment"] for row in good.values()})==4
        n=SEATS[0]; original=seats[n].path
        def evidence_files():
            out=["binding.json","consumed.json","floor.json","active.json"]
            for base in (f"{n}/pending.db",f"{n}/round-3.db",f"{n}/local/ledger.sqlite3"):
                out.extend(base+s for s in ("","-wal","-shm","-journal") if (original/(base+s)).is_file())
            return out
        source_files=evidence_files()
        fingerprints={p:H((original/p).read_bytes()) for p in source_files}
        def shadow(label):
            path=root/("disposable-negative-"+label)
            for rel in source_files:
                v=path/rel
                v.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                shutil.copyfile(original/rel,v);v.chmod(0o600)
            return path
        def refusal(label,category,corrupt):
            path=shadow(label)
            corrupt(path)
            try: check_gate(path,n)
            except PendingGateHold as exc: assert exc.category==category,(label,exc.category)
            else: raise AssertionError("preflight accepted "+label)
        def sql(path,relative,statement,params=()):
            with closing(sqlite3.connect(path/relative)) as db: db.execute(statement,params);db.commit()
        refusal("missing-journal","missing-round-journal",lambda q:(q/n/"round-3.db").unlink())
        refusal("uninitialized-schema","incompatible-existing-schema",lambda q:sql(q,f"{n}/round-3.db","DROP TABLE anchor"))
        refusal("wrong-anchor","wrong-round-anchor",lambda q:sql(q,f"{n}/round-3.db","UPDATE anchor SET data=?", (canonical({}),)))
        refusal("mismatched-exact-queue","retained-store-not-qualified",lambda q:sql(q,f"{n}/pending.db","UPDATE pending SET id=?", ("0"*64,)))
        other=fresh_intent(head,"sponsor","sponsor_account",{"account":visitor,"amount":99,"policy":visitor_policy},visitor_keys)
        refusal("authenticated-foreign-queue","exact-queue-not-qualified",lambda q:sql(q,f"{n}/pending.db",
             "UPDATE pending SET id=?,actor=?,nonce=?,envelope=?",
             (routed_digest("unified-live-transfer-v1",other),other["body"]["actor"],other["body"]["nonce"],canonical(other))))
        refusal("missing-active-marker","missing-active-marker",lambda q:(q/"active.json").unlink())
        refusal("already-decided-needs-other-path","existing-decision-or-unknown-peer-state",lambda q:sql(q,f"{n}/round-3.db",
                "INSERT INTO peer_state(name,record) VALUES ('decision',?)",(canonical({}),)))
        assert fingerprints=={rel:H((original/rel).read_bytes()) for rel in source_files}

        # No controller frame cache is retained; no previous wire is sent.
        cold_start=len(calls)
        prior_at=floor["statement"]["issued_at"]
        while int(time.time())<=prior_at: time.sleep(.05)
        _,renewed=witness(head)
        lease_root=root/"private-exclusive-locks"; lease_root.mkdir(mode=0o700)
        devices={n:sha256(("disposable "+n).encode()).hexdigest() for n in SEATS}
        run_scope=dict(run=sha256(b"disposable two-phase scope").hexdigest(),runtime=reconcile_guest.RUNTIME,
            id=txid,h2_tip=head.tip,devices=devices,bindings=ref["bindings"],stop=int(time.time())+150,
            retained=scope_digest(floor),renewed=scope_digest(renewed))
        def make(label,*,simulate=False,alter=None,old=None,new=None):
            modes={n:"ro" for n in SEATS}
            counts={n:0 for n in SEATS}
            transitions=[]
            ws={}
            class Channel:
                def __init__(self,n): self.n=n
                def call(self,op,*args):
                    assert modes[self.n]=="rw"
                    assert not simulate,"no stock RPC is permitted in a negative transition test"
                    return seats[self.n].call(op,*args)
                def close(self):
                    if not simulate: seats[self.n].die()
                    modes[self.n]="closed"
            def create(n):
                def obs(): return {"device":devices[n],"mode":modes[n]}
                def attested():
                    assert modes[n]=="ro"
                    counts[n]+=1
                    row=check_gate(seats[n].path,n)
                    if alter==n and counts[n]>=3: row["commitment"]="0"*64
                    return row
                def transition():
                    assert modes[n]=="ro" and all(v>=2 for v in counts.values())
                    if not simulate: seats[n].start()
                    modes[n]="rw";transitions.append(n)
                    return Channel(n)
                return PendingSeat(n,lease_root,devices[n],obs,attested,transition)
            for n in SEATS: ws[n]=create(n)
            j=root/label;j.mkdir(mode=0o700)
            scope=dict(run_scope); prev=floor if old is None else old; fresh=renewed if new is None else new
            scope["retained"],scope["renewed"]=scope_digest(prev),scope_digest(fresh)
            try: c=Cohort(j,scope,scope_digest(scope),head,history_seals[1],cfg["policy"],cfg["pin"],prev,fresh,crypto,ws)
            except BaseException:
                for o in ws.values():o.close()
                raise
            return c,ws,transitions,create
        def rejects(fn,category):
            try: fn()
            except ValueError as e: assert category in str(e),(category,e)
            else: raise AssertionError("unsafe wrapper transition: "+category)
        # An incomplete/untrusted barrier never starts a writable seat.
        c,ws,transitions,factory=make("missing-four-report",simulate=True)
        try:
            # A second controller cannot claim a cooperating same-device lease.
            try: factory(SEATS[0])
            except BlockingIOError: pass
            else: raise AssertionError("same device lease was shareable")
            report=c.current_reports()
            del report["seats"][SEATS[-1]]
            rejects(lambda:c.attach_all(roster,scope_digest(report)),"four-current-report-barrier-not-authenticated")
            assert transitions==[]
        finally: c.close()
        # Later seat's changed immediately-before-mount report aborts before
        # restore on any pipe, even if prior locations were opened and must close.
        c,ws,transitions,factory=make("changed-after-barrier",simulate=True,alter=SEATS[1])
        try:
            before_barrier=c.current_reports()
            rejects(lambda:c.attach_all(roster,scope_digest(before_barrier)),"original-device-or-journal-changed")
            assert transitions==[SEATS[0]] and len(calls)==cold_start
            assert all(s.lease.fd is None for s in ws.values())
        finally: c.close()
        _,stale_old=witness(head,issued=int(time.time())-1900)
        _,stale_new=witness(head,issued=int(time.time())-1800)
        try: make("expired-h2-witness",simulate=True,old=stale_old,new=stale_new)
        except ValueError: pass
        else: raise AssertionError("expired witness was accepted for activation")
        c,ws,transitions,factory=make("actual-stock-two-phase")
        try:
            verified=c.current_reports()
            c.attach_all(roster,scope_digest(verified))
            assert transitions==list(SEATS)
            rejects(lambda:ws[SEATS[0]].request("admit",item),"operation-outside-pending-recovery")
            # All original journals remain the same inodes and approvals.
            for n,s in seats.items():
                assert (s.path/n/"round-3.db").stat().st_ino==before[n][2]
                assert wallet.read_json(s.path/"approval.json")==s.approval
            advanced,cp=c.finish(lambda seal,next_:witness(next_)[0])
            recovered=wallet.read_json(c.root/"verified-witnessed-candidate.json",max_bytes=cap+1048576)["seal"]
            assert wallet.read_json(c.root/"h3-four-receipt-manifest.json")["verified_seats"].keys()==set(SEATS)
            assert len(list(c.root.glob("seat-?-durable-h3.json")))==4
        finally: c.close()
        assert advanced.height==3
        retained_native=wallet.read_json(c.root/"native-h3-retained.json",max_bytes=cap+1048576)
        assert retained_native["id"]==txid and retained_native["scope"]==c.scope_pin
        assert retained_native["seal"]==wallet.read_json(c.root/"verified-witnessed-candidate.json",max_bytes=cap+1048576)["seal"]
        assert advanced.state["accounts"][visitor]["balance"]==100
        assert advanced.state["accounts"]["sponsor"]["balance"]==9685
        assert advanced.state["accounts"]["fees"]["balance"]==32
        assert sum(a["balance"] for a in advanced.state["accounts"].values())==10000
        assert [n for n,op in calls[grant_start:] if op=="admit"]==list(SEATS)
        assert all(op in {"restore","poll","accept","measure"} for _,op in calls[cold_start:])
        for s in seats.values(): s.die()
        for n,s in seats.items():
            p=s.path/n
            assert not (s.path/"active.json").exists()
            with patch("tempfile.TemporaryDirectory",local_wal_scratch):
                with closing(snap(p/"pending.db")) as db: assert db.execute("SELECT 1 FROM pending").fetchone() is None
                with closing(snap(p/"local/ledger.sqlite3")) as db:
                    observed=db.execute("SELECT height,id,data FROM blocks ORDER BY height").fetchall()
                    assert [row[0] for row in observed]==[1,2,3] and observed[-1][1]==advanced.tip
                    assert observed[-1][2]==canonical(recovered["native_block"]).decode()
                with closing(snap(p/"round-3.db")) as db:
                    assert before[n][0]<=set(db.execute("SELECT name,record FROM peer_outbox"))
                    assert before[n][1]<=set(db.execute("SELECT * FROM votes"))
            assert wallet.read_json(s.path/"floor.json")==stock["digest"](cp)
        assert max(size for position,size in poll_sizes if position>cold_start)>MAX_STRING
        print("PASS two-phase cooperative exclusive lease, authenticated four-report barrier and immediate locked recheck; missing/changed reports, competing lease, stale proof and Admit refused; kernel transition is simulated")
        print("PASS #304 exact strict outer decoder handled a post-restart native poll frame above the ordinary string bound; native frame verification unchanged")
        print("PASS signer-free pending journal gate: four valid anchors and exact queues; missing/uninitialized/wrong anchor, wrong queue, missing marker and stored decision refused; source snapshots unchanged")
        print("PASS four exact stock processes: H2 active grant, four original admits and polling sweep; SIGKILL and same-journal/witnessed-floor restore; zero cold re-admits; 3/4 native + 2/3 witness -> one durable H3 across four seats; supply 10000")
    finally:
        for s in seats.values(): s.die()
