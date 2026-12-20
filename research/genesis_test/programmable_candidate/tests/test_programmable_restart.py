"""Offline certified restart test; run with the derived bundle's isolated Python."""
import contextlib, hashlib, json, os, re, selectors, subprocess, sys, tempfile, time
from pathlib import Path

if len(sys.argv) not in (3,4) or not re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]):
    raise SystemExit("Usage: derived-python -ISB test_programmable_restart.py KIT EXPECTED_RUNTIME_SHA256 [NEW_PUBLIC_FIXTURE_JSON]")
kit = Path(sys.argv[1]).resolve()
candidate = kit / "candidate"
interpreter = kit / "python/bin/python3.12"
runtime = hashlib.sha256((candidate / "runtime.json").read_bytes()).hexdigest()
assert runtime == sys.argv[2], runtime
os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(candidate / "lib/libcrypto.so.3")
os.environ["CRYPTOGENESIS_LIBSODIUM"] = str(candidate / "lib/libsodium.so.23")
assert Path(sys.executable).resolve() == interpreter.resolve()
sys.path.extend([str(candidate / "baseline"), str(kit / "python/lib/python3.12/site-packages")])
from cryptogenesis import wallet, ledger, history
from qualification.distributed_peer import leader, LEADER_WAIT
from sovereign_compute import assets, community_test_lane, native_sdk
from sovereign_compute.runtime import compile_contract

adapter = {"__name__": "fixture"}
for part in ("port.py", "field.py"):
    file = candidate / "web" / part
    exec(compile(file.read_bytes(), str(file), "exec"), adapter)
c, digest, policy = (adapter[n] for n in ("c", "digest", "policy"))
seats, gov, witnesses, funds = (adapter[n] for n in ("SEATS", "GOV", "WITNESSES", "FUNDS"))
keys = {name: wallet.new_keys(c, ledger.PQ_ONLY_ALGORITHMS) for name in (*seats,*gov,*witnesses,*funds)}
roster = {name: dict(vote=policy(keys[name]),govern=policy(keys[g])) for name,g in zip(seats,gov)}
roster["sponsor"] = {name: policy(keys[name]) for name in funds}
roster.update({name: {k: v for k, v in policy(keys[name]).items() if k in ("keys", "threshold")} for name in witnesses})
params = dict(profile="sovereign-native-compute-valueless-v1",base_fee=2,fuel_price=1)
cfg = adapter["commission"](roster, programmable=params)
initial = adapter["StandardNativeLedger"](cfg["genesis"], c)
seals,checkpoints,receipt_groups,compute_ids = [],[],[],[]
transport = None
if os.environ.get("SOVEREIGN_MTLS_PROGRESS_REVIEW"):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from restart_mtls import open_transport


def sign(chain, kind, intent, actor="alice"):
    body = chain.transaction(kind,actor,intent,valid_for=1)
    return ledger.envelope(body,wallet.sign_message(c,keys[actor],ledger.tx_message(body)))

def witness(certified):
    now = int(time.time())
    statement = dict(schema=history.STATEMENT,chain_id=cfg["chain"],policy_digest=cfg["pin"],
                     policy_version=1,height=certified.height,block_id=certified.tip,
                     state_root=certified.state_commitment(),issued_at=now,valid_until=now+300)
    fragments = [history._sign(n,keys[n],statement,cfg["policy"],c) for n in witnesses[:2]]
    return fragments,history.assemble(fragments)

def write(path, value):
    wallet.write_json(path, value, replace=path.exists())

@contextlib.contextmanager
def service(path,name,mode):
    identity = roster[name]
    binding = digest(dict(runtime=runtime,seat=name,profile=digest(cfg),identity=digest(identity)))
    if mode == "open":
        write(path / "programmable.json", params)
        write(path / "binding.json", binding)
        wallet.save_wallet(path / "vote.json", keys[name])
    approval = dict(schema="community-test-seat/1", decision="FOUNDER-APPROVED-PRIVATE-TEST",
                    seat=name,runtime=runtime,binding=binding,mode=mode,
                    capacity=cfg["genesis"]["validator_capacity"],
                    genesis_sha256=digest(cfg["genesis"]),chain_id=cfg["chain"],
                    policy_pin=cfg["pin"],programmable_sha256=digest(params))
    write(path / "approval.json", approval)
    p = subprocess.Popen([interpreter,"-ISB",candidate/"service.py",runtime,name,binding,digest(approval)],
                         cwd=path,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def command(name,*args):
        wire = name if type(name) is bytes and not args else json.dumps(
            [name,*args],separators=(",",":")).encode("ascii")+b"\n"
        p.stdin.write(wire)
        p.stdin.flush()
        with selectors.DefaultSelector() as ready:
            ready.register(p.stdout, selectors.EVENT_READ)
            if not ready.select(timeout=20):
                raise TimeoutError("TEST validator did not return a frame")
            line = p.stdout.readline(8*1024*1024+1)
        if len(line)>8*1024*1024 or (line and not line.endswith(b"\n")):
            raise ValueError("invalid TEST validator frame")
        if not line:
            raise AssertionError(p.stderr.read().decode())
        return json.loads(line)
    try: yield command,p.pid
    finally:
        fatal = sys.exc_info()[0]
        try:
            p.stdin.close()
            try:
                status = p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=10)
                if not fatal:
                    raise
            else:
                if status != 0 and not fatal:
                    raise AssertionError(p.stderr.read(4096).decode(errors="replace"))
        finally:
            p.stdout.close()
            p.stderr.close()

def assert_head(measurement, chain, pending=()):
    assert measurement["height"] == chain.height
    assert measurement["tip"] == chain.tip
    assert measurement["state"] == chain.state_commitment()
    assert measurement["pending"] == list(pending)
    assert measurement["runtime"] == runtime
    assert measurement["profile"] == digest(cfg)

def settle(peers, chain, intent):
    """Drive only the public stdio progress/accept entry points; the processes sign."""
    if transport is not None:
        seal = transport.settle(peers, chain)
    else:
        frames = {}
        seal = None
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and seal is None:
            for name,(command,_) in peers.items():
                remote_frames = [frame for other,frame in frames.items() if other != name]
                for remote in [*remote_frames] or [[]]:
                    reply = command("poll",remote)
                    frames[name] = json.loads(reply["frame"])
                    if reply["seal"] is not None:
                        seal = reply["seal"]
                        break
                if seal:
                    break
            if seal is None:
                time.sleep(0.10)
    assert seal is not None, "no native quorum seal from guarded validator processes"
    certified = adapter["verify_certified"](chain,seal)
    cert = seal["native_block"]["certificate"]
    assert len(cert) == 3 and set(cert).issubset(seats), list(cert)
    assert seal["native_block"]["body"]["transactions"] == [intent]
    fragments, checkpoint = witness(certified)
    txid=adapter["transaction_id"](intent)
    witness_receipts = None
    for command,_ in peers.values():
        result=command("accept",seal,fragments)
        assert result["height"] == certified.height and result["ids"] == [txid]
        if witness_receipts is None:
            witness_receipts = result["receipts"]
        else:
            assert witness_receipts == result["receipts"]
        assert_head(command("measure"),certified)
    seals.append(seal)
    checkpoints.append(checkpoint)
    receipt_groups.append(witness_receipts)
    if intent["body"]["kind"]=="compute":
        compute_ids.append(txid)
    print("Native stdio quorum", certified.height, sorted(cert), flush=True)
    return certified,checkpoint

with tempfile.TemporaryDirectory(prefix="fixture-seats-",dir=Path.cwd()) as scratch, contextlib.ExitStack() as network:
    if os.environ.get("SOVEREIGN_MTLS_PROGRESS_REVIEW"):
        transport=network.enter_context(open_transport(scratch,seats,cfg["chain"]))
    dirs={name:Path(scratch)/name for name in seats}
    for d in dirs.values(): d.mkdir(mode=0o700)
    with contextlib.ExitStack() as stack:
        opened={n:stack.enter_context(service(dirs[n],n,"open")) for n in seats}
        measurements={n:opened[n][0]("open",roster) for n in seats}
        for m in measurements.values(): assert_head(m,initial)
        module=compile_contract('(module (func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0)'
                                ' (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const 1))')
        deploy=native_sdk.proposal(initial,"alice","deploy",dict(contract=2,module=module))
        item=sign(initial,"compute",deploy["payload"])
        for command,_ in opened.values():
            assert command("admit",item)["accepted"]
        before,cp0=settle(opened,initial,item)
        pending=sign(before,"transfer",dict(to="bob",amount=7))
        tx_id=adapter["transaction_id"](pending)
        for command,_ in opened.values():
            accepted=command("admit",pending)
            assert accepted["accepted"] and not accepted["duplicate"]
            assert_head(command("measure"),before,(tx_id,))
        # Persist a real native signed proposal before process exit, not just an intent.
        proposer = leader(seats,0,before.height+1)
        time.sleep(LEADER_WAIT + 0.08)
        proposed = opened[proposer][0]("poll",[])
        announcement = json.loads(proposed["frame"])["announcement"]
        assert announcement["packet"]["validator"] == proposer
        assert proposed["seal"] is None
    with contextlib.ExitStack() as stack:
        restarted={n:stack.enter_context(service(dirs[n],n,"restore")) for n in seats}
        for n,(command,pid) in restarted.items():
            assert pid != opened[n][1]
            restored=command("restore",roster,cp0)
            assert_head(restored,before,(tx_id,))
            assert measurements[n]["identity"] == restored["identity"]
            assert command("admit",pending)["duplicate"]
        resumed_proposal = restarted[proposer][0]("poll",[])
        assert json.loads(resumed_proposal["frame"])["announcement"] == announcement
        after_payment,cp1=settle(restarted,before,pending)
        assert after_payment.state["accounts"]["bob"]["balance"] == before.state["accounts"]["bob"]["balance"] + 7
    with contextlib.ExitStack() as stack:
        restored={n:stack.enter_context(service(dirs[n],n,"restore")) for n in seats}
        for n,(command,pid) in restored.items():
            assert pid not in (opened[n][1],restarted[n][1])
            assert_head(command("restore",roster,cp1),after_payment)
        record=after_payment.state["compute"]["contracts"]["2"]
        invoke=native_sdk.proposal(after_payment,"alice","invoke",dict(contract=2,code=record["code"],epoch=record["epoch"],
            value=0,dependencies={},call=dict(operation=0,args=[0,0,0],fuel=6)))
        fresh=sign(after_payment,"compute",invoke["payload"])
        for command,_ in restored.values():
            assert command("admit",fresh)["accepted"]
        after_compute,_=settle(restored,after_payment,fresh)
        # The ordinary re-opened services, not a fixture that signs validator
        # certificates, certify the browser-target reference asset lifecycle.
        final=after_compute
        operations=[("deploy",None,None,None)]
        for asset,form,cap,units in ((1,1,9,4),(2,2,1,1)):
            operations.extend((("define",asset,form,cap),("mint",asset,"sponsor",cap),
                               ("transfer",asset,"recipient",units)))
        for action,asset,other,units in operations:
            proposal=community_test_lane.prepare_asset(final,final.chain_id,"sponsor",action,1,
                asset=asset,other=other,amount=units)
            signed=sign(final,"compute",proposal["payload"],"sponsor")
            for command,_ in restored.values():
                assert command("admit",signed)["accepted"]
            final,_=settle(restored,final,signed)
            item=community_test_lane.read_certified_receipt(final,final.chain_id,signed,final.state_commitment())
            assert item["receipt"]["status"]=="committed"
        final_payment=sign(final,"transfer",dict(to="recipient",amount=7))
        for command,_ in restored.values():
            assert command("admit",final_payment)["accepted"]
        final,_=settle(restored,final,final_payment)
        assert final.state["accounts"]["recipient"]["balance"]==8
        assert final.height==11
    replay=initial
    for seal in seals:
        replay=adapter["verify_certified"](replay,seal)
    assert replay.tip==final.tip and replay.state_commitment()==final.state_commitment()
    assert sum(a["balance"] for a in replay.state["accounts"].values()) == sum(funds.values())
    assert replay.state["compute"]["receipts"][adapter["transaction_id"](fresh)]["result"]==1
    assert ((assets.inspect(replay,1,1,"recipient")["balance"],assets.inspect(replay,1,2,"recipient")["balance"])==("4","1"))
    print("PASS: 4 isolated validator subprocesses, 12 process launches, 11 genuine native quorums; deployed Compute, safely "
          "reopened a witnessed floor and an already signed pending proposal, settled the exact TEST payment once, "
          "reopened again, certified fresh Compute, defined/minted/transferred a fungible token and NFT, then certified a fresh TEST payment. Independent replay conserved 10,000 TEST.")
    if transport is not None:
        transport.result(len(seals))
    print("Local fixture transport/witnesses only; not AWS, browser, independent operators or public commissioning.")

    if len(sys.argv) == 4:
        # Public-proof structure from the ephemeral rehearsal only. No key files,
        # role stores, local state snapshots or addresses are included.
        public_proofs=dict(**{k:cfg[k] for k in ("genesis","chain","policy","pin")},
            source="f1451c5747db481977bc0b1bf2aac89130108ad7",seals=seals,
            checkpoints=checkpoints,receipts=receipt_groups,compute_ids=compute_ids,
            final_tip=final.tip,payment_id=adapter["transaction_id"](final_payment),
            payment_amount=7,minimum=dict(chain=cfg["chain"],pin=cfg["pin"],height=1,
                head=digest(checkpoints[0]),tip=checkpoints[0]["statement"]["block_id"]))
        with open(sys.argv[3],"xb") as target:
            target.write(json.dumps(public_proofs,sort_keys=True,separators=(",",":")).encode())
