"""Single-allocation driver for the 192-identity payment comparison. Linux TEST only."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(HERE))
import sustained_audit as audit
import sustained_compare as prior
from sustained_audit import s, b
from paired import check, save, tables

SEEDS = tuple("sustained192-same-"+x for x in "JKL")
ORDER = tuple((r,(r+k)%3) for r in range(3) for k in range(3))
LIMIT = 1536 << 20
RAM = 512 << 20
DISK = 2 << 30
S = 1_000_000_000
NAMES = tuple(f"seat-{i:03d}" for i in range(192))
HARNESS = {**s.BASE_PINS, "sustained_192.py":prior.PROGRAM,
           "sustained_audit.py":"b2d005618f3ebd8eb502bb21bf0fcb2eb040039df1f1ad3871339d23e16554f8",
           "sustained_compare.py":"c513a5d50ce05f49abd0b362d5a17d5ccc4ad62f43a3947fd15251be87574f3b",
           "busy_report.py":"df4c6a77d5298bae4b3b5d27e696046d3db65e76efe82007b5d7b9b0f6e9ca6b",
           "pool_report.py":"bd8f3122e6c74fd5991ce45e4998f2b90102c8a6b74c2526386a4056482cb4df"}


class Roster(b.Screen):
    def roles(self, slot):
        check(self.members*self.pools==192 and 0<=slot<self.pools, "wrong roster")
        return NAMES[slot*self.members:(slot+1)*self.members]


def configure(cpu):
    # Only the experiment inputs change. The signed native methods stay intact.
    ctx=ExitStack()
    ctx.enter_context(patch.object(s,"SEEDS",SEEDS))
    ctx.enter_context(patch.object(s,"position",lambda rep,arm:cpu))
    ctx.enter_context(patch.object(b,"Screen",Roster))
    return ctx


def registration(cpu):
    check(all(b.digest(BASE/k)==v for k,v in HARNESS.items()), "upstream code mismatch")
    driver={k:b.digest(HERE/k) for k in ("serial.py","paired.py")}
    with configure(cpu):
        plans=[s.declaration(r,a) for r,a in ORDER]
    return dict(version="same192-JKL-1",installed_source=b.BASE,wheel=b.WHEEL,provider=b.PROVIDER,
                harness=HARNESS,driver=driver,roster=b.pin(NAMES),cpu=cpu,
                order=[[SEEDS[r],*s.CASES[a]] for r,a in ORDER],plans=list(map(b.pin,plans)),
                idle_s=30,guard_ns=750_000_000,cost_margin_pct=5,live_credit=0)


def cpuset(value):
    out=set()
    for item in value.split(","):
        ends=list(map(int,item.split("-")))
        out.update(range(ends[0],ends[-1]+1))
    return out


def filesystem(path):
    dev=path.stat().st_dev
    tag=f"{os.major(dev)}:{os.minor(dev)}"
    kinds={line.split(" - ",1)[1].split()[0] for line in Path("/proc/self/mountinfo").read_text().splitlines()
           if line.split()[2]==tag}
    return sorted(kinds),b.pin(tag)


def machine(disk,cpu,monitor,sensor):
    reasons=[]
    affinity=sorted(os.sched_getaffinity(0))
    sibling=Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
    siblings=sorted(cpuset(sibling.read_text().strip())) if sibling.is_file() else []
    if cpu not in siblings or monitor in siblings or not {cpu,monitor}<=set(affinity):
        reasons.append("unverified CPU placement or sibling separation")
    try:
        valid=bool(sensor and sensor.is_file() and sensor.resolve().is_relative_to("/sys")
                   and int(sensor.read_text())>0)
    except (OSError,ValueError):
        valid=False
    if not valid:
        reasons.append("no verified host temperature source")
    free=shutil.disk_usage(disk).free
    kind,device=filesystem(disk)
    if not kind or {"tmpfs","ramfs","devtmpfs"} & set(kind):
        reasons.append("proof volume must be durable")
    if free<=DISK:
        reasons.append("insufficient free proof workspace")
    if shutil.disk_usage("/dev/shm").free<=RAM:
        reasons.append("insufficient private scratch")
    model=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
               if x.startswith("model name"))
    boot=Path("/proc/sys/kernel/random/boot_id")
    if not boot.is_file():
        reasons.append("no boot continuity record")
    return dict(cpu=cpu,monitor=monitor,model=model,siblings=siblings,affinity=affinity,
                device=device,filesystem=kind,free_bytes=free,boot=b.digest(boot) if boot.is_file() else None,
                reasons=reasons,python=sys.version.split()[0],ticks_s=os.sysconf("SC_CLK_TCK"),
                thermal_source=b.pin(str(sensor.resolve())) if valid else None)


def installed(wheel):
    b.verify_install(wheel,Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    check(sys.version_info[:3]==(3,12,16), "Python version drift")


def authorize(path,digest,cpu,monitor,reg):
    check(path and digest, "missing allocation")
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==digest,"allocation digest mismatch")
    a=json.loads(raw)
    check(a["scope"]=="same192-JKL-1" and a["registration"]==b.pin(reg)
          and a["cpu"]==cpu and a["monitor"]==monitor and a["incremental_cents"]==0
          and all(a[k] is True for k in ("authorized","noncompeting","sibling_reserved",
                  "durable_storage","telemetry_approved","pilot_priority_preserved")),
          "allocation scope or approval")
    check(a["start_s"]<=time.time()<a["end_s"] and type(a["max_temp_mC"]) is int
          and a["max_temp_mC"]>0, "inactive allocation or missing thermal limit")
    return a


def ticks(cpu):
    line=next(x for x in Path("/proc/stat").read_text().splitlines() if x.startswith(f"cpu{cpu} "))
    return list(map(int,line.split()[1:9]))


def sample(machine,sensor):
    return dict(ns=time.monotonic_ns(),temp_mC=int(sensor.read_text()),
                load1=os.getloadavg()[0],ticks=[ticks(k) for k in machine["siblings"]])


def environment(m,trace,ceiling):
    check(len(trace)>1 and all(0<y["ns"]-x["ns"]<=15*S for x,y in zip(trace,trace[1:])),
          "incomplete host telemetry")
    check(all(0<t["temp_mC"]<ceiling for t in trace),"invalid temperature or thermal ceiling")
    for i,cpu in enumerate(m["siblings"]):
        d=[y-x for x,y in zip(trace[0]["ticks"][i],trace[-1]["ticks"][i],strict=True)]
        check(sum(d)>0 and min(d)>=0 and d[7]==0,"lost ticks or CPU steal")
        if cpu!=m["cpu"]:
            check(100*(sum(d)-d[3]-d[4])<=sum(d),"busy physical sibling")


def io_bytes():
    return int(next(x.split()[1] for x in Path("/proc/self/io").read_text().splitlines()
                    if x.startswith("write_bytes:")))


def worker(args,r,a,root):
    os.sched_setaffinity(0,{args.cpu})
    resource.setrlimit(resource.RLIMIT_AS,(LIMIT,LIMIT))
    installed(args.wheel)
    base=s.measure
    p=s.declaration(r,a)
    out=root/"packet"
    out.mkdir()
    s.write(out/"plan.json",p)
    def measured(peers,index,registry,paid,plan,cell):
        if cell==0:
            roles=tuple(y for x in peers for y in x.roles)
            operators=tuple(x.records[y]["operator"] for x in peers for y in x.roles)
            check(roles==NAMES and len(set(operators))==192, "population mismatch")
            s.write(root/"roster.json",dict(roles=b.pin(roles),operators=b.pin(operators)))
            before,c=time.monotonic_ns(),b.cpu()
            time.sleep(30)
            s.write(root/"idle.json",dict(wall_ns=time.monotonic_ns()-before,cpu_ns=b.cpu()-c))
        edges=[]
        def mark(cpu):
            edges.append(io_bytes())
            return ticks(cpu)
        with patch.object(s,"core_ticks",mark):
            result,count=base(peers,index,registry,paid,plan,cell)
        check(len(edges)==2 and edges[1]>=edges[0],"missing per-window writes")
        result["process_write_bytes"]=edges[1]-edges[0]
        return result,count
    with TemporaryDirectory(dir="/dev/shm") as private, TemporaryDirectory(dir=args.disk) as work:
        with patch.object(s,"measure",measured):
            s.execute(Path(private),Path(work),out,Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]),p)


def name(r,a):
    return SEEDS[r][-1]+"-"+str(a+2)


def observe(args,root,m,r,a,allocation):
    sensor=args.sensor
    trace=[]
    started=time.monotonic_ns()
    pid=os.fork()
    if not pid:
        try:
            os.setsid()
            signal.signal(signal.SIGTERM,signal.SIG_DFL)
            worker(args,r,a,root)
        except BaseException as exc:
            print("worker stopped",type(exc).__name__,file=sys.stderr,flush=True)
            s.write(root/"failure.json",dict(error=type(exc).__name__))
            os._exit(1)
        os._exit(0)
    status=None
    try:
        with (root/"host.jsonl").open("x") as stream:
            while True:
                row=sample(m,sensor)
                trace.append(row)
                print(b.encode(row).decode(),file=stream,flush=True)
                done,code=os.waitpid(pid,os.WNOHANG)
                if done:
                    status=code
                    break
                check(time.time()<allocation["end_s"],"allocation expired")
                check(0<row["temp_mC"]<allocation["max_temp_mC"],"thermal limit")
                time.sleep(min(5,max(0,allocation["end_s"]-time.time())))
    finally:
        if status is None:
            try:
                # Each worker owns its process group, including its cold reader.
                if os.getpgid(pid)==pid:
                    os.killpg(pid,signal.SIGTERM)
                else:
                    os.kill(pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
            os.waitpid(pid,0)
    check(status==0,"incomplete worker")
    check(time.time()<allocation["end_s"],"allocation expired")
    environment(m,trace,allocation["max_temp_mC"])
    s.write(root/"bounds.json",dict(start=started,finish=time.monotonic_ns()))


def inventory(root):
    return {str(p.relative_to(root)):b.digest(p) for p in sorted(root.rglob("*"))
            if p.is_file() and p!=root/"manifest.json"}


def crosscheck(packet,r,a,rows):
    # Independently reconstruct the raw service clocks, source counts and legs.
    n,m=s.CASES[a]
    heights=[2*m+321]*n
    for i,row in enumerate(rows):
        warm,_=s.trace(n,r,i,True)
        audit.old.arrival_blocks(heights,[(k,z) for k,z,_ in warm])
        raw=json.loads(packet[f"w{i}.json"])
        kinds,stages=prior.reconstruct(raw,n,i,{k:str(v) for k,v in row.items()},heights)
        check(kinds==[k for k,_,_ in s.trace(n,r,i)[0]] and
              heights==[c["height"] for c in raw["checkpoints"]],"different payment history")
        row.update({k+"_wall_s":v/S for k,v in stages.items()})


def audit_one(folder,r,a,ceiling):
    machine=json.loads((folder/"machine.json").read_bytes())
    trace=[json.loads(line) for line in (folder/"host.jsonl").read_bytes().splitlines()]
    environment(machine,trace,ceiling)
    bounds=json.loads((folder/"bounds.json").read_bytes())
    check(0<=trace[0]["ns"]-bounds["start"]<=15*S and
          0<=bounds["finish"]-trace[-1]["ns"]<=15*S,"unbound monitoring")
    packet={p.name:p.read_bytes() for p in (folder/"packet").glob("*.json")}
    check(set(packet)=={"plan.json","opening.json","receipt.json",*(f"w{i}.json" for i in range(7))},
          "partial worker archive")
    check(len(json.loads(packet["receipt.json"])["exits"])==s.CASES[a][0],"incomplete retirements")
    roster=json.loads((folder/"roster.json").read_bytes())
    check(roster["roles"]==b.pin(NAMES),"changed eligible identities")
    rows,legs,slow,total,ids=audit.audit(packet,r,a)
    crosscheck(packet,r,a,rows)
    total["operators_digest"]=roster["operators"]
    idle=json.loads((folder/"idle.json").read_bytes())
    check(idle["wall_ns"]>=30*S and 0<=idle["cpu_ns"]<=idle["wall_ns"],"missing idle")
    check((bounds["finish"]-bounds["start"])>=json.loads(packet["receipt.json"])["wall_ns"],
          "incomplete telemetry period")
    total.update(idle_s=idle["wall_ns"]/S,idle_cpu_s=idle["cpu_ns"]/S,
                 peak_temp_mC=max(t["temp_mC"] for t in trace),peak_load1=max(t["load1"] for t in trace))
    for i,row in enumerate(rows):
        raw=json.loads(packet[f"w{i}.json"])
        delta=raw["ticks"]
        busy_s=(sum(delta)-delta[3]-delta[4])/machine["ticks_s"]
        background=max(0,busy_s-raw["cpu_ns"]/S)
        check(0<=raw["runq_ns"]<=.01*raw["elapsed_ns"] and delta[7]==0 and min(delta)>=0
              and sum(delta)>0 and background<=.01*raw["elapsed_ns"]/S,
              "contaminated window")
        check(raw["cut_ns"]>=raw["span_ns"] and raw["process_write_bytes"]>=0,
              "invalid timing or IO")
        sync=[leg[s.LEG.index("sync_ns")] for event in raw["events"] for leg in event["legs"]]
        row.update(other_busy_s=background,process_write_bytes=raw["process_write_bytes"],fsync_p99_ms=prior.rank(sync,99)/1e6,
                   fsync_max_ms=max(sync)/1e6,backlog_at_cutoff=row["queue"][-1],
                   backlog_after_drain=0,guarded_pass=row["pass_window"] and row["count_over_750"]==0)
        check(row["late"]==row["backlog_at_cutoff"],"late/queue discrepancy")
    return bounds,rows,legs,slow,total,ids


def replay(root,digest,dest):
    mp=root/"manifest.json"
    check(b.digest(mp)==digest,"archive pin")
    m=json.loads(mp.read_bytes())
    check(m["status"]=="complete" and m["files"]==inventory(root),"altered or incomplete campaign")
    meta=json.loads((root/"registration.json").read_bytes())
    check(meta==registration(meta["cpu"]),"unregistered workload or harness")
    last=0
    seen=set()
    rows,legs,slow,totals=[],[],[],[]
    with configure(meta["cpu"]):
        for r,a in ORDER:
            folder=root/name(r,a)
            machine=json.loads((folder/"machine.json").read_bytes())
            check(not machine["reasons"] and machine["free_bytes"]>DISK and machine["cpu"]==meta["cpu"]
                  and invariant(machine)==m["machine"],"allocation drift")
            bounds,raw,detail,breach,total,ids=audit_one(folder,r,a,m["max_temp_mC"])
            check(bounds["start"]>last and not seen.intersection(ids),"overlap or reused history")
            last=bounds["finish"]
            seen.update(ids)
            rows+=raw
            legs+=detail
            slow+=breach
            totals.append(total)
    check(len({r["operators_digest"] for r in totals})==1,"operator change")
    dest.mkdir()
    for label,data in (("windows",rows),("legs",legs),("over750",slow),("histories",totals)):
        if data:
            save(dest/(label+".csv"),data)
    tables(dest,rows,totals,"JKL",True)


def invariant(machine):
    return b.pin({k:v for k,v in machine.items() if k!="free_bytes"})


def run(args,reg):
    installed(args.wheel)
    allocation=authorize(args.allocation,args.pin,args.cpu,args.monitor,reg)
    m=machine(args.disk,args.cpu,args.monitor,args.sensor)
    check(not m["reasons"] and args.out.parent.stat().st_dev==args.disk.stat().st_dev,
          "unavailable host, evidence or storage")
    check(b.pin(m["siblings"])==allocation["siblings_sha256"] and m["device"]==allocation["device"]
          and m["boot"]==allocation["boot"] and m["thermal_source"]==allocation["thermal_source"],
          "different reserved host or sensor")
    check(0<int(args.sensor.read_text())<allocation["max_temp_mC"],"thermal limit before dispatch")
    os.umask(0o077)
    args.out.mkdir()
    original=os.sched_getaffinity(0)
    status="interrupted"
    def stop(*_):
        raise InterruptedError("controller stopped")
    stop_handler=signal.signal(signal.SIGTERM,stop)
    try:
        s.write(args.out/"registration.json",reg)
        with configure(args.cpu):
            for r,a in ORDER:
                check(time.time()<allocation["end_s"],"booking expired")
                check(registration(args.cpu)==reg,"driver drift")
                current=machine(args.disk,args.cpu,args.monitor,args.sensor)
                check(not current["reasons"] and invariant(current)==invariant(m),"host drift")
                folder=args.out/name(r,a)
                folder.mkdir()
                s.write(folder/"machine.json",current)
                os.sched_setaffinity(0,{args.monitor})
                observe(args,folder,current,r,a,allocation)
                audit_one(folder,r,a,allocation["max_temp_mC"])
                os.sched_setaffinity(0,original)
                check(time.time()<allocation["end_s"],"booking expired during audit")
        status="complete"
    finally:
        signal.signal(signal.SIGTERM,stop_handler)
        os.sched_setaffinity(0,original)
        s.write(args.out/"manifest.json",dict(status=status,allocation=args.pin,machine=invariant(m),
                max_temp_mC=allocation["max_temp_mC"],files=inventory(args.out)))
        print("Manifest SHA-256",b.digest(args.out/"manifest.json"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    for action in ("inspect","run"):
        cmd=sub.add_parser(action)
        cmd.add_argument("disk",type=Path)
        cmd.add_argument("wheel",type=Path)
        cmd.add_argument("--cpu",type=int,required=True)
        cmd.add_argument("--monitor",type=int,required=True)
        cmd.add_argument("--sensor",type=Path,required=action=="run")
        if action=="run":
            cmd.add_argument("allocation",type=Path)
            cmd.add_argument("pin")
            cmd.add_argument("out",type=Path)
    cmd=sub.add_parser("replay")
    cmd.add_argument("out",type=Path)
    cmd.add_argument("pin")
    cmd.add_argument("tables",type=Path)
    args=parser.parse_args()
    if args.action=="replay":
        replay(args.out,args.pin,args.tables)
        return
    reg=registration(args.cpu)
    if args.action=="inspect":
        installed(args.wheel)
        m=machine(args.disk,args.cpu,args.monitor,args.sensor)
        print(json.dumps(dict(host=m,siblings_sha256=b.pin(m["siblings"]),registration=b.pin(reg),
                              dispatch=False,order=reg["order"]),sort_keys=True))
    else:
        run(args,reg)


if __name__=="__main__":
    main()
