"""Keyless TEST replay of both rotating histories and all four funded outputs.

Run against the unchanged installed checkout. Only the two recorded fixture
ZIPs can enter the offline path. Before the live site fault, use freeze on
witness-held public histories. Never prime the receiver with these files.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, native_federation as fed, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification.federation_schedule import outputs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"site-49"))
from site_reader import cold, op, require, PINS

FP = op.FP
RULES = json.loads(PINS.read_bytes())
SOURCE = RULES["build"]["source"]
SUPPLEMENT = "c0535e9e9e57a749b85d424b2233586590d315b6"
STEPS = {417:"domain_claim",418:"domain_cancel",419:"domain_settle",420:"domain_refund"}


def check_build(wheel):
    build = RULES["build"]
    require(sys.flags.isolated and cold.c.source_identity() == (SOURCE, build["tree"]), "wrong TEST checkout")
    require(all(cold.digest(Path(k)) == v for k,v in RULES["source_files"].items()), "harness drift")
    op.verify_install(wheel, build)


def reconcile(chains, registry, statuses):
    """Cross-check spendable, application escrow and in-flight value at each causal cut."""
    actual = fed.reconcile(chains, registry)
    expected = dict.fromkeys(("pending","claimed","cancelled","settled","refunded"), 0)
    held = 0
    for row in statuses:
        expected[row["status"]] += 1
        if row["status"] in ("pending","cancelled"):
            held += row["amount"]
    require(len(statuses) == 4 and sum(row["amount"] for row in statuses) == 40
            and actual == dict(domains=2, supply=2000, spendable=2000-held, application_escrow=0,
                               in_transit=held, entitlements=expected), "wrong TEST conservation or decision")
    return actual


def binding(chains, reserves):
    rows = []
    for i, chain in enumerate(chains):
        routes = chain._state[fed.FIELD]
        transaction = reserves[i]["body"]["transactions"][0]["body"]
        require(chain.height == 415 and fed.slot(chain) == i and not routes["incoming"]
                and len(routes["outgoing"]) == 2 and transaction["kind"] == "domain_reserve"
                and fed._outputs(transaction) == outputs(i,2), "unfunded, premature or changed reservation")
        for n, out in enumerate(outputs(i,2)):
            key = fed.entitlement(transaction,n)
            record = routes["outgoing"][key]
            require(record == dict(status="reserved", origin=i, destination=1-i,
                                   recipient=out["recipient"], owner=transaction["actor"], amount=out["amount"]),
                    "h415 obligation differs from its h91 funding")
            rows.append(dict(origin=i, destination=1-i, output=n, amount=out["amount"], status="pending",
                             entitlement_sha256=FP(key), funding_sha256=FP(reserves[i]),
                             record_sha256=FP(record), required="refund" if n else "settle"))
    require(len({r["entitlement_sha256"] for r in rows}) == 4, "reused entitlement")
    registry = chains[0]._genesis[fed.FIELD]["registry"]
    return dict(checkpoints=[cold.c.checkpoint(c) for c in chains], registry_sha256=FP(registry),
                obligations=rows, balances=reconcile(chains,registry,rows))


def refuse(index,slot,block,missing):
    """Only probe an offline copy, without touching any live signer or worker."""
    parent = index._sources[slot]
    checkpoint = cold.c.checkpoint(parent)
    before = deepcopy(parent._state[fed.FIELD])
    previous = FP(list(index._receipts.values()))
    try:
        index.append(slot,block)
    except ledger.LedgerError as error:
        if missing:
            require(str(error) == "rotating TEST receipt awaits its verified source checkpoint",
                    "refused for a different reason: "+str(error))
        else:
            require(str(error) == "block does not extend the current head"
                    and block["body"]["height"] == checkpoint["height"]
                    and ledger.block_id(block["body"]) == checkpoint["tip"], "not a duplicate")
        reason = str(error)
    else:
        raise ValueError("early or repeated closure accepted")
    require(index._sources[slot] is parent and cold.c.checkpoint(parent) == checkpoint
            and parent._state[fed.FIELD] == before and previous == FP(list(index._receipts.values())),
            "rejected transition mutated certified history")
    return dict(slot=slot, height=block["body"]["height"], block_sha256=FP(block), reason=reason,
                unchanged_height=checkpoint["height"], state_unchanged=True)


def load_seal(root, parent, height):
    require(height == parent.height+1, "out-of-order proof")
    scope = cold.c.proof_components.anchor(parent)
    folder = root/"seals"/f"{height:08d}"
    return cold.c.proof_components.load(folder,"seal",scope)["seal"]


def replay(paths, *, stop_at_cut=False, frozen=None, fixture=False, delayed=0):
    require(type(delayed) is int and delayed in (0,1), "invalid delayed slot")
    geneses = [wallet.read_json(p/"genesis.json") for p in paths]
    receiver = cold.c.StandardNativeLedger(geneses[0])
    index = RotatingFederationHistory(receiver, receipt_budget=6)
    require(receiver.committee_test and len(paths)==index.registry["domains"]==2, "wrong TEST federation")
    for i, genesis in enumerate(geneses):
        index.add_source(genesis)
        require(i in index._sources and index._sources[i].committee_test, "wrong order or network")
    holds, duplicates, reserves, traces = [], [], {}, {}
    cuts = {}

    def advance(i,h,seal=None):
        parent = index._sources[i]
        seal = seal or load_seal(paths[i],parent,h)
        block = seal["native_block"]
        # Full consensus seal, then the installed rotating history verifier.
        advanced = cold.c.verify_certified(parent,seal)
        index.append(i,block)
        require(advanced.height==h and cold.c.checkpoint(advanced)==cold.c.checkpoint(index._sources[i]),
                "native certificate and causal history differ")
        txs = block["body"]["transactions"]
        require(len(txs)==1, "workload drift")
        tx = txs[0]["body"]
        if h==91:
            reserves[i]=block
        elif h<=416:
            require(not tx["kind"].startswith("domain_"), "early cross-pool action")
        else:
            n = (h-417)%2
            origin = 1-i if h<419 else i
            key = fed.entitlement(reserves[origin]["body"]["transactions"][0]["body"],n)
            require(tx["kind"]==STEPS[h] and tx["payload"]["entitlement"]==key,
                    "decision or closure is for a different obligation")
            proof = tx["payload"]["receipt"]
            require(proof["source"]==1-i and proof["height"]==(91 if h<419 else h-2),
                    "wrong historical decision proof")
            trace = traces.setdefault(FP(key),{})
            phase = "decision" if h<419 else "closure"
            require(phase not in trace, "second accepted decision or closure")
            trace[phase] = dict(slot=i, height=h, action=tx["kind"], block_sha256=FP(block),
                                receipt_sha256=FP(proof), source_height=proof["height"], source_epoch=proof["epoch"])
            duplicates.append(refuse(index,i,block,False))

    def snapshot(name,chains=None):
        chains = chains or [index._sources[i] for i in (0,1)]
        statuses=[]
        for row in cut["obligations"]:
            i = row["origin"]
            origin = chains[i]._state[fed.FIELD]["outgoing"]
            identity = next(k for k in origin if FP(k)==row["entitlement_sha256"])
            decision = chains[1-i]._state[fed.FIELD]["incoming"].get(identity)
            status = origin[identity]["status"]
            if status=="reserved":
                status = decision["status"] if decision else "pending"
            statuses.append(dict(amount=row["amount"],status=status))
        cuts[name] = dict(heights=[c.height for c in chains], totals=reconcile(chains,index.registry,statuses))

    for i in (0,1):
        for h in range(1,416):
            advance(i,h)
    cut = binding([index._sources[i] for i in (0,1)],reserves)
    if frozen is not None:
        require(FP(frozen)==FP(cut), "unapproved h415 checkpoints or obligation vector")
    if fixture:
        require(all(cut["checkpoints"][i]["tip"]==p["isolated_tip"] for i,p in enumerate(RULES["retained"])),
                "wrong retained prefix")
    if stop_at_cut:
        return cut

    snapshot("pending")
    # Reorder proof availability only in this keyless verifier. Keep the
    # exact certified histories in order within each source.
    advance(1,416)
    snapshot("healthy_exit")
    advance(0,416)
    first = 1-delayed
    for h in (417,418):
        advance(first,h)
    decisions = [None,None]
    decisions[first] = index._sources[first]
    snapshot(f"waiting_for_slot_{delayed}")
    for h in (419,420):
        seal = load_seal(paths[first],index._sources[first],h)
        block = seal["native_block"]
        require(block["body"]["transactions"][0]["body"]["kind"]==STEPS[h], "wrong candidate")
        holds.append(refuse(index,first,block,True))
        advance(delayed,h-2)
        if h==420:
            decisions[delayed] = index._sources[delayed]
            snapshot("decisions",decisions)
        advance(first,h,seal)
    for h in (419,420):
        advance(delayed,h)
    snapshot("terminal")
    terminal=[cold.c.checkpoint(index._sources[i]) for i in (0,1)]
    if fixture:
        require(terminal==[p["checkpoint"] for p in RULES["retained"]],"changed terminal fixture")
    require(set(traces)=={o["entitlement_sha256"] for o in cut["obligations"]}
            and all(set(t)=={"decision","closure"} for t in traces.values())
            and [item["block_sha256"] for item in holds]==
                [t["closure"]["block_sha256"] for t in sorted(traces.values(),key=lambda t:t["closure"]["height"])
                 if t["closure"]["slot"]==first]
            and cuts["terminal"]["totals"]["entitlements"]["settled"]==2
            and cuts["terminal"]["totals"]["entitlements"]["refunded"]==2,
            "incomplete or changed closures")
    return dict(network="TEST",stage_pass=False,live_credit=0,operators_started=0,fixture=fixture,
                signed_seals=840,cut=cut,cut_sha256=FP(cut),terminal=terminal,cuts=cuts,
                traces=traces,withheld_proof_refusals=holds,repeated_block_refusals=duplicates)


def fixture_replay(archives,temp_parent,delayed=0):
    with TemporaryDirectory(dir=temp_parent) as folder:
        paths = []
        for i,source in enumerate(archives):
            pin=RULES["retained"][i]["pin"]
            require(source.is_file() and not source.is_symlink() and source.stat().st_size==pin["archive_bytes"]
                    and cold.digest(source)==pin["archive_sha256"],"wrong retained archive")
            target=Path(folder)/str(i)
            cold.unpack(source,target,pin)
            paths.append(target)
        result=replay(paths,fixture=True,delayed=delayed)
        result.update(source=SOURCE, supplement=SUPPLEMENT, wheel_sha256=RULES["build"]["wheel_sha256"],
                      archive_sha256=[p["pin"]["archive_sha256"] for p in RULES["retained"]])
        return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--temp-parent",type=Path)
    parser.add_argument("--delayed",choices=(0,1),type=int,default=0)
    parser.add_argument("archives",nargs=2,type=Path)
    args=parser.parse_args()
    check_build(args.wheel)
    wallet.write_json(args.output,fixture_replay(args.archives,args.temp_parent,args.delayed))
