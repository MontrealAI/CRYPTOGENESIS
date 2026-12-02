"""Qualify one independently keyed, fully funded procurement manifest on a valueless native chain."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from subprocess import check_output
from time import perf_counter

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification import commission_pool as pool, institution_fixture as fixture
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import evm, native_sdk, omega_campaign, service_order

BUYER, FIRST, SECOND = "sponsor-0", "reviewer-0", "reviewer-1"
WORKERS = tuple(f"worker-{i}" for i in range(4))
COUNT = 4097
EXPIRY = 16


def required(value, message):
    if not value:
        raise ValueError(message)


def as_address(chain, who):
    return evm.native_address(chain.state["accounts"][who]["compute_id"])


def spec_at(i):
    return sha256(f"Test order {i:05d}; report x*x+3*x+7 for integer x={i}".encode()).hexdigest()


def result_at(i):
    value = i*i + 3*i + 7
    return sha256(f"Test order {i:05d}: {value}".encode()).hexdigest()


def rows(chain):
    return [pool.Commission(as_address(chain, WORKERS[i % len(WORKERS)]), spec_at(i), 1) for i in range(COUNT)]


def native_material(source):
    crypto, validators, keys, genesis = fixture.material()
    omega_campaign.policies(genesis)
    for actor in (BUYER, FIRST, SECOND, *WORKERS):
        genesis["accounts"][actor]["balance"] += 4_000_000
    genesis["omega_reserve"]["ceiling"] = sum(a["balance"] for a in genesis["accounts"].values())
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
    cfg = {"constitution": evolution_constitution.pin(), "active": {
        name: registry.descriptor(impl, source, digest("test-dependency",name), digest("test-spec",name),
                                  digest("test-observation",name)) for name,impl in registry.BASE.items()},
        "reviewers": {name: ledger.make_policy(k.values()) for name,k in reviewers.items()}}
    genesis[registry.FIELD] = cfg
    net = SealingFixture(StandardNativeLedger(genesis,crypto), validators,keys)
    chain = net.ledger
    lock = Path(evm.__file__).with_name("prague-requirements.txt").read_text()
    descriptor = registry.descriptor(evm.PROFILE,source,digest("sovereign-prague-dependency-list-v1",lock),
                                     evm.specification(),digest("commission-review","isolated native Prague"))
    plan = {"component":"evm","previous":digest("evolution-capability-v1",registry.active(chain.state,"evm")),
            "successor":descriptor,"constitution":cfg["constitution"],"parent":chain.tip,
            "state_root":chain.state_commitment(),"height":chain.height+1}
    tx = chain.transaction(registry.KIND,"governance",plan,valid_for=1)
    approvals = {seat:fixture.sign(chain,keys,seat,ledger.tx_message(tx)) for seat in sorted(chain.state["governors"])[:chain.quorum]}
    proof = wallet.sign_message(crypto,reviewers["evm"],ledger.proof_message(tx))
    net.include(ledger.envelope(tx,approvals=approvals,proof=proof))
    return genesis, net, keys


def supply(chain):
    return (sum(a["balance"] for a in chain.state["accounts"].values())
            + sum(a["balance"] for a in chain.state["compute"].get("evm",{}).values()))


def verify(directory, trusted):
    genesis = wallet.read_json(directory/"genesis.json")
    history = NativeHistory(genesis,trusted["chain_id"],seal_reader(directory/"seals"),retain_blocks=False)
    history.advance(trusted["height"],trusted["tip"])
    chain = history.ledger
    required(pins(chain) == trusted, "certified head or state root differs")
    manifest, manifest_digest = pool.read_manifest(directory/"roster.jsonl")
    required(manifest.commissions==tuple(rows(chain)),"order roster diverges from the prospective specifications")
    for i, item in enumerate(manifest.commissions):
        required(pool.verify(manifest.root,COUNT,i,item,manifest.proof(i)),"invalid complete manifest")
    compiled = pool.contract()
    first, second = (as_address(chain,n) for n in (FIRST,SECOND))
    required(len(chain.state["compute"]["evm"])==1, "unexpected deployed address")
    address = next(iter(chain.state["compute"]["evm"]))
    reports = []
    for height in range(2,chain.height+1):
        block = history.blocks[height-1]
        packet = block["body"]["transactions"][0]
        body = packet["body"]
        receipt = chain.state["compute"]["receipts"][transaction_id(packet)]
        if height == 3:
            actual = body["payload"]
            required(body["actor"]==BUYER and actual["action"]=="evm_create"
                     and actual["input"]["value"]==manifest.root[1]
                     and actual["input"]["data"]==pool.creation(manifest,EXPIRY,as_address(chain,BUYER),first,second)
                     and receipt["status"]=="committed" and receipt["evm"]["address"]==address,
                     "certified funded root, exact amount, roles, or expiry differs")
        reports.append((body["actor"],receipt["status"],receipt["fee"],receipt["evm"]["gas_used"]))
    required(len(reports)==17 and sum(s=="committed" for _,s,_,_ in reports)==8, "wrong lifecycle")
    world = chain.state["compute"]["evm"]
    required(len(world)==1, "unexpected contracts")
    address, record = next(iter(world.items()))
    required(record["code"] == pool.contract()["runtime"] and record["balance"] == 0, "deployed code or final custody differs")
    def inspect(selector, argument=""):
        data = compiled["selectors"][selector]+argument
        result = evm.query(chain,BUYER,address,evm.code_commitment(compiled["runtime"]),data,gas=35_000)
        required(result["outcome"]=="success" and len(result["output"])==64,"status query failed")
        return int(result["output"],16)
    required(inspect("root()")==int.from_bytes(manifest.root[0],"big") and inspect("count()")==COUNT
             and inspect("allocated()")==COUNT and inspect("closed()")==1
             and all(inspect("paid(uint32)",pool.words(i))==paid for i,paid in ((0,1),(2048,0),(COUNT-1,1))),
             "certified roster or individual payout statuses differ")
    initial = {n:r["balance"] for n,r in genesis["accounts"].items()}
    actors = chain.state["accounts"]
    fees = {n:sum(f for a,_,f,_ in reports if a==n) for n in initial}
    expected = {n:initial[n]-fees[n] for n in initial}
    expected[BUYER] -= 2
    expected[WORKERS[0]] += 2
    expected["collector"] += sum(fees.values())
    required(all(actors[n]["balance"]==b for n,b in expected.items()),"independent actor or fee reconciliation failed")
    required(initial["endowment"]==actors["endowment"]["balance"] and supply(chain)==sum(initial.values()), "native supply or original reserve changed")
    return {"certified":trusted,"root":manifest.root[0].hex(),"funded":manifest.root[1], "roster_sha256":manifest_digest,
            "settled":2,"refunded":COUNT-2,"native_fees":sum(fees.values()),
            "native_gas_used":sum(g for *_,g in reports),"individually_verified_paths":COUNT,
            "stored_slots":len(record["storage"]),"source":chain.state[registry.FIELD]["active"]["evm"]["source"],
            "accounts_conserved":True,"endowment_preserved":True,"roles":"distinct signing policies in one controlled runner"}


def run(directory):
    directory.mkdir(parents=True,exist_ok=False)
    (directory/"seals").mkdir()
    source = check_output(["git","-C",str(Path(__file__).resolve().parents[1]),"rev-parse","HEAD"],text=True).strip()
    started = perf_counter()
    genesis, net, keys = native_material(source)
    original = supply(net.ledger)
    manifest = pool.Manifest(rows(net.ledger))
    with (directory/"roster.jsonl").open("x") as output:
        for item in manifest.commissions:
            output.write(json.dumps(vars(item),sort_keys=True,separators=(",",":"))+"\n")
    compiled = pool.contract()
    code = evm.code_commitment(compiled["runtime"])
    first,second = (as_address(net.ledger,n) for n in (FIRST,SECOND))
    init = pool.creation(manifest,EXPIRY,as_address(net.ledger,BUYER),first,second)
    store = []
    def act(label, actor, data, expected="committed", value=0, create=False):
        chain = net.ledger
        message = {"data":data,"value":value,"gas":800_000 if create else 110_000}
        if not create:
            message.update(to=address,code=code)
        proposal = native_sdk.proposal(chain,actor,"evm_create" if create else "evm_call",message)
        packet = fixture.signed(chain,keys,"compute",actor,proposal["payload"])
        tick = perf_counter()
        net.include(packet)
        result = net.ledger.state["compute"]["receipts"][transaction_id(packet)]
        required(result["status"]==expected,f"{label}: expected {expected}, observed {result['status']}")
        required(supply(net.ledger)==original,"exact native supply changed")
        store.append({"height":net.ledger.height,"name":label,"actor":actor,"outcome":expected,"fee":result["fee"],
            "gas_used":result["evm"]["gas_used"],"seconds":perf_counter()-tick})
        return result["evm"]
    act("underfunded constructor",BUYER,init,"reverted",COUNT-1,True)
    address = act("funded roster",BUYER,init,value=COUNT,create=True)["address"]
    required(net.ledger.state["compute"]["evm"][address]["balance"]==COUNT,"escrow not fully funded")
    def call(i, override=None, ev=None):
        return pool.review_call(i,override or manifest.commissions[i],ev or result_at(i),manifest.proof(i))
    revoke = compiled["selectors"]["disallow(uint32)"]
    refund = compiled["selectors"]["refund()"]
    act("unauthorized reviewer",WORKERS[0],call(0),"reverted")
    act("second before first",SECOND,call(0),"reverted")
    wrong = pool.Commission(manifest.commissions[0].payee,manifest.commissions[0].spec,2)
    act("altered obligation",FIRST,call(0,wrong),"reverted")
    act("first attestation",FIRST,call(0))
    act("mismatched evidence",SECOND,call(0,ev=sha256(b"different result").hexdigest()),"reverted")
    act("agreement and payout",SECOND,call(0))
    act("duplicate compensation",SECOND,call(0),"reverted")
    act("last first attestation",FIRST,call(COUNT-1))
    act("last second attestation",SECOND,call(COUNT-1))
    act("premature refund",BUYER,refund,"reverted")
    act("disputed first attestation",FIRST,call(2048))
    act("independent rejection",SECOND,revoke+pool.words(2048))
    act("expired claim",FIRST,call(1),"reverted")
    act("refund remaining existing units",BUYER,refund)
    act("second refund",BUYER,refund,"reverted")
    wallet.write_json(directory/"genesis.json",genesis)
    for height,seal in enumerate(net.seals,1):
        wallet.write_json(directory/"seals"/f"{height:08d}.json",seal)
    head = pins(net.ledger)
    wallet.write_json(directory/"pins.json",head)
    elapsed = perf_counter()-started
    replay_start = perf_counter()
    result = verify(directory,head)
    result["replay_with_cached_deterministic_evm_effects_seconds"] = perf_counter()-replay_start
    result.update(steps=store,elapsed_including_signing_and_persistence_seconds=elapsed,
                  comparison=sqlite_comparison(directory,manifest,net,store,init,address),archive_bytes=sum(p.stat().st_size for p in (directory/"seals").iterdir())+(directory/"genesis.json").stat().st_size)
    return result


def sqlite_comparison(directory, manifest, net, steps, init, address):
    """A durable single-writer SQL alternative consumes the same signed instructions."""
    path = directory/"procurement.sqlite3"
    started = perf_counter()
    art = pool.contract()
    code = evm.code_commitment(art["runtime"])
    selectors = art["selectors"]
    checks = 0
    with sqlite3.connect(path) as db:
        db.executescript("""
            PRAGMA synchronous=FULL;
            CREATE TABLE roster(id INTEGER PRIMARY KEY, payee TEXT NOT NULL, spec TEXT UNIQUE NOT NULL,
                                amount INTEGER CHECK(amount>0), evidence TEXT, paid INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE custody(cash INTEGER NOT NULL CHECK(cash>=0), closed INTEGER NOT NULL, refunded INTEGER NOT NULL);
            CREATE TABLE instruction(height INTEGER PRIMARY KEY, actor TEXT NOT NULL, nonce INTEGER NOT NULL,
                                     committed INTEGER NOT NULL, packet TEXT NOT NULL, UNIQUE(actor,nonce));
            """)
        db.executemany("INSERT INTO roster(id,payee,spec,amount) VALUES(?,?,?,?)",
                       ((i,c.payee,c.spec,c.amount) for i,c in enumerate(manifest.commissions)))
        db.commit()
        def process(actor,call,kind,height):
            if kind=="evm_create":
                valid = (actor==BUYER and call["data"]==init and call["value"]==manifest.root[1]
                         and db.execute("SELECT count(*) FROM custody").fetchone()==(0,))
                if valid:
                    db.execute("INSERT INTO custody VALUES(?,0,0)",(call["value"],))
                return valid
            cash, closed = db.execute("SELECT cash,closed FROM custody").fetchone()
            if closed or call["to"]!=address or call["code"]!=code or call["value"]!=0:
                return False
            selector,data = call["data"][:8],call["data"][8:]
            if selector==selectors["refund()"]:
                if actor!=BUYER or height<EXPIRY:
                    return False
                db.execute("UPDATE custody SET refunded=cash,cash=0,closed=1")
                return True
            if actor not in (FIRST,SECOND):
                return False
            if selector==selectors["disallow(uint32)"]:
                return db.execute("UPDATE roster SET evidence=NULL WHERE id=? AND evidence IS NOT NULL",
                                  (int(data,16),)).rowcount==1
            if height>=EXPIRY or selector!=selectors[pool.REVIEW]:
                return False
            args = [data[i:i+64] for i in range(0,len(data),64)]
            idx, payee, spec, amount, evidence = int(args[0],16),args[1][-40:],args[2],int(args[3],16),args[4]
            entry = db.execute("SELECT payee,spec,amount,evidence,paid FROM roster WHERE id=?",(idx,)).fetchone()
            if (not entry or entry[:3]!=(payee,spec,amount) or entry[4] or not int(evidence,16)
                    or payee in {as_address(net.ledger,n) for n in (BUYER,FIRST,SECOND)}):
                return False
            if actor==FIRST:
                if entry[3] is not None or db.execute("SELECT COUNT(*) FROM roster WHERE evidence IS NOT NULL AND paid=0").fetchone()[0]>=32:
                    return False
                db.execute("UPDATE roster SET evidence=? WHERE id=?",(evidence,idx))
            else:
                if entry[3]!=evidence or cash<amount:
                    return False
                db.execute("UPDATE roster SET paid=1,evidence=NULL WHERE id=?",(idx,))
                db.execute("UPDATE custody SET cash=cash-?",(amount,))
            return True
        for step in steps:
            height=step["height"]
            packet=net.seals[height-1]["native_block"]["body"]["transactions"][0]
            body=packet["body"]
            actor=body["actor"]
            service_order._authorize(net.ledger,actor,packet["signatures"],ledger.tx_message(body))
            required(body["chain_id"]==net.ledger.chain_id and body["valid_until"]>=height,"incorrect signer domain")
            with db:
                previous=db.execute("SELECT COALESCE(MAX(nonce),-1) FROM instruction WHERE actor=?",(actor,)).fetchone()[0]
                required(body["nonce"]==previous+1,"out-of-sequence signed SQL instruction")
                ok=process(actor,body["payload"]["input"],body["payload"]["action"],height)
                required(ok==(step["outcome"]=="committed"),"SQL authorization or accounting differs")
                db.execute("INSERT INTO instruction VALUES(?,?,?,?,?)",
                           (height,actor,body["nonce"],int(ok),json.dumps(packet,sort_keys=True,separators=(",",":"))))
            checks+=1
        required(db.execute("SELECT SUM(amount) FROM roster WHERE paid=1").fetchone()==(2,)
                 and db.execute("SELECT cash,closed,refunded FROM custody").fetchone()==(0,1,COUNT-2),"conventional balance mismatch")
    return {"seconds":perf_counter()-started,"bytes":path.stat().st_size,"rows":COUNT,"settled":2,"refunded":COUNT-2,
            "same_signed_instructions_verified":checks,"sqlite_version":sqlite3.sqlite_version,
            "trust":"one durable SQL writer; authenticated instructions, no independent validator quorum or certified history"}

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("run","verify"))
    cli.add_argument("directory",type=Path)
    cli.add_argument("--pins",type=Path)
    args=cli.parse_args()
    if args.mode=="verify" and not args.pins:
        cli.error("verify needs separately retained pins")
    result=run(args.directory) if args.mode=="run" else verify(args.directory,wallet.read_json(args.pins))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
