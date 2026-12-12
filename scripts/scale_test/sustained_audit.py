"""Reconstruct sustained TEST tables and validate every matched fixture against its plan."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile
from math import ceil
import argparse
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sustained_192 as s
import busy_report as old
from sustained_192 import S, b, require
from pool_report import archive, csv_bytes, read


def pct(values,q):
    return sorted(values)[(len(values)*q-1)//100]/1e6


def check_window(n,w,rep,cell,heights):
    stream,span=s.trace(n,rep,cell)
    require(w["cell"]==cell and w["span_ns"]==span and len(w["events"])==len(stream),"truncated events")
    require(w["steady_cpu_ns"]+w["drain_cpu_ns"]+w["reconcile_cpu_ns"]==w["cpu_ns"] and
            0<=w["drain_cpu_ns"] and w["cpu_ns"]>0 and span<=w["elapsed_ns"],"unbound CPU")
    first=0
    queues=[0]*4
    times=defaultdict(list)
    legs=defaultdict(list)
    paid=Counter()
    late=Counter()
    raw=cpu=0
    over=[]
    for j,((kind,slot,due),e) in enumerate(zip(stream,w["events"],strict=True)):
        d,t,end,c,runq,inv=e["clock"]
        require(due==d and max(first,due)<=t<end<=w["elapsed_ns"] and c>0,"impossible arrival")
        require(sum(e["final"])<=end-t,"overlapping service")
        first=end
        cpu+=c
        (paid if end<=span else late)[kind]+=1
        for k in range(4):
            queues[k]+=int(d<(k+1)*span//4<end)
        times["wait"].append(t-due)
        times[kind].append(end-due)
        times["all"].append(end-due)
        times["sched"].append(runq)
        expected=[slot] if kind=="local" else [slot,(slot+1)%n,slot]
        for k,(target,final,item) in enumerate(zip(expected,e["final"],e["legs"],strict=True)):
            detail=dict(zip(s.LEG,item,strict=True))
            heights[target]+=1
            require((target,heights[target])==(item[0],item[1]),"leg order or height drift")
            require(0<detail["finality_ns"]<=final and detail["proof_verify_ns"]>0 and
                    detail["sync_ns"]>0 and detail["verify_ns"]>0 and detail["sign_ns"]>0,
                    "missing proof or signature timing")
            raw+=detail["bytes"]
            action="local" if kind=="local" else ["reserve","claim","close"][k]
            leg=dict(detail,outer_ns=final)
            legs[action].append(leg)
            times["block"].append(final)
            if final>750000000:
                over.append(dict(job=j,action=action,queue_ns=t-due,**leg))
    require(w["wire"]==raw and cpu<=w["cpu_ns"] and min(map(len,[times["local"],times["cross"]]))>=100,
            "resource count or route coverage")
    why=[]
    if queues[3]>1:
        why.append("queue")
    if queues[3]>queues[1]>0:
        why.append("growth")
    if w["cpu_ns"]>span:
        why.append("CPU")
    if pct(times["block"],99)>750:
        why.append("block")
    if pct(times["cross"],99)>2000:
        why.append("cross")
    require(w["verdict"]==dict(queue=queues,reasons=why,block_max=max(times["block"]),
                              cross_max=max(times["cross"])),"wrong verdict")
    key=dict(seed=s.SEEDS[rep][-1],layout=f"{n}x{192//n}",cell=cell,
             cross_pct=25*s.CELLS[cell][0],offer_s=s.CELLS[cell][1]/8)
    row=dict(**key,core=s.position(rep,n-2),span_s=span/S,offered=len(stream),
             ontime=paid.total(),local=paid["local"],cross=paid["cross"],late=late.total(),
             late_local=late["local"],late_cross=late["cross"],rate=paid.total()*S/span,
             queue=queues,drain_s=max(first-span,0)/S,steady=w["steady_cpu_ns"]/S,
             drain=w["drain_cpu_ns"]/S,reconcile=w["reconcile_cpu_ns"]/S,
             warm=w["warm_cpu_ns"]/S,charged=w["cpu_ns"]/S,cut_lag_ms=(w["cut_ns"]-span)/1e6,
             per_paid=w["steady_cpu_ns"]/S/paid.total() if paid.total() else None,
             charged_per_paid=w["cpu_ns"]/S/paid.total() if paid.total() else None,
             proof_bytes=raw,disk_bytes=w["disk"],rss_kib=w["rss"],
             sched_s=w["runq_ns"]/S,steal=w["ticks"][7]/max(1,sum(w["ticks"])),
             runq_frac=w["runq_ns"]/w["elapsed_ns"],flags=why,pass_window=not why,
             count_over_750=len(over))
    for name,values in times.items():
        for q in (95,99,100):
            row[name+str(q)]=pct(values,q)
    stage=[]
    for action,items in sorted(legs.items()):
        metrics=dict(**key,action=action,count=len(items))
        for field in s.LEG[2:-1]+["outer_ns"]:
            values=[e[field] for e in items]
            for q in (50,95,99,100):
                metrics[field[:-3]+str(q)]=pct(values,q)
        stage.append(metrics)
    return row,stage,[dict(**key,**e) for e in over]


def audit(packet,rep,arm):
    p=read(packet["plan.json"])
    require(p==s.declaration(rep,arm),"wrong plan or program")
    n,m=s.CASES[arm]
    o=read(packet["opening.json"])
    old.validate_opening(o,n,m)
    r=read(packet["receipt.json"])
    require(r["evidence"]==b.pin({k:sha256(v).hexdigest() for k,v in packet.items() if k!="receipt.json"}),
            "unbound evidence")
    rows,stage,over=[],[],[]
    heights=[2*m+321]*n
    ids=None
    settled=n
    for i in range(7):
        w=read(packet[f"w{i}.json"])
        warm,_=s.trace(n,rep,i,True)
        settled+=old.arrival_blocks(heights,[(k,z) for k,z,_ in warm])
        old.check_supply(w["opened"],n,settled)
        item,legs,slow=check_window(n,w,rep,i,heights)
        settled+=item["cross"]+item["late_cross"]
        old.check_supply(w["totals"],n,settled)
        ids=old.check_heights(w["checkpoints"],heights,ids)
        rows.append(item)
        stage.extend(legs)
        over.extend(slow)
    old.check_supply(r["terminal"],n,settled)
    old.check_heights(r["checkpoints"],[v+1 for v in heights],ids)
    fresh=r["recovered"]
    require(fresh["totals"]==r["terminal"] and fresh["checkpoints"]==r["checkpoints"] and
            r["blocks"]==sum(heights)+n and not (r["qualification"] or r["operators"] or r["live_credit"]),
            "incomplete recovery or unauthorized credit")
    for slot,(exit_,chk) in enumerate(zip(r["exits"],r["checkpoints"],strict=True)):
        require(exit_["role"] in b.Screen(n,m,160).roles(slot) and exit_["height"]==chk["height"]
                and exit_["tip"]==chk["tip"],"wrong retirement")
    total=dict(seed=s.SEEDS[rep][-1],layout=rows[0]["layout"],core=p["core"],
               duties=1578*n,performers=192,included=sum(d["included"] for d in o["duties"]),
               blocks=r["blocks"],settled_links=settled,setup=o["setup_cpu_ns"]/S,
               setup_wall=o["setup_wall_ns"]/S,full=r["cpu_ns"]/S,wall=r["wall_ns"]/S,
               recovery=r["recovery_ns"]/S,cold_cpu=r["recovery_cpu_ns"]/S,
               history=r["disk_bytes"],proof=r["proof_bytes"],rss=r["rss"],cold_rss=fresh["rss_kib"],
               receipt=b.pin(r),history_digest=fresh["digest"])
    for k in ("warm","steady","drain","reconcile","charged","ontime","late","offered"):
        total[k]=sum(w[k] for w in rows)
    require(total["full"]>=total["setup"]+total["charged"]+total["cold_cpu"]+total["warm"]
            and total["offered"]==2400 and total["ontime"]+total["late"]==2400,
            "unaccounted campaign cost")
    return rows,stage,over,total,ids


def report(data,rep,verbose=True):
    files=dict(data)
    rows,stage,over,totals=[],[],[],[]
    ids=set()
    for arm in range(3):
        folder=s.SEEDS[rep][-1]+"-"+str(2+arm)+"/"
        pack={k[len(folder):]:v for k,v in data.items() if k.startswith(folder)}
        a,d,f,t,chains=audit(pack,rep,arm)
        require(not ids.intersection(chains),"chain reuse")
        ids.update(chains)
        rows+=a
        stage+=d
        over+=f
        totals.append(t)
    for name,table in (("windows",rows),("legs",stage),("over750",over),("totals",totals)):
        if table:
            files[name+".csv"]=csv_bytes(table)
        if verbose:
            for row in table:
                if name=="legs":
                    row={k:v for k,v in row.items() if k.endswith("99") or k in ("layout","seed","action","cell")}
                if name!="over750":
                    print("S192_"+name,b.encode(row).decode())
    if verbose:
        for event in sorted(over,key=lambda e:e["outer_ns"],reverse=True)[:12]:
            print("S192_slow",b.encode(event).decode())
    files["SHA256SUMS"]="".join(f"{sha256(v).hexdigest()}  {k}\n" for k,v in sorted(files.items())).encode()
    return files


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",type=Path)
    group.add_argument("--sha256")
    args=cli.parse_args()
    if args.write:
        data={p.relative_to(args.source).as_posix():p.read_bytes() for p in args.source.rglob("*.json")}
    else:
        require(b.digest(args.source)==args.sha256,"archive digest mismatch")
        with ZipFile(args.source) as z:
            require(len(z.namelist())==len(set(z.namelist())),"duplicate archive entries")
            saved={name:z.read(name) for name in z.namelist()}
        data={k:v for k,v in saved.items() if k.endswith(".json")}
    machine=read(data["machine.json"])
    print("S192_machine",b.encode(machine).decode())
    out=report(data,machine["repeat"])
    if args.write:
        with args.write.open("xb") as f:
            f.write(archive(out))
        print("S192_sha256",b.digest(args.write))
    else:
        require(saved==out,"changed archive or derived tables")
        print("S192_verified",args.sha256)


if __name__=="__main__":
    main()
