"""Disposable native TEST settlement. Only anonymous local pipes, no live inputs."""
from contextlib import ExitStack
import hashlib
import json
import zipfile
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]/"browser_visitor_service"/"renewal_review"))
import lab_ledger as f
from qualification.distributed_peer import verify_timeout
from lab_ledger import port, history, ledger, wire, require
from qualification.wallet_journey import LiveRoutes, signed_message, leader, verify_certified, SUSTAINED_SEAL_FORMAT

V = tuple("test-validator-"+str(i) for i in range(4))
W = tuple("test-witness-"+str(i) for i in range(3))
U = tuple("test-user-"+str(i) for i in range(8))
NAMES = (*V, *W, "sponsor", *U)


def send(stream, value):
    stream.write(json.dumps(value, separators=(",",":")).encode()+b"\n")
    stream.flush()


def receive(stream):
    line = stream.readline(16 << 20)
    require(line.endswith(b"\n"), "worker unavailable")
    return json.loads(line)


def statement(h, profile, now):
    return dict(schema=history.STATEMENT, chain_id=h.chain_id, policy_digest=profile["pin"],
                policy_version=1, height=h.height, block_id=h.tip, state_root=h.state_commitment(),
                issued_at=now, valid_until=now+1800)


def proposal(height, link, number):
    return dict(kind="proposal", validator=leader(V,number,height), round=number, proposal=link, prior=-1)


def worker(name):
    require(name in NAMES, "role")
    keys = f.fresh()
    policy = port.policy(keys)
    emit = lambda value: send(sys.stdout.buffer,value)
    emit(policy)
    signed = lambda msg: f.wallet.sign_message(f.c,keys,msg)
    profile = receive(sys.stdin.buffer)
    h = port.StandardNativeLedger(profile["genesis"],f.c)
    wp = profile["policy"]
    require(profile["chain"] == h.chain_id == wp["chain_id"] and
            profile["pin"] == history.policy_digest(wp), "worker scope")
    known = set()
    chosen = timed_out = None
    last = None
    emit(h.chain_id)
    while True:
        op, arg = receive(sys.stdin.buffer)
        if op == "stop":
            return
        if op == "observe" and name in V+W:
            h = verify_certified(h,arg)
            emit([h.height,h.tip,h.state_commitment()])
        elif op == "timeout" and name in V:
            require(arg == h.height+1 and chosen != arg and timed_out != arg and
                    leader(V,0,arg) != name, "timeout scope")
            rules = LiveRoutes(h,governed=True)
            packet = dict(kind="timeout",validator=name,round=0)
            timed_out = arg
            emit(dict(packet,signatures=signed(signed_message(rules,packet))))
        elif op == "vote" and name in V:
            arg, proofs = arg
            require(arg["height"] == h.height+1 and chosen != arg["height"],"one vote per height")
            rules = LiveRoutes(h,governed=True)
            number = int(timed_out == arg["height"])
            require(len(proofs) == number, "timeout progression")
            if number:
                verify_timeout(rules,0,proofs[0])
            link = rules.add(arg)
            chosen = arg["height"]
            parts = {}
            for kind in ("prevote","precommit"):
                msg = dict(kind=kind,validator=name,round=number,proposal=link)
                parts[kind] = signed(signed_message(rules,msg))
            ann = proposal(chosen,link,number)
            if ann["validator"] == name:
                parts["proposal"] = signed(signed_message(rules,ann))
            parts["certificate"] = signed(h.finality_message(arg))
            emit(parts)
        elif op == "witness" and name in W:
            require(abs(time.time()-arg["issued_at"]) < 60 and
                    arg == statement(h,profile,arg["issued_at"]), "independent witness state")
            if last is not None:
                require(arg["height"] > last["height"] or (arg["height"] == last["height"] and
                        arg["issued_at"] > last["issued_at"] and arg["block_id"] == last["block_id"]),
                        "witness continuity")
            last = arg
            emit(history._sign(name,keys,arg,wp,f.c))
        elif op == "grant" and name == "sponsor":
            body, proof = arg
            item = body["payload"]
            account = item["account"]
            require(body["kind"] == "sponsor_account" and body["actor"] == name and
                    item == dict(policy=item["policy"], account=f.name(item["policy"]), amount=25, fee=14),
                    "grant scope")
            if account in known:
                emit("already-seen")
                continue
            known.add(account)
            emit(f.signed(keys,body,proof))
        elif op == "register" and name in U:
            require(arg["payload"] == dict(account=f.name(policy), policy=policy,amount=25,fee=14)
                    and arg["kind"] == "sponsor_account" and arg["actor"] == "sponsor", "registration")
            emit(signed(ledger.proof_message(arg)))
        elif op == "pay" and name in U:
            require(not known and arg["actor"] == f.name(policy) and arg["kind"] == "transfer" and
                    arg["payload"]["fee"] == 9 and arg["payload"]["amount"] == 7, "one payment")
            known.add(name)
            emit(f.signed(keys,arg))
        else:
            raise ValueError("wrong role")


class Actor:
    def __init__(self, name, stack):
        env = {k:os.environ[k] for k in ("PATH","FIXTURE_RUNTIME","CRYPTOGENESIS_BUNDLED_LIBCRYPTO")}
        self.p = subprocess.Popen([sys.executable,"-ISBu",str(HERE),name],env=env,
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        stack.callback(self.close)

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait(timeout=10)
        self.p.stdin.close()
        self.p.stdout.close()

    def call(self, op, arg):
        send(self.p.stdin,[op,arg])
        return receive(self.p.stdout)


def profile_for(p):
    genesis = ledger.make_genesis(
        {n:dict(balance=b,policy=p[n] if n=="sponsor" else port.policy(f.fresh()))
         for n,b in (("sponsor",9999),("fees",0),("reserve",1))},
        {n:p[n] for n in V},name="Disposable LIGHT processes "+secrets.token_hex(10),
        pq_only=True,validator_replacement=True,validator_capacity=ledger.EXPANDED_TEST_PROFILE,
        native_rounds=True,sustained_rounds=True,
        governors={"test-governor-"+str(i):port.policy(f.fresh()) for i in range(4)},
        native_asset=dict(symbol="TEST",decimals=0),
        native_fees=dict(collector="fees",transfer=9,registration=14))
    h = port.StandardNativeLedger(genesis,f.c)
    wp = dict(schema=history.POLICY,chain_id=h.chain_id,version=1,witness_threshold=2,
              minimum_height=1,maximum_age_seconds=3600,
              witnesses={n:dict(threshold=2,keys=p[n]["keys"]) for n in W})
    history.require_dual_family_witnesses(wp)
    return h,dict(genesis=genesis,chain=h.chain_id,policy=wp,pin=history.policy_digest(wp))


def certify(h, envelope, seats, actors):
    body = h.prepare_block([envelope])
    rules = LiveRoutes(h,governed=True)
    link = rules.add(body)
    missing = leader(V,0,body["height"]) not in actors
    require(missing == (body["height"] in (6,10,14)), "unexpected leader loss")
    proofs = []
    if missing:
        proof = [actors[n].call("timeout",body["height"]) for n in seats]
        verify_timeout(rules,0,proof)
        proofs.append(proof)
    number = len(proofs)
    ann = proposal(body["height"],link,number)
    votes = {n:actors[n].call("vote",[body,proofs]) for n in seats}
    signed = lambda kind: {n:v[kind] for n,v in votes.items()}
    phases = {k+"s":dict(round=number,phase=k,proposal=link,signatures=signed(k)) for k in ("prevote","precommit")}
    block = dict(body=body,certificate=signed("certificate"))
    seal = dict(format=SUSTAINED_SEAL_FORMAT,anchor=rules.anchor,
                proposal=dict(ann,signatures=votes[ann["validator"]]["proposal"]),**phases,
                timeouts=proofs,prior_prevotes=None,native_block=block,candidates=[body],lock_observations=[])
    if h.height == 0:
        short = dict(block,certificate={n:block["certificate"][n] for n in seats[:2]})
        try:
            verify_certified(h,dict(seal,native_block=short))
        except ledger.LedgerError:
            print("PASS native refusal with two validator certificates")
        else:
            raise AssertionError("missing validator quorum")
    if missing:
        for incomplete in ([],[proof[:2]]):
            try:
                verify_certified(h,dict(seal,timeouts=incomplete))
            except ledger.LedgerError:
                pass
            else:
                raise AssertionError("missing timeout evidence")
    advanced = verify_certified(h,seal)
    if missing:
        print("PASS H%d absent proposer, zero and two timeout votes refused, three approved round 1" % advanced.height)
    for n in V+W:
        if n in actors:
            require(actors[n].call("observe",seal) ==
                    [advanced.height,advanced.tip,advanced.state_commitment()], "actor divergence")
    return advanced,seal


def checkpoint(h, profile, pair, actors, previous=None):
    if previous:
        while int(time.time()) <= previous["issued_at"]:
            time.sleep(.05)
    msg = statement(h,profile,int(time.time()))
    parts = [actors[n].call("witness",msg) for n in pair]
    def authenticate(cp):
        return history.authenticate(profile["policy"],profile["pin"],cp,at_unix=int(time.time()),
                                    minimum_height=h.height,previous=previous,backend=f.c)
    if h.height == 1:
        try:
            authenticate(history.assemble(parts[:1]))
        except history.HistoryError:
            print("PASS native refusal with one witness")
        else:
            raise AssertionError("missing witness quorum")
    cp = history.assemble(parts)
    authenticate(cp)
    return cp


def produce():
    with ExitStack() as stack:
        actors = {n:Actor(n,stack) for n in NAMES}
        p = {n:receive(a.p.stdout) for n,a in actors.items()}
        require(len({a.p.pid for a in actors.values()}) == 16, "process separation")
        require(all(len({wire(v["keys"][k]) for v in p.values()}) == 16
                    for k in ledger.PQ_ONLY_ALGORITHMS), "key reuse")
        h, profile = profile_for(p)
        for a in actors.values():
            send(a.p.stdin,profile)
            require(receive(a.p.stdout)==h.chain_id, "genesis")
        print("PASS 16 separate processes with distinct signing policies on one disposable chain")
        ids = [f.name(p[n]) for n in U]
        payload = dict(profile=wire(profile),seals=[],checkpoints=[],receipts=[])
        vs, ws, txids = set(),set(),[]
        for i in range(16):
            if i < 8:
                body = h.transaction("sponsor_account","sponsor",
                        dict(account=ids[i],amount=25,fee=14,policy=p[U[i]]),valid_for=12)
                request = [body,actors[U[i]].call("register",body)]
                tx = actors["sponsor"].call("grant",request)
            else:
                j = i-8
                body = h.transaction("transfer",ids[j],dict(to=ids[(j+1)%8],amount=7,fee=9))
                tx = actors[U[j]].call("pay",body)
            if i == 5:
                for n in (V[1],W[0]):
                    a = actors.pop(n)
                    a.p.kill()
                    require(a.p.wait(timeout=10) == -9, "expected process loss")
                print("PASS terminated next proposer and one witness after H5")
            absent = (i+1)%4 if i < 5 else 1
            seats = tuple(n for n in V if n != V[absent])
            pair = tuple(n for n in W if n != W[i%3 if i < 5 else 0])
            vs.add(seats)
            ws.add(pair)
            h,seal = certify(h,tx,seats,actors)
            cp = checkpoint(h,profile,pair,actors)
            if i == 15:
                old = cp
                cp = checkpoint(h,profile,pair,actors,history.retained_anchor(old["statement"]))
                require(cp["statement"]["issued_at"] > old["statement"]["issued_at"] and
                        cp["statement"]["block_id"] == old["statement"]["block_id"], "renewal")
                print("PASS same-tip H16 renewal on surviving witnesses")
            txid = port.transaction_id(tx)
            block = seal["native_block"]
            packet = port.submission.browser_settlement(h,cp,lambda height:block["body"],txid,h.height,
                                                       at_unix=cp["statement"]["issued_at"])
            payload["seals"].append(wire(seal))
            payload["checkpoints"].append(wire(cp))
            payload["receipts"].append(wire([dict(packet=packet,certificate=block["certificate"])]))
            txids.append(txid)
            if i < 8:
                require(actors["sponsor"].call("grant",request) == "already-seen", "repeat grant")
                try:
                    h.prepare_block([tx])
                except ledger.LedgerError:
                    pass
                else:
                    raise AssertionError("prior grant accepted")
            if i == 7:
                print("PASS eight distinct grants, eight sponsor duplicate refusals and eight native replay refusals")
        require(len(vs)==4 and len(ws)==3 and len(set(txids))==16, "coverage")
        print("PASS all four validator triples and all three witness pairs")
        for a in actors.values():
            send(a.p.stdin,["stop",None])
            require(a.p.wait(timeout=10)==0, "shutdown")
        pins = dict(chain=h.chain_id,tip=h.tip,height=16,pin=profile["pin"],head=port.digest(cp))
        return payload,dict(pins=pins,ids=ids,txids=txids,state=h.state_commitment(),before=old)


def replay(payload,expected):
    data = port.decode_parts(payload)
    reader = port.Reader(data,expected["pins"])
    before, after = expected["before"], data["checkpoints"][-1]
    profile = json.loads(payload["profile"])
    def anchor(cp, previous=None):
        return history.authenticate(profile["policy"],expected["pins"]["pin"],cp,
                    at_unix=int(time.time()),minimum_height=16,previous=previous,backend=f.c)[0]
    retained = anchor(before)
    renewed = anchor(after,retained)
    require(renewed["issued_at"]>retained["issued_at"] and
            renewed == dict(retained,issued_at=renewed["issued_at"]) and
            renewed["state_root"]==expected["state"] and renewed["block_id"]==expected["pins"]["tip"],
            "retained H16 checkpoint")
    print("PASS both H16 checkpoints independently authenticated with unchanged tip and state")
    require(len(reader.rows)==16 and reader.current.state_commitment()==expected["state"],"cold replay")
    balances = {"sponsor":[9999,0],"fees":[0,0],"reserve":[1,0]}
    for i,row in enumerate(reader.rows):
        ids = expected["ids"]
        if i < 8:
            balances["sponsor"] = [balances["sponsor"][0]-39,i+1]
            balances[ids[i]] = [25,0]
            fee = 14
        else:
            sender,dest = ids[i-8],ids[(i-7)%8]
            balances[sender] = [balances[sender][0]-16,1]
            balances[dest] = [balances[dest][0]+7,balances[dest][1]]
            fee = 9
        balances["fees"][0] += fee
        seal = data["seals"][i]
        number = int(i+1 in (6,10,14))
        require(seal["proposal"]["round"]==number and len(seal["timeouts"])==number and
                seal["proposal"]["validator"]==leader(V,number,i+1), "replayed proposer")
        if i >= 5:
            require(set(seal["native_block"]["certificate"])==set(V)-{V[1]} and
                    set(data["checkpoints"][i]["approvals"])==set(W)-{W[0]}, "removed participant")
        require(row["accounts"]==balances and sum(v[0] for v in row["accounts"].values())==10000,
                "balance or supply")
        require(row["ids"]==[expected["txids"][i]] and row["settlements"]==
                [port.digest(data["receipts"][i][0])], "receipt")
    require(all(balances[a]==[16,1] for a in ids) and balances["fees"]==[184,0], "final balance")
    print("PASS signer-free H16 replay, 16 receipts, eight wallets at 16 TEST, 184 fees, 10000 conserved")


def session():
    return [os.environ[k] for k in ("GITHUB_REPOSITORY","GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT")]


def boot():
    return hashlib.sha256(Path("/proc/sys/kernel/random/boot_id").read_bytes()).hexdigest()


def publish():
    cutoff = int(time.time())+600
    dest = Path(os.environ["RUNNER_TEMP"])/"light"/"actor-public.json"
    with tempfile.TemporaryDirectory() as root:
        os.chdir(root)
        payload,expected = produce()
        require(set(payload)=={"profile","seals","checkpoints","receipts"} and
                set(expected)=={"pins","ids","txids","state","before"}, "public scope")
        data = dict(schema="disposable-light-actors/1",session=session(),boot=boot(),stop=cutoff,
                    payload=payload,expected=expected)
        raw = json.dumps(data,sort_keys=True,separators=(",",":")).encode()
        require(len(raw)<32<<20 and time.time()<cutoff, "source bounds")
        with dest.open("xb") as out:
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        digest = hashlib.sha256(raw).hexdigest()
        with open(os.environ["GITHUB_OUTPUT"],"a") as out:
            print("digest="+digest,file=out)
        print("PASS all signers exited, public evidence SHA256",digest)


def restore():
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"])/"light"/"proofs.zip") as z:
        info, = z.infolist()
        require(info.filename=="actor-public.json" and 0<info.file_size<32<<20,"scope")
        raw = z.read(info)
    digest = hashlib.sha256(raw).hexdigest()
    require(digest==os.environ["EXPECTED"],"public digest")
    data = json.loads(raw)
    require(data["schema"]=="disposable-light-actors/1" and data["session"]==session(),
            "artifact workflow revision or attempt mismatch")
    require(data["boot"]!=boot(), "same boot")
    require(time.time()<data["stop"], "original ten-minute handoff expired")
    print("PASS different boot, same revision and attempt, public evidence SHA256",digest)
    replay(data["payload"],data["expected"])
    require(time.time()<data["stop"],"expired trial")
    print("PASS external replay within original ten-minute deadline")


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["replay"]:
        restore()
    elif len(sys.argv)==2:
        worker(sys.argv[1])
    else:
        publish()
