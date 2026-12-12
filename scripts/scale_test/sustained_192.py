"""#184. Disposable TEST only. One matched triplet per offline machine."""
from contextlib import contextmanager, ExitStack
from functools import wraps
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns as now, process_time_ns, sleep
from unittest.mock import patch
import argparse
import json
import os
import resource
import shutil
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import busy_192 as h
from busy_192 import b, S, require, write, emit, fed, plan
from qualification import wallet_journey as journey

SOURCE = "5f19e6b51c0e69e1718e548fe023759eed0ea67c"
ORIGINAL = "74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865"
SEEDS = ["sustained192-v1-" + x for x in "GHI"]
CASES = plan.CASES
# Cross share in quarters, aggregate offers/s in eighths. Match prior work at every cell.
CELLS = [(2,10), (1,14), (3,9), (2,12), (1,16), (3,10), (3,11)]
WARMUP = 12
LIMITS = dict(block_ns=750_000_000, cross_ns=2*S, pending=1)
LEG = ("slot height finality_ns finality_cpu_ns finality_runq_ns sign_ns verify_ns "
       "component_load_ns component_publish_ns sync_ns relay_ns relay_cpu_ns relay_runq_ns "
       "proof_read_ns proof_verify_ns resolve_ns bytes").split()
EVENT = "due_ns begin_ns end_ns cpu_ns runq_ns involuntary".split()
BASE_PINS = {
    'busy_192.py':'ffc849cc2bdf808b0df66f4b8dc9bcf71c752ceb40bd9ceb023002b4f6e56200',
    'busy_plan.py':'552a6c8755d86c87ebf26d8d70fa55711d74bd8a403af7bc81d45f0c156ae8ca',
    'pool_bench.py':'c7e0403725ad0169a99258ac38ed06478424d786189e9b6293d5ce7a53e1dd2a',
    'rehearsal_control.py': b.CONTROL,
}


def position(rep, arm):
    return (arm-rep) % 3


def trace(n, rep, cell, warm=False, smoke=False):
    cross, eighths = CELLS[cell]
    size = 4 if smoke else WARMUP if warm else 200 if cross == 2 else 400
    seed = [SEEDS[rep], cross, eighths, "warm" if warm else "measured"]
    start = int(b.pin(seed)[:12],16) % n
    count = [0,0]
    stream = []
    for group in range(size//4):
        for value in sorted(range(4), key=lambda v:b.pin([seed,group,v])):
            x = int(value < cross)
            stream.append(["cross" if x else "local", (start+count[x]) % n, len(stream)*8*S//eighths])
            count[x] += 1
    return stream, (size*8*S+eighths-1)//eighths


def declaration(rep, arm, smoke=False):
    n,m = (2,9) if smoke else CASES[arm]
    return dict(source=SOURCE, baseline=ORIGINAL, wheel=b.WHEEL, provider=b.PROVIDER, smoke=smoke,
                code={**BASE_PINS, Path(__file__).name:b.digest(__file__)},
                mode="offline TEST", rep=rep, arm=arm, seed=SEEDS[rep], draw=SEEDS[rep]+"-duty",
                profile=vars(b.Screen(n,m,24 if smoke else 160)), core=position(rep,arm),
                supply=plan.TOTAL, address_mib=1536, leg=LEG, event=EVENT, limits=LIMITS, cells=[
                    dict(cross_quarters=x, eighths=q, warm=b.pin(trace(n,rep,i,True,smoke)[0]),
                         measured=b.pin(trace(n,rep,i,False,smoke)[0]), span_ns=trace(n,rep,i,False,smoke)[1])
                    for i,(x,q) in enumerate(CELLS)])


def sched():
    return int(Path("/proc/thread-self/schedstat").read_text().split()[1])


def core_ticks(cpu):
    return list(map(int,Path("/proc/stat").read_text().splitlines()[cpu+1].split()[1:9]))


def marker():
    return now(),process_time_ns(),sched()


def elapsed(old):
    return tuple(x-y for x,y in zip(marker(),old))


def sync(path):
    fd = os.open(path,os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Recorder:
    """Nested spans. Never sum children with parents."""
    def __init__(self):
        self.enabled = self.tracing = False
        self.legs = []

    @contextmanager
    def install(self):
        def wrap(method, name):
            @wraps(method)
            def timed(*args,**kwargs):
                if not self.enabled:
                    return method(*args,**kwargs)
                t=now()
                try:
                    return method(*args,**kwargs)
                finally:
                    self.current[name] += now()-t
            return timed

        with ExitStack() as stack:
            for obj,method,name in (
                (h.wallet,"sign_message","sign_ns"),
                (journey,"verify_certified","verify_ns"),
                (h.c.proof_components,"load","component_load_ns"),
                (h.c.proof_components,"publish","component_publish_ns"),
                (h.RotatingFederationHistory,"resolve","resolve_ns"),
                (h.RotatingFederationHistory,"append","proof_verify_ns"),
            ):
                stack.enter_context(patch.object(obj,method,wrap(getattr(obj,method),name)))
            yield


class Pool(h.Pool):
    def collect(self, item, label):
        if label != "load":
            return super().collect(item,label)
        rec=self.rec
        rec.current=d=dict.fromkeys(LEG,0)
        rec.enabled=True
        d["slot"],d["height"]=self.slot,self.chain.height+1
        t=marker()
        block=super().collect(item,label)
        dest=self.public/f"{self.slot}-{self.chain.height}.z"
        stamp=now()
        sync(dest)
        sync(self.public)
        d["sync_ns"]=now()-stamp
        d["finality_ns"],d["finality_cpu_ns"],d["finality_runq_ns"]=elapsed(t)
        rec.enabled=False
        return block


class Index(h.Index):
    def update(self, i, height):
        rec=self.rec
        if not rec.tracing:
            return super().update(i,height)
        d=rec.current
        require([d["slot"],d["height"]]==[i,height],"relay order")
        rec.enabled=True
        t=marker()
        read=now()
        data=(self.root/f"{i}-{height}.z").read_bytes()
        raw=h.zlib.decompress(data)
        item=json.loads(raw)
        d["proof_read_ns"]=now()-read
        require(item["slot"]==i and item["block"]["body"]["height"]==height,"relay data")
        self.history.append(i,item["block"])
        self.hashes.update(h.sha256(data).digest())
        self.bytes+=len(raw)
        self.order.append([i,height])
        d["bytes"]=len(raw)
        d["relay_ns"],d["relay_cpu_ns"],d["relay_runq_ns"]=elapsed(t)
        rec.enabled=False
        rec.legs.append([d[k] for k in LEG])


def verdict(events,span,cpu):
    blocks=[t for e in events for t in e["final"]]
    remote=[e["clock"][2]-e["clock"][0] for e in events if len(e["final"])==3]
    queue=[sum(e["clock"][0]<k*span//4<e["clock"][2] for e in events) for k in range(1,5)]
    flags=[]
    if queue[-1]>LIMITS["pending"]:
        flags.append("queue")
    if queue[-1]>queue[1]>0:
        flags.append("growth")
    if cpu>span:
        flags.append("CPU")
    if plan.quantile(blocks,99)>LIMITS["block_ns"]:
        flags.append("block")
    if plan.quantile(remote,99)>LIMITS["cross_ns"]:
        flags.append("cross")
    return dict(queue=queue,reasons=flags,block_max=max(blocks),cross_max=max(remote))


def measure(peers,index,registry,paid,p,cell):
    n,rep,smoke=len(peers),p["rep"],p["smoke"]
    rec=index.rec
    stream,span=trace(n,rep,cell,False,smoke)
    warm,_=trace(n,rep,cell,True,smoke)
    chains=lambda:[x.chain for x in peers]
    rec.tracing=True
    warm_start=b.cpu()
    warm_t=now()
    warm_bytes=index.bytes
    for kind,slot,_ in warm:
        b.serve(peers,index,kind,slot)
        paid+=kind=="cross"
    opened=h.reconcile(chains(),registry,paid)
    warm_ns,warm_cpu=now()-warm_t,b.cpu()-warm_start
    before=h.footprint(index.root)
    wire=index.bytes
    samples=[]
    cut=[]
    def cutoff(*args):
        if not cut:
            cut.extend((now()-t,b.cpu()-c))
    prev=signal.signal(signal.SIGALRM,cutoff)
    cpu=next(iter(os.sched_getaffinity(0)))
    require(cpu==p["core"] and os.sched_getaffinity(0)=={cpu},"affinity drift")
    ticks=core_ticks(cpu)
    rq=sched()
    c,t=b.cpu(),now()
    signal.setitimer(signal.ITIMER_REAL,span/S)
    try:
        for kind,slot,due in stream:
            target=t+due
            while now()<target:
                sleep(max(0,(target-now())/S))
            rec.legs=[]
            switches=resource.getrusage(resource.RUSAGE_SELF).ru_nivcsw
            begin=marker()
            final=b.serve(peers,index,kind,slot)
            end=marker()
            inv=resource.getrusage(resource.RUSAGE_SELF).ru_nivcsw-switches
            require(len(rec.legs)==len(final)==(1 if kind=="local" else 3),"incomplete service")
            samples.append(dict(clock=[due,begin[0]-t,end[0]-t,end[1]-begin[1],end[2]-begin[2],inv],
                                final=final,legs=rec.legs))
            paid+=kind=="cross"
        while now()<t+span:
            sleep(max(0,(t+span-now())/S))
        cutoff()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,prev)
    finished=b.cpu()-c
    totals=h.reconcile(chains(),registry,paid)
    cpu_ns,wall=b.cpu()-c,now()-t
    rec.tracing=False
    runq=sched()-rq
    core_delta=[y-x for x,y in zip(ticks,core_ticks(cpu))]
    return dict(cell=cell,events=samples,span_ns=span,opened=opened,warm_ns=warm_ns,warm_cpu_ns=warm_cpu,
                warm_bytes=wire-warm_bytes,cut_ns=cut[0],steady_cpu_ns=cut[1],drain_cpu_ns=finished-cut[1],
                reconcile_cpu_ns=cpu_ns-finished,cpu_ns=cpu_ns,elapsed_ns=wall,runq_ns=runq,
                ticks=core_delta,wire=index.bytes-wire,disk=h.footprint(index.root)-before,
                rss=h.rss(),checkpoints=[h.c.checkpoint(x) for x in chains()],totals=totals,
                verdict=verdict(samples,span,cpu_ns)),paid


def execute(root,work,out,lib,p):
    spec=b.Screen(**p["profile"])
    public=work/"public"
    public.mkdir()
    start,initial=now(),b.cpu()
    peers=[Pool(root,lib,spec,i,public) for i in range(spec.pools)]
    distinct=h.schedule.unique_members(h.schedule.membership(x.roles,x.policies,x.records,x.evidence)
                                      for x in peers)
    require(distinct==spec.pools*spec.members,"identity reuse")
    rec=Recorder()
    for x in peers:
        x.rec=rec
        x.private=work/f"staged-{x.slot}"
        x.private.mkdir()
    registry,geneses=fed.partition([x.raw for x in peers],rotating=True)
    write(public/"geneses.json",geneses)
    duties=h.prepare(peers,spec,geneses,p["draw"])
    index=Index(public,geneses,peers)
    index.rec=rec
    isolated,opened=h.connect(peers,index,registry)
    opening=dict(duties=duties,isolated=isolated,opened=opened,duplicates=[x.refused for x in peers],
                 opening_bytes=h.footprint(public),setup_cpu_ns=b.cpu()-initial,setup_wall_ns=now()-start)
    write(out/"opening.json",opening)
    emit("opened",out.name,opening["setup_wall_ns"]/S)
    paid=len(peers)
    with rec.install():
        for i in range(1 if p["smoke"] else len(CELLS)):
            row,paid=measure(peers,index,registry,paid,p,i)
            write(out/f"w{i}.json",row)
            emit("drained",out.name,i,row["verdict"],"CPU",round(row["cpu_ns"]/S,3))
    exits=h.retire(peers,index)
    totals=h.reconcile([x.chain for x in peers],registry,paid)
    tips=[h.c.checkpoint(x.chain) for x in peers]
    write(public/"order.json",index.order)
    sync(public/"order.json")
    sync(public)
    require(index.bytes==sum(x.proof_bytes for x in peers),"relay count drift")
    emit("replay",out.name,len(index.order))
    cpu0,t0=b.cpu(),now()
    result=subprocess.run([sys.executable,"-I",str(Path(h.__file__).resolve()),"cold",str(public)],
                          check=True,stdout=subprocess.PIPE)
    recovery_ns,recovery_cpu=now()-t0,b.cpu()-cpu0
    fresh=json.loads(result.stdout)
    require(fresh["checkpoints"]==tips and fresh["digest"]==index.hashes.hexdigest()
            and fresh["totals"]==totals,"cold history mismatch")
    receipt=dict(exits=exits,terminal=totals,recovered=fresh,checkpoints=tips,
                 blocks=len(index.order),proof_bytes=index.bytes,disk_bytes=h.footprint(public),
                 genesis=b.digest(public/"geneses.json"),order=b.digest(public/"order.json"),
                 cpu_ns=b.cpu()-initial,wall_ns=now()-start,rss=h.rss(),recovery_ns=recovery_ns,
                 recovery_cpu_ns=recovery_cpu,operators=0,live_credit=0,qualification=False,
                 evidence=b.pin({x.name:b.digest(x) for x in sorted(out.glob("*.json"))}))
    write(out/"receipt.json",receipt)
    emit("verified",out.name,b.pin(receipt))


def worker(args,rep,arm):
    os.umask(0o077)
    p=declaration(rep,arm,args.smoke)
    os.sched_setaffinity(0,{p["core"]})
    resource.setrlimit(resource.RLIMIT_AS,(1536<<20,1536<<20))
    lib=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    b.verify_install(args.wheel,lib)
    require(all(b.digest(HERE/k)==v for k,v in BASE_PINS.items()),"changed baseline")
    out=args.out/f"{'GHI'[rep]}-{CASES[arm][0]}"
    out.mkdir()
    write(out/"plan.json",p)
    emit("pinned",out.name,b.pin(p))
    with (TemporaryDirectory(prefix="steady-keys-",dir="/dev/shm") as private,
          TemporaryDirectory(prefix="steady-proof-",dir=args.disk) as work):
        execute(Path(private),Path(work),out,lib,p)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("wheel",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("disk",type=Path)
    cli.add_argument("repeat",type=int,choices=range(3))
    cli.add_argument("--arm",type=int,choices=range(3))
    cli.add_argument("--smoke",action="store_true")
    args=cli.parse_args()
    if args.arm is not None:
        worker(args,args.repeat,args.arm)
        return
    require(set(range(4))<=os.sched_getaffinity(0),"need four logical CPUs")
    require(shutil.disk_usage(args.disk).free>=((1 if args.smoke else 5)<<30),"insufficient proof disk")
    require(shutil.disk_usage("/dev/shm").free>=(512<<20),"insufficient private scratch")
    os.umask(0o077)
    args.out.mkdir()
    write(args.out/"machine.json",dict(cpus=sorted(os.sched_getaffinity(0)),
          model=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                     if x.startswith("model name")),python=sys.version,repeat=args.repeat,
          disk_free=shutil.disk_usage(args.disk).free,source=os.environ.get("GITHUB_SHA")))
    jobs=[]
    for pos in range(1 if args.smoke else 3):
        arm=(args.repeat+pos)%3
        cmd=[sys.executable,"-I",str(Path(__file__).resolve()),*sys.argv[1:],"--arm",str(arm)]
        jobs.append((arm,subprocess.Popen(cmd)))
        sleep(1)
    status={arm:job.wait() for arm,job in jobs}
    emit(status)
    require(not any(status.values()),"incomplete histories, retain evidence")


if __name__=="__main__":
    main()
