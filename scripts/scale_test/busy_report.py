"""Validate redacted TEST measurements and derive the #184 busy-screen tables."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
import argparse
import re
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import busy_plan as P
from busy_plan import S, SPAN, b, require
from pool_report import archive, csv_bytes, read, count, digest

CODE = {
    "busy_192.py":"f4c42250002e47c3c934ac3a1d3e7fa36b89aa8badc0aad95e0c074dc2a812d1",
    "busy_plan.py":"552a6c8755d86c87ebf26d8d70fa55711d74bd8a403af7bc81d45f0c156ae8ca",
    "pool_bench.py":"c7e0403725ad0169a99258ac38ed06478424d786189e9b6293d5ce7a53e1dd2a",
}
DENIALS = ["domain_claim","domain_cancel","domain_settle","domain_refund"]


def valid_id(value):
    require(type(value) is str and re.fullmatch("[a-f0-9]{96}:[a-f0-9]{96}",value), "invalid public identity")
    return value


def check_plan(p,n,m):
    cores = p["cores"]
    require((n,m) in P.CASES and n*m==192 and len(cores)==len(set(cores))==2
            and sorted(cores)==cores and all(type(k) is int and k>=0 for k in cores), "not a declared case")
    expected=dict(base=P.BASE,wheel=b.WHEEL,provider=b.PROVIDER,scope="offline TEST",
                  shape=vars(b.Screen(n,m,160)),seeds=P.SEEDS,steps=P.STEPS,span_ns=SPAN,
                  limits=P.LIMITS,cores=cores,measured_core=cores[0],supply=P.TOTAL,smoke=False,code=CODE)
    require(b.encode(expected)==b.encode(p), "substituted plan, workload, build or scope")


def check_supply(actual,n,settled,isolated=False):
    transit=20*n if isolated else 0
    expected=dict(domains=n,supply=P.TOTAL,spendable=P.TOTAL-transit,in_transit=transit,application_escrow=0,
                  entitlements=dict(pending=2*n if isolated else 0,claimed=0,cancelled=0,
                                    settled=settled,refunded=0 if isolated else n))
    require(b.encode(actual)==b.encode(expected),"TEST custody or settlement count drift")


def validate_opening(o,n,m):
    require(len(o["duties"])==n and o["duplicates"]==[DENIALS]*n, "unverified duplicates or duties")
    check_supply(o["isolated"],n,0,True)
    check_supply(o["opened"],n,n)
    seen=set()
    for slot,d in enumerate(o["duties"]):
        require(d["slot"]==slot and d["members"]==d["performed"]==m and 0<count(d["included"])<=m
                and d["duties"]==1578 and d["start"]==2*m+2 and d["end"]==2*m+317,
                "wrong governance or rotation coverage")
        valid_id(d["tip"])
        seen.update([digest(d["draw"]),digest(d["vote_digest"])])
    require(len(seen)==2*n, "reused duty/rotation evidence")
    for field in ("setup_cpu_ns","setup_wall_ns","opening_bytes"):
        count(o[field])


def check_heights(checkpoints, heights, known):
    require(len(checkpoints)==len(heights), "missing checkpoint")
    ids = []
    for chk,h in zip(checkpoints,heights,strict=True):
        ids.append(valid_id(chk["chain_id"]))
        valid_id(chk["tip"])
        valid_id(chk["state_root"])
        require(count(chk["height"])==h, "missing certified block")
    require(len(set(ids))==len(heights) and (known is None or known==ids), "reused or changed chain")
    return ids


def arrival_blocks(heights,stream):
    crosses=0
    for kind,slot in stream:
        heights[slot]+=1
        if kind=="cross":
            heights[slot]+=1
            heights[(slot+1)%len(heights)]+=1
            crosses+=1
    return crosses


def metric(w,n,m):
    """Recompute latency, queues and class-specific goodput, including every late job's CPU."""
    mix,volume,seed=w["mix"],count(w["volume"]),w["seed"]
    jobs=P.offers(n,mix,volume,seed)
    require(len(w["events"])==volume,"truncated trace")
    cpu=count(w["cpu_ns"])
    wall=count(w["wall_ns"])
    require(wall>=SPAN and cpu<=wall+10**7,"invalid time budget")
    cost=Counter()
    closed=Counter()
    late=Counter()
    tails=defaultdict(list)
    backlog=[0]*4
    raw=last=0
    for j,(e,(kind,slot)) in enumerate(zip(w["events"],jobs,strict=True)):
        due=j*SPAN//volume
        begin,end=count(e["begin"],0),count(e["end"])
        require(e["due"]==due and e["kind"]==kind and e["source"]==slot
                and max(due,last)<=begin<end<=wall, "changed arrival or impossible timeline")
        final=[count(t) for t in e["finality"]]
        require(len(final)==(1 if kind=="local" else 3) and sum(final)<=end-begin,
                "missing finality or false closure")
        cost[kind]+=count(e["cpu_ns"])
        raw+=count(e["relay_bytes"])
        for k in range(4):
            backlog[k]+=int(due < (k+1)*SPAN//4 < end)
        tails["finality"].extend(final)
        tails[kind].append(end-due)
        tails["settlement"].append(end-due)
        tails["wait"].append(begin-due)
        (closed if end<=SPAN else late)[kind]+=1
        last=end
    require(cost.total()<=cpu and backlog[-1]==late.total(), "unaccounted CPU or backlog")
    checked=P.score(w)
    require(b.encode({k:w[k] for k in checked})==b.encode(checked), "substituted threshold verdict")
    result=dict(layout=f"{n}x{m}",mix=mix,seed=seed,offered_s=volume/16,passed=checked["ok"],
                failed_limits="+".join(checked["reasons"]),offered=volume,closed=closed.total(),
                closed_s=closed.total()/16,closed_local=closed["local"],closed_cross=closed["cross"],
                late=late.total(),late_local=late["local"],late_cross=late["cross"],
                backlog_4=backlog[0],backlog_8=backlog[1],backlog_12=backlog[2],backlog_16=backlog[3],
                backlog_s=late.total()/16,drain_s=max(0,last-SPAN)/S,cpu_s=cpu/S,core_demand=cpu/SPAN,
                service_per_cpu_h=closed.total()*3600*S/cpu,local_per_cpu_h=closed["local"]*3600*S/cpu,
                cross_per_cpu_h=closed["cross"]*3600*S/cpu,local_cpu_s=cost["local"]/S,cross_cpu_s=cost["cross"]/S,
                event_cpu_fraction=cost.total()/sum(e["end"]-e["begin"] for e in w["events"]),
                measured_proof_bytes=raw,proof_bytes_per_drained=raw/volume,wan_bytes=None,
                disk_growth_bytes=count(w["proof_growth"]),peak_rss_kib=count(w["peak_rss_kib"]),
                live_credit=0)
    for key in ("finality","cross","local","settlement","wait"):
        for q in (95,99):
            result[f"{key}_p{q}_ms"]=P.quantile(tails[key],q)/10**6
    return result


def check_sequence(rows):
    """Re-derive the complete matched ladder, including the declared adaptive tails."""
    expected=list(P.tasks())
    for mix in P.MIX:
        sample=[w for w in rows if w["mix"]==mix]
        def passed(count_):
            items=[w for w in sample if w["volume"]==count_]
            return len(items)==3 and all(P.score(w)["ok"] for w in items)
        if not passed(16):
            for v in (12,8):
                expected.extend((mix,v,seed) for seed in P.SEEDS)
                if passed(v):
                    break
        v=max(P.STEPS[P.MIX.index(mix)])
        while v<64 and passed(v):
            v+=8
            expected.extend((mix,v,seed) for seed in P.SEEDS)
    require(expected==[(w["mix"],w["volume"],w["seed"]) for w in rows], "missed step, changed order or seed")


def audit(n,m,files):
    p=read(files["plan.json"])
    check_plan(p,n,m)
    o=read(files["opening.json"])
    validate_opening(o,n,m)
    r=read(files["receipt.json"])
    require(r["qualification"] is False and r["live_credit"]==r["operators"]==0, "live promotion")
    require(45<=count(r["windows"])<=90, "wrong repeat count")
    require(r["evidence_sha256"]==b.pin({k:sha256(raw).hexdigest() for k,raw in files.items()
                                         if k!="receipt.json"}), "unbound receipt")
    data=[read(files[f"w{i:03}.json"]) for i in range(1,r["windows"]+1)]
    out=[]
    heights=[2*m+321]*n  # last rotation at 2m+317 and four lifecycle actions
    settled=n
    ids=None
    for w in data:
        row=metric(w,n,m)
        out.append(row)
        for v in (4,w["volume"]):
            settled+=arrival_blocks(heights,P.offers(n,w["mix"],v,w["seed"]))
        check_supply(w["totals"],n,settled)
        ids=check_heights(w["checkpoints"],heights,ids)
    check_sequence(data)
    cold=r["recovered"]
    check_supply(r["terminal"],n,settled)
    check_supply(cold["totals"],n,settled)
    check_heights(cold["checkpoints"],[h+1 for h in heights],ids)
    for slot,(exit_,chk) in enumerate(zip(r["exits"],cold["checkpoints"],strict=True)):
        require(exit_["role"] in b.Screen(n,m,160).roles(slot) and exit_["height"]==chk["height"]
                and exit_["tip"]==chk["tip"], "wrong exit or recovery checkpoint")
    pins=[digest(cold["digest"]),digest(r["genesis_sha256"]),digest(r["order_sha256"])]
    require(len(set(pins))==3 and r["blocks"]==sum(heights)+n, "invalid public history")
    require(sum(w["cpu_ns"] for w in data)+o["setup_cpu_ns"]+count(cold["cpu_ns"])<count(r["cpu_ns"])
            and sum(w["wall_ns"] for w in data)+o["setup_wall_ns"]+count(r["recovery_ns"])<count(r["wall_ns"])
            and sum(x["measured_proof_bytes"] for x in out)<count(r["relay_bytes"])
            and o["opening_bytes"]+sum(w["proof_growth"] for w in data)<count(r["disk_bytes"])
            and max(x["peak_rss_kib"] for x in out)<=count(r["peak_rss_kib"]), "stage resource drift")
    totals=dict(layout=f"{n}x{m}",windows=len(data),duties=n*1578,performers=n*m,
                certificate_signers=sum(d["included"] for d in o["duties"]),
                paid=sum(x["closed"] for x in out),late=sum(x["late"] for x in out),
                warmup=4*len(data),blocks=r["blocks"],cpu_s=r["cpu_ns"]/S,wall_s=r["wall_ns"]/S,
                setup_cpu_s=o["setup_cpu_ns"]/S,recovery_s=r["recovery_ns"]/S,cold_cpu_s=cold["cpu_ns"]/S,
                timed_cpu_s=sum(x["cpu_s"] for x in out),campaign_per_cpu_h=sum(x["closed"] for x in out)*3600*S/r["cpu_ns"],
                process_peak_kib=r["peak_rss_kib"],cold_peak_kib=count(cold["rss_kib"]),
                history_bytes=r["disk_bytes"],workload_growth_bytes=r["disk_bytes"]-o["opening_bytes"],
                proof_bytes=r["relay_bytes"],receipt_sha256=b.pin(r),live_credit=0)
    return out,totals,ids


def grouped(rows):
    groups=defaultdict(list)
    for row in rows:
        groups[row["layout"],row["mix"],row["offered_s"]].append(row)
    for (layout,mix,rate),items in sorted(groups.items()):
        require(sorted(x["seed"] for x in items)==P.SEEDS,"not a matched triple")
        row=dict(layout=layout,mix=mix,offered_s=rate,passed=sum(x["passed"] for x in items),
                 late=sum(x["late"] for x in items),limits=" | ".join(x["failed_limits"] or "pass" for x in items))
        for name in ("closed_s","service_per_cpu_h","cpu_s","finality_p95_ms","finality_p99_ms","cross_p95_ms",
                     "cross_p99_ms","backlog_16","drain_s","proof_bytes_per_drained","disk_growth_bytes","event_cpu_fraction"):
            values=[x[name] for x in items]
            for label,fn in (("median",median),("min",min),("max",max)):
                row[name+"_"+label]=fn(values)
        yield row


def frontier(groups):
    for n,m in P.CASES:
        for mix in P.MIX:
            label=f"{n}x{m}"
            select=[g for g in groups if g["layout"]==label and g["mix"]==mix]
            last=fail=None
            for g in sorted(select,key=lambda item:item["offered_s"]):
                if g["passed"]!=3:
                    fail=g
                    break
                last=g
            yield dict(layout=label,mix=mix,max_passing_offer_s=last["offered_s"] if last else None,
                       median_closed_s=last["closed_s_median"] if last else None,
                       median_service_per_cpu_h=last["service_per_cpu_h_median"] if last else None,
                       next_fail_s=fail["offered_s"] if fail else None,
                       failure_by_seed=fail["limits"] if fail else "ceiling unresolved",live_credit=0)


def bundle(fetch):
    files,rows,totals,seen = {},[],[],set()
    for n,m in P.CASES:
        prefix=f"{n}x{m}/"
        packet={k:fetch(prefix+k) for k in ("plan.json","opening.json","receipt.json")}
        size=count(read(packet["receipt.json"])["windows"])
        require(size<=90,"unexpected receipt length")
        for i in range(1,size+1):
            k=f"w{i:03}.json"
            packet[k]=fetch(prefix+k)
        windows,cost,ids=audit(n,m,packet)
        require(not seen.intersection(ids), "reused identity across layouts")
        seen.update(ids)
        rows.extend(windows)
        totals.append(cost)
        files.update({prefix+k:v for k,v in packet.items()})
    group=list(grouped(rows))
    for name,table in (("windows",rows),("steps",group),("frontier",list(frontier(group))),("campaigns",totals)):
        files[name+".csv"]=csv_bytes(table)
    files["SHA256SUMS"]="".join(f"{sha256(v).hexdigest()}  {k}\n" for k,v in sorted(files.items())).encode()
    return files


def check(path,pin):
    require(b.digest(path)==digest(pin),"wrong external archive digest")
    with ZipFile(path) as z:
        files=bundle(z.read)
        require(sorted(z.namelist())==sorted(files) and all(z.read(k)==v for k,v in files.items()),
                "substituted report or duplicate archive name")
        return files


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    opt=cli.add_mutually_exclusive_group(required=True)
    opt.add_argument("--write",type=Path)
    opt.add_argument("--sha256")
    args=cli.parse_args()
    if args.write:
        data=bundle(lambda k:(args.source/k).read_bytes())
        with args.write.open("xb") as fh:
            fh.write(archive(data))
        print("offline ZIP SHA256",b.digest(args.write))
    else:
        data=check(args.source,args.sha256)
    print(data["frontier.csv"].decode())
