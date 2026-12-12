"""Signed disposable TEST only. Keeps all eligible members through the last load window."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import local
from time import monotonic_ns as now, sleep
from unittest.mock import patch
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import busy_plan as plan
from busy_plan import b, S, SPAN, require
from cryptogenesis import native_federation as fed, wallet, ledger
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import federation_pool, federation_rehearsal as drill


def write(path,data):
    with path.open('xb') as stream:
        stream.write(b.encode(data))


def emit(*args):
    print(*args, file=sys.stderr, flush=True)


def footprint(root):
    return sum(p.stat().st_size for p in root.iterdir() if p.is_file())


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def reconcile(chains, registry, paid, isolated=False):
    n = len(chains)
    total = fed.reconcile(chains,registry)
    transit = 20*n if isolated else 0
    expected = dict(settled=0 if isolated else paid, refunded=0 if isolated else n,
                    pending=2*n if isolated else 0, claimed=0, cancelled=0)
    require(total==dict(domains=n, supply=plan.TOTAL, spendable=plan.TOTAL-transit,
                application_escrow=0, in_transit=transit, entitlements=expected), "TEST reconciliation failed")
    return total


class Pool(b.Control):
    """Keep the original collector and verify published components before storing certified bytes."""
    def __init__(self, root, library, profile, slot, public):
        super().__init__(root,library,profile,slot)
        self.raw["accounts"]["alice"]["balance"] = plan.TOTAL//profile.pools
        self.slot = slot
        self.public = public
        self.proof_bytes = self.last_bytes = 0

    def collect(self, item, label):
        anchor = c.proof_components.anchor(self.chain)
        super().collect(item,label)
        path = self.archive/"seals"/f"{self.chain.height:08d}"
        block = c.proof_components.load(path,"seal",anchor)["seal"]["native_block"]
        require(ledger.block_id(block["body"])==self.chain.tip, "component mismatch")
        data = b.encode(dict(slot=self.slot,block=block))+b"\n"
        self.proof_bytes += len(data)
        self.last_bytes = len(data)
        dest = self.public/f"{self.slot}-{self.chain.height}.z"
        with dest.open("xb") as fh:
            fh.write(zlib.compress(data,1))
        shutil.rmtree(path)
        return block


class Index:
    def __init__(self, root, geneses, peers=None):
        self.root, self.bytes, self.hashes, self.order = root,0,sha256(),[]
        first = peers[0].chain if peers else c.StandardNativeLedger(geneses[0])
        self.history = RotatingFederationHistory(first,receipt_budget=8192)
        for i,g in enumerate(geneses):
            self.history.add_source(g)
            if peers:
                self.history.bind(peers[i].chain)

    def update(self,i,h):
        data = (self.root/f"{i}-{h}.z").read_bytes()
        raw = zlib.decompress(data)
        item = json.loads(raw)
        require(item["slot"]==i and item["block"]["body"]["height"]==h, "causal proof mismatch")
        self.history.append(i,item["block"])
        self.hashes.update(sha256(data).digest())
        self.bytes += len(raw)
        self.order.append([i,h])


def cold(root):
    """Executed in an isolated interpreter with no signer input, key store or warm verifier caches."""
    geneses = json.loads((root/"geneses.json").read_bytes())
    order = json.loads((root/"order.json").read_bytes())
    index = Index(root,geneses)
    for i,h in order:
        index.update(i,h)
    chains = [index.history._sources[i] for i in range(len(geneses))]
    registry = geneses[0][fed.FIELD]["registry"]
    print(json.dumps(dict(checkpoints=[c.checkpoint(x) for x in chains], digest=index.hashes.hexdigest(),
                          totals=fed.reconcile(chains,registry), rss_kib=rss(), cpu_ns=b.cpu())))


def prepare(peers,spec,geneses,seed):
    """Each thread has its own public entropy stream. Never seed signing material."""
    ctx = local()
    def entropy(size):
        require(size==32,"unexpected entropy request")
        ctx.epoch += 1
        return b.entropy(seed,ctx.slot,ctx.epoch)

    def rotate(p):
        i = p.slot
        ctx.slot,ctx.epoch = i,0
        p.chain = c.StandardNativeLedger(geneses[i],p.crypto)
        p.plan,p.enrolled = c.preflight(p,p.policies,p.evidence,p.records,p.registry,
            spec.epochs,spec.first_draw,True,spec.committee,
            before_rotations=lambda parent:schedule.reservation(parent,p.keys))
        path = p.archive/"rotation-preflight.json"
        p.draw = wallet.read_json(path)
        require(ctx.epoch==spec.epochs and schedule.check_draw(spec,i,p.draw)==(spec.members,True),
                "duty projection failed")
        p.last = p.draw["rotations"][-1]["height"]
        p.start = p.draw["rotations"][2]["height"]-2
        require(p.last-p.start==2*(spec.epochs-2), "wrong duty length")
        emit("preflight",i,b.digest(path))
        while p.chain.height<p.last:
            tx = p.plan.intent(p.chain)
            p.collect(tx,"isolated")
            (p.plan.directory/str(p.chain.height)).unlink()
            if p.chain.height%100==0:
                emit("signed",i,p.chain.height)
        require(p.votes==set(p.roles) and p.duties==spec.count and p.chain.quorum==4
                and len(p.chain._state["validators"])==5, "incomplete duty record")
        emit("duties",i,p.duties,len(p.votes))
        return dict(slot=i,draw=b.digest(path),members=len(p.roles),performed=len(p.votes),included=len(p.included),
                    vote_digest=p.cut.hexdigest(),duties=p.duties,start=p.start+1,end=p.last,tip=p.chain.tip)

    with patch.object(c,"token_hex",entropy), ThreadPoolExecutor(max_workers=2) as workers:
        return list(workers.map(rotate,peers))


def connect(peers,index,registry):
    n = len(peers)
    isolated = reconcile([p.chain for p in peers],registry,0,True)
    for i,p in enumerate(peers):
        src = peers[i-1]
        block = src.actions["domain_reserve"]
        body = block["body"]["transactions"][0]["body"]
        require(fed._outputs(body)==schedule.outputs((i-1)%n,n), "wrong lifecycle transfer")
        claim = dict(output=0,entitlement=fed.entitlement(body,0),receipt=fed.receipt(src.chain,block))
        denial = p.submit(schedule.sign(p.chain,p.keys,"domain_claim",claim))
        require(not denial["accepted"] and "awaits its verified source checkpoint" in denial["reason"],
                "isolation did not hold")
    for i,p in enumerate(peers):
        for h in range(1,p.last+1):
            index.update(i,h)
        # First action after the forecast is a claim. Keep the paid exit until after the sweep.
        src = peers[i-1]
        block = src.actions["domain_reserve"]
        claim = dict(output=0,entitlement=fed.entitlement(block["body"]["transactions"][0]["body"],0),
                     receipt=fed.receipt(src.chain,block))
        p.next_claim = claim
    for i,p in enumerate(peers):
        # Use the exact signed envelope for both the one-step local forecast and collection.
        original = p.collect
        def decision(tx,label):
            if p.chain.height==p.last:
                require(tx["body"]["kind"]=="domain_claim" and tx["body"]["payload"]==p.next_claim,"wrong claim")
                p.plan.tips.append(ledger.block_id(p.chain.prepare_block([tx])))
            return original(tx,label)
        with patch.object(p,"collect",decision):
            federation_pool.decide(p,peers[i-1].actions["domain_reserve"],None,True)
        for h in (p.last+1,p.last+2):
            index.update(i,h)
    for i,p in enumerate(peers):
        dest = peers[(i+1)%n]
        federation_pool.decide(p,p.actions["domain_reserve"],
                               [dest.actions["domain_claim"],dest.actions["domain_cancel"]],False)
        require(len(set(p.refused))==4,"missing duplicate check")
        for h in (p.last+3,p.last+4):
            index.update(i,h)
    return isolated,reconcile([p.chain for p in peers],registry,n)


def retire(peers,index):
    out=[]
    for i,p in enumerate(peers):
        change = drill.prepare_exit(p,p.policies,p.evidence)
        def submit(tx):
            p.tls.check_intent(p.chain,tx)
            # prepare_exit reads back the supplied ledger object, advance a separate verifier too.
            original = p.chain
            block = p.collect(tx,"retire")
            original.commit(block)
            require(c.checkpoint(original)==c.checkpoint(p.chain),"exit replay drift")
        exit_record = change(p.chain,p.enrolled,submit)
        role = exit_record["role"]
        require(role in p.votes and drill.permanently_exited(p.chain,role)
                and p.tls.endpoints[role].pin not in p.tls.allowed_at(p.chain)
                and p.chain._state["accounts"][c.payee(role)]["balance"]>0, "paid exit failed")
        index.update(i,p.chain.height)
        out.append(exit_record)
    return out


def window(peers,index,registry,mix,volume,seed,paid):
    n=len(peers)
    warm = plan.offers(n,mix,4,seed)
    for kind,slot in warm:
        b.serve(peers,index,kind,slot)
        paid += kind=="cross"
    reconcile([p.chain for p in peers],registry,paid)
    inputs = plan.offers(n,mix,volume,seed)
    events=[]
    before = footprint(index.root)
    cpu,t = b.cpu(),now()
    for j,(kind,slot) in enumerate(inputs):
        due = j*SPAN//volume
        sleep(max(0,(t+due-now())/S))
        begin,cost,wire = now()-t,b.cpu(),index.bytes
        blocks = b.serve(peers,index,kind,slot)
        end = now()-t
        events.append(dict(kind=kind,source=slot,due=due,begin=begin,end=end,finality=blocks,
                           cpu_ns=b.cpu()-cost,relay_bytes=index.bytes-wire))
        paid += kind=="cross"
    sleep(max(0,(t+SPAN-now())/S))
    totals = reconcile([p.chain for p in peers],registry,paid)
    row = dict(seed=seed,mix=mix,volume=volume,events=events,cpu_ns=b.cpu()-cpu,wall_ns=now()-t,
               proof_growth=footprint(index.root)-before,peak_rss_kib=rss(),totals=totals,
               checkpoints=[c.checkpoint(p.chain) for p in peers])
    row.update(plan.score(row))
    return row,paid


def run(args,root,workspace,lib,spec,cores,smoke):
    public = workspace/"public"
    public.mkdir(mode=0o700)
    t,cpu=now(),b.cpu()
    n=spec.pools
    peers=[Pool(root,lib,spec,i,public) for i in range(n)]
    require(schedule.unique_members(schedule.membership(p.roles,p.policies,p.records,p.evidence)
                                    for p in peers)==n*spec.members,"reused identity")
    # Disk holds only signed proposals and public certificates. Transport keys stay in tmpfs.
    for peer in peers:
        peer.private = workspace / f"staged-{peer.slot}"
        peer.private.mkdir(mode=0o700)
    registry,geneses=fed.partition([p.raw for p in peers],rotating=True)
    write(public/"geneses.json",geneses)
    duties=prepare(peers,spec,geneses,plan.DUTY if not smoke else "smoke-busy")
    os.sched_setaffinity(0,{cores[0]})
    require(len(os.sched_getaffinity(0))==1, "unmatched capacity")
    index=Index(public,geneses,peers)
    isolated,opened=connect(peers,index,registry)
    base=dict(duties=duties,isolated=isolated,opened=opened,duplicates=[p.refused for p in peers],
              setup_cpu_ns=b.cpu()-cpu,setup_wall_ns=now()-t,opening_bytes=footprint(public))
    write(args.out/"opening.json",base)
    rows,paid=[],n
    def measure(mix,volume,seed):
        nonlocal paid
        row,paid=window(peers,index,registry,mix,volume,seed,paid)
        rows.append(row)
        write(args.out/f"w{len(rows):03}.json",row)
        emit("window",len(rows),mix,volume,seed,row["late"],row["reasons"])
    if smoke:
        measure("mixed",4,plan.SEEDS[0])
    else:
        for case in plan.tasks():
            measure(*case)
        for mix,volume in plan.extra(rows):
            for seed in plan.SEEDS:
                measure(mix,volume,seed)
    departures=retire(peers,index)
    final=reconcile([p.chain for p in peers],registry,paid)
    tips=[c.checkpoint(p.chain) for p in peers]
    write(public/"order.json",index.order)
    require(index.bytes==sum(p.proof_bytes for p in peers),"relay byte mismatch")
    ready=now()
    result=subprocess.run([sys.executable,"-I",str(Path(__file__).resolve()),"cold",str(public)],
                          check=True,stdout=subprocess.PIPE)
    restore=now()-ready
    fresh=json.loads(result.stdout)
    require(fresh["checkpoints"]==tips and fresh["digest"]==index.hashes.hexdigest() and fresh["totals"]==final,
            "cold proof recovery failed")
    return dict(recovered=fresh,terminal=final,exits=departures,recovery_ns=restore,
                cpu_ns=b.cpu()-cpu,wall_ns=now()-t,peak_rss_kib=rss(),disk_bytes=footprint(public),
                relay_bytes=index.bytes,blocks=len(index.order),windows=len(rows),
                genesis_sha256=b.digest(public/"geneses.json"),order_sha256=b.digest(public/"order.json"),
                live_credit=0,operators=0,qualification=False)


def main():
    if sys.argv[1:2]==["cold"]:
        cold(Path(sys.argv[2]))
        return
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("pools",type=int)
    parser.add_argument("members",type=int)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--proof-disk",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    lib=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    b.verify_install(args.wheel,lib)
    cores=sorted(os.sched_getaffinity(0))
    require(len(cores)==2 and (args.pools,args.members) in ([(2,9)] if args.smoke else plan.CASES),
            "two CPUs for preparation and declared shape required")
    resource.setrlimit(resource.RLIMIT_AS,(1536<<20,1536<<20))
    spec=b.Screen(args.pools,args.members,24 if args.smoke else 160)
    require(shutil.disk_usage(args.proof_disk).free >= 2<<30, "need scratch space for public proofs")
    args.out.mkdir(mode=0o700,parents=True)
    write(args.out/"plan.json",dict(base=plan.BASE,wheel=b.WHEEL,provider=b.PROVIDER,scope="offline TEST",
          shape=vars(spec),seeds=plan.SEEDS,steps=plan.STEPS,span_ns=SPAN,limits=plan.LIMITS,cores=cores,
          measured_core=cores[0],supply=plan.TOTAL,smoke=args.smoke,
          code={p.name:b.digest(p) for p in (Path(__file__),Path(plan.__file__),Path(b.__file__))}))
    emit("pinned",b.digest(args.out/"plan.json"))
    with (TemporaryDirectory(prefix="busy-private-") as tmp,
          TemporaryDirectory(dir=args.proof_disk,prefix="busy-proof-") as public):
        receipt=run(args,Path(tmp),Path(public),lib,spec,cores,args.smoke)
        receipt["evidence_sha256"]=b.pin({p.name:b.digest(p) for p in sorted(args.out.glob("*.json"))})
        write(args.out/"receipt.json",receipt)
    emit("complete",b.digest(args.out/"receipt.json"))


if __name__=="__main__":
    main()
