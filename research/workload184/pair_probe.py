"""W1-B. Same signed native workload, existing two-sender batch policy, TEST only."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns, sleep

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.live_admission import submit
from plan import NS, SEEDS, schedule
from repro import check_start, require
from resources import Meter
from sovereign_run import genesis_material, write

POLICY = {"max_transfers":2, "collect_ms":1000}


def read_step(chain, seal, planned, balances):
    steps = seal["native_block"]["body"]["transactions"]
    expect = {x["actor"]:(x["to"],x["amount"]) for x in planned}
    for item in steps:
        body = item["body"]
        to, n = expect.pop(body["actor"])
        require(body["kind"]=="transfer" and body["payload"]=={"to":to,"amount":n,"fee":2}
                and set(item["signatures"])==set(ledger.PQ_ONLY_ALGORITHMS),"different signed payment")
        balances[body["actor"]]-=n+2
        balances[to]+=n
        balances["collector"]+=2
    require(not expect,"missing transfer")
    new = verify_certified(chain,seal)
    require({k:v["balance"] for k,v in new.state["accounts"].items()}==balances,"divergent balances")
    return new


def replay(out):
    genesis = loads((out/"genesis.json").read_bytes())
    require(genesis["native_batch"]==POLICY,"wrong signed batch configuration")
    balances = check_start(genesis)
    receipt = json.loads((out/"receipt.json").read_text())
    chain = StandardNativeLedger(genesis, OpenSSLCrypto())
    expected = schedule(receipt["seed"])[:34]
    require(len(receipt["rows"])==34, "incomplete offers")
    for actual, reference in zip(receipt["rows"],expected,strict=True):
        require(all(actual[k]==v for k,v in reference.items()) and
                actual["final_ns"]>actual["sent_ns"]>=actual["due_ns"],"substituted input")
    with (out/"seals.jsonl").open("rb") as f:
        for i in range(0,34,2):
            chain = read_step(chain,loads(f.readline()),expected[i:i+2],balances)
        require(not f.read(1),"extra effect")
    require(chain.tip==receipt["tip"] and chain.height==17,"unexpected history")
    return dict(tip=chain.tip,balances=balances,blocks=chain.height,
                seal_sha256=sha256((out/"seals.jsonl").read_bytes()).hexdigest())


def run(out,seed):
    from qualification.coalesced_live import CoalescedLiveNetwork
    from qualification.unified_network import StandardCrypto
    out.mkdir(mode=0o700)
    first, seats, keys = genesis_material()
    genesis = {**first.genesis,"native_batch": POLICY}
    balances = check_start(genesis)
    (out/"genesis.json").write_bytes(canonical(genesis))
    base = StandardNativeLedger(genesis, first.crypto)
    reader = StandardNativeLedger(genesis, StandardCrypto())
    rows = schedule(seed)[:34]
    with TemporaryDirectory() as tmp, (out/"seals.jsonl").open("xb") as stream:
        root = Path(tmp)/"peers"
        with CoalescedLiveNetwork(root,base,{k:keys[k] for k in seats}) as net:
            net.start(seats)
            meter = Meter(root,[net.members[k].pid for k in seats])
            meter.start()
            start = monotonic_ns()
            for i in range(0,34,2):
                pair = rows[i:i+2]
                sleep(max(0,(pair[-1]["due_ns"]+start-monotonic_ns())/NS))
                for row in pair:
                    row["sent_ns"]=monotonic_ns()-start
                    actor = row["actor"]
                    body=net.ledger.transaction("transfer",actor,{"to":row["to"],"amount":row["amount"]})
                    item=ledger.envelope(body,wallet.sign_message(base.crypto,keys[actor],ledger.tx_message(body)))
                    admission=submit(root/seats[0],item,standard=True)
                    require(admission["accepted"] and not admission["duplicate"],"admission refused")
                seal=net.collect(net.ledger.height+1,seats)
                stream.write(canonical(seal)+b"\n")
                stream.flush()
                reader=read_step(reader,seal,pair,balances)
                require(reader.tip==net.ledger.tip,"wrong tip")
                end=monotonic_ns()-start
                for row in pair:
                    row.update(heights=[reader.height],final_ns=end)
                print(seed,reader.height,round(end/NS,4),flush=True)
            resources=meter.end()
    write(out/"receipt.json",dict(seed=seed,rows=rows,tip=reader.tip))
    write(out/"resources.json",resources)
    write(out/"readback.json",replay(out))


if __name__=="__main__":
    os.umask(0o077)
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--seed",choices=SEEDS)
    a=parser.parse_args()
    if a.seed:
        run(a.directory,a.seed)
    else:
        require(replay(a.directory)==json.loads((a.directory/"readback.json").read_bytes()),"replay drift")
        print(a.directory.name,"PASS")
