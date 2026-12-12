"""Recompute the three public TEST archives with the Python standard library alone."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

SEC = 10**9
SOURCE = "be0d82829617378a32eb5496b6dc9049e2f68318"
SEPARATE = "fa2a7f77ba872d48eefc4c1e9c2d015fa163cc94"
WHEEL = "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9"
LIB = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"
PROGRAM = "cb9c12b804cc7f229fea8e0cd51bd5183c6250a668c47abd49d2a64ca6471b6d"
MATRIX = [(50,1.25),(25,1.75),(75,1.125),(50,1.5),(25,2.0),(75,1.25),(75,1.375)]
LAYOUTS = ["2x96","3x64","4x48"]


def check(cond, message):
    if not cond:
        raise ValueError(message)


def pin(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def near(raw, value):
    check(abs(float(raw)-value) <= 0.0000006, f"incorrect table value {raw} vs {value}")


def rank(items, p):
    return sorted(items)[(len(items)*p-1)//100]


def read_zip(path, digest):
    check(len(digest)==64 and pin(path.read_bytes())==digest, "external digest")
    with ZipFile(path) as z:
        check(len(z.namelist())==len(set(z.namelist())) and not z.testzip(),"ZIP integrity")
        data={key:z.read(key) for key in z.namelist()}
    expected="".join(f"{pin(value)}  {key}\n" for key,value in sorted(data.items()) if key!="SHA256SUMS")
    check(data["SHA256SUMS"]==expected.encode(),"manifest")
    return data


def verify_counts(x,n,settled):
    check(x==dict(domains=n,supply=120000,spendable=120000,in_transit=0,application_escrow=0,
                  entitlements=dict(pending=0,claimed=0,cancelled=0,refunded=n,settled=settled)),"custody")


def reconstruct(w,n,cell,tables,heights):
    cross,rate=MATRIX[cell]
    q=200 if cross==50 else 400
    span=(8*q*SEC+int(rate*8)-1)//int(rate*8)
    check(w["span_ns"]==span and len(w["events"])==q and w["cell"]==cell,"trace length")
    left=raw=event_cpu=0
    kinds=[]
    lat=defaultdict(list)
    delivered=Counter()
    totals=Counter()
    queues=[0,0,0,0]
    labels=("local","reserve","claim","close")
    routed=defaultdict(list)
    for j,e in enumerate(w["events"]):
        d,b,end,cpu,sched,inv=e["clock"]
        check(d==8*j*SEC//int(rate*8) and max(d,left)<=b<end<=w["elapsed_ns"],"arrival")
        check(0<cpu<=end-b+2000000 and sched>=0 and inv>=0,"clock")
        event_cpu+=cpu
        left=end
        legs=e["legs"]
        check(len(legs)==len(e["final"]) and len(legs) in (1,3),"wrong number of legs")
        origin=legs[0][0]
        check(origin in range(n),"origin")
        kind="local" if len(legs)==1 else "cross"
        kinds.append(kind)
        routed[kind].append(origin)
        targets=[origin] if kind=="local" else [origin,(origin+1)%n,origin]
        check([x[0] for x in legs]==targets and sum(e["final"])<=end-b,"claim route")
        if end<=span:
            delivered[kind]+=1
        lat[kind].append(end-d)
        lat["wait"].append(b-d)
        lat["all"].append(end-d)
        lat["sched"].append(sched)
        lat["block"].extend(e["final"])
        for i in range(4):
            queues[i]+=int(d<((i+1)*span)//4<end)
        for k,(leg,dt) in enumerate(zip(legs,e["final"],strict=True)):
            slot,height,finality,compute,wait,sign,verify,load,publish,sync,relay,relay_cpu,rq,read,proof,resolve,size=leg
            heights[slot]+=1
            check(height==heights[slot],"height skipped")
            check(0<finality<=dt and 0<sign+verify<=dt and 0<proof+read<=relay and
                  0<sync<=dt and 0<load<=dt and 0<publish<=dt and size>0,"stage clocks")
            raw+=size
            label=labels[0 if kind=="local" else k+1]
            for key,value in (("sign",sign),("verify",verify),("load",load),("sync",sync),
                              ("relay",relay),("proof",proof),("finality",dt),("resolve",resolve)):
                totals[key]+=value
                totals[label+"_"+key]+=value
    check(len(lat["cross"])==q*cross//100 and min(len(lat[k]) for k in ("local","cross"))>=100,
          "wrong route population")
    for seq in routed.values():
        check(all((x+1)%n==y for x,y in zip(seq,seq[1:])),"source order")
    check(w["cpu_ns"]>=event_cpu and w["wire"]==raw and w["cpu_ns"]==
          sum(w[k] for k in ("steady_cpu_ns","drain_cpu_ns","reconcile_cpu_ns")),"resource accounting")
    check(0<=w["cut_ns"]-span and w["cut_ns"]<=w["elapsed_ns"],"cutoff measurement")
    failures=[]
    if queues[-1]>1:
        failures.append("queue")
    if queues[-1]>queues[1]>0:
        failures.append("growth")
    if w["cpu_ns"]>span:
        failures.append("CPU")
    if rank(lat["block"],99)>750000000:
        failures.append("block")
    if rank(lat["cross"],99)>2*SEC:
        failures.append("cross")
    check(w["verdict"]==dict(queue=queues,reasons=failures,block_max=max(lat["block"]),
                             cross_max=max(lat["cross"])),"rule mismatch")
    ontime=delivered.total()
    check(tables["pass_window"]==str(not failures) and json.loads(tables["queue"])==queues,"window")
    for field,expected in dict(ontime=ontime,late=q-ontime,local=delivered["local"],cross=delivered["cross"],
                               rate=ontime*SEC/span,proof_bytes=raw,disk_bytes=w["disk"],rss_kib=w["rss"],
                               drain=w["drain_cpu_ns"]/SEC,warm=w["warm_cpu_ns"]/SEC,
                               steady=w["steady_cpu_ns"]/SEC,charged=w["cpu_ns"]/SEC,
                               reconcile=w["reconcile_cpu_ns"]/SEC,drain_s=max(0,left-span)/SEC,
                               count_over_750=sum(t>750000000 for t in lat["block"])).items():
        near(tables[field],expected)
    if ontime:
        near(tables["per_paid"],w["steady_cpu_ns"]/SEC/ontime)
        near(tables["charged_per_paid"],w["cpu_ns"]/SEC/ontime)
    for key,values in lat.items():
        for p in (95,99,100):
            near(tables[key+str(p)],rank(values,p)/10**6)
    return kinds,totals


def verify(paths, pins):
    rows=[]
    campaigns=[]
    seen=set()
    patterns={}
    run_source=None
    for rep,(path,digest) in enumerate(zip(paths,pins,strict=True)):
        data=read_zip(path,digest)
        machine=json.loads(data["machine.json"])
        if run_source is None:
            run_source=machine["source"]
        check(machine["repeat"]==rep and machine["source"]==run_source in (SOURCE,SEPARATE),
              "wrong host or source")
        if run_source==SEPARATE:
            hosts=machine["hosts"]
            check(len(hosts)==3 and all(h["source"]==SEPARATE and h["repeat"]==rep and h["arm"]==idx
                  and (idx-rep)%3 in h["cpus"] and h["run"]=="49001982460" for idx,h in enumerate(hosts)),
                  "isolated host inventory")
        else:
            check(set(range(3))<=set(machine["cpus"]),"missing pinned CPUs")
        win=list(csv.DictReader(data["windows.csv"].decode().splitlines()))
        total=list(csv.DictReader(data["totals.csv"].decode().splitlines()))
        check(len(win)==21 and len(total)==3,"incomplete repeat")
        for arm,label in enumerate(LAYOUTS):
            n,m=map(int,label.split("x"))
            seed="GHI"[rep]
            prefix=seed+"-"+str(n)+"/"
            packet={k[len(prefix):]:v for k,v in data.items() if k.startswith(prefix)}
            check(set(packet)=={"plan.json","opening.json","receipt.json",*(f"w{i}.json" for i in range(7))},
                  "unexpected packet")
            p,o,r=[json.loads(packet[x+".json"]) for x in ("plan","opening","receipt")]
            check(r["evidence"]==pin(encode({k:pin(v) for k,v in packet.items() if k!="receipt.json"})),
                  "unbound evidence")
            check(not p["smoke"] and not r["qualification"] and not r["operators"] and not r["live_credit"]
                  and p["profile"]==dict(pools=n,members=m,epochs=160,founders=4,first_draw=5,committee=5)
                  and p["wheel"]==WHEEL and p["provider"]==LIB and p["address_mib"]==1536
                  and p["seed"]=="sustained192-v1-"+seed and p["core"]==(arm-rep)%3
                  and p["code"]["sustained_192.py"]==PROGRAM,"wrong experimental arm")
            check(o["isolated"]["in_transit"]==20*n and o["isolated"]["entitlements"]["pending"]==2*n
                  and len(o["duties"])==n and o["duplicates"]==[
                      ["domain_claim","domain_cancel","domain_settle","domain_refund"]]*n,"isolation")
            for ix,d in enumerate(o["duties"]):
                check(d["slot"]==ix and d["members"]==d["performed"]==m and d["duties"]==1578 and
                      d["end"]-d["start"]==315 and d["vote_digest"] not in seen,"duties")
                seen.add(d["vote_digest"])
            verify_counts(o["opened"],n,n)
            ids=[c["chain_id"] for c in r["checkpoints"]]
            check(len(set(ids))==n and seen.isdisjoint(ids),"chain reuse")
            seen.update(ids)
            heights=[2*m+321]*n
            settled=n
            ontime=charged=0
            for cell,(cross,rate) in enumerate(MATRIX):
                row,=[w for w in win if w["layout"]==label and int(w["cell"])==cell and w["seed"]==seed]
                check(int(row["core"])==p["core"] and int(row["cross_pct"])==cross and
                      float(row["offer_s"])==rate,"treatment")
                w=json.loads(packet[f"w{cell}.json"])
                settled+=12*cross//100
                verify_counts(w["opened"],n,settled)
                # Warmup starts from a public rotation offset. Derive the slot without the harness.
                start=int(pin(encode([p["seed"],cross//25,int(8*rate),"warm"]))[:12],16)%n
                for idx in range(12*cross//100):
                    heights[(start+idx)%n]+=2
                    heights[(start+idx+1)%n]+=1
                for idx in range(12-12*cross//100):
                    heights[(start+idx)%n]+=1
                pattern,stages=reconstruct(w,n,cell,row,heights)
                check(patterns.setdefault((seed,cell),pattern)==pattern,"nonmatching trace")
                settled+=pattern.count("cross")
                verify_counts(w["totals"],n,settled)
                check([c["height"] for c in w["checkpoints"]]==heights and
                      [c["chain_id"] for c in w["checkpoints"]]==ids,"wrong checkpoint")
                charged+=w["cpu_ns"]
                ontime+=int(row["ontime"])
                row.update({k+"_wall_s":v/SEC for k,v in stages.items()})
                rows.append(row)
            verify_counts(r["terminal"],n,settled)
            check(r["terminal"]==r["recovered"]["totals"] and r["checkpoints"]==r["recovered"]["checkpoints"]
                  and r["blocks"]==sum(heights)+n,"replay drift")
            check(all(x["height"]==c["height"]==h+1 and x["tip"]==c["tip"]
                      for x,c,h in zip(r["exits"],r["checkpoints"],heights,strict=True)),"retirement")
            t,=[w for w in total if w["layout"]==label and w["seed"]==seed]
            for field,value in dict(ontime=ontime,late=2400-ontime,charged=charged/SEC,full=r["cpu_ns"]/SEC,
                                   recovery=r["recovery_ns"]/SEC,setup=o["setup_cpu_ns"]/SEC,
                                   proof=r["proof_bytes"],history=r["disk_bytes"],cold_cpu=r["recovery_cpu_ns"]/SEC,
                                   rss=r["rss"],cold_rss=r["recovered"]["rss_kib"]).items():
                near(t[field],value)
            campaigns.append(t)
    check(len(rows)==63 and len(campaigns)==9 and len(patterns)==21,"missing repeat")
    return rows,campaigns


def field(items,key):
    return [float(r[key]) for r in items]


def passes(windows):
    return len(windows)==3 and all(x["pass_window"]=="True" for x in windows)


def robust_better(a,b):
    """Require paired agreement, even allowing worst-case CPU between cutoff and the timer sample."""
    if not passes(a) or not passes(b):
        return False
    for early,other in zip(sorted(a,key=lambda w:w["seed"]),sorted(b,key=lambda w:w["seed"]),strict=True):
        check((early["seed"],early["cell"])==(other["seed"],other["cell"]),"unpaired results")
        if (int(early["ontime"])<int(other["ontime"]) or
                float(early["charged_per_paid"])>=float(other["charged_per_paid"])-0.000002):
            return False
        other_lower=(float(other["steady"])-float(other["cut_lag_ms"])/1000)/int(other["ontime"])
        if float(early["per_paid"])>=other_lower-0.000002:
            return False
    return True


def tabulate(rows):
    groups=defaultdict(list)
    for w in rows:
        groups[w["layout"],int(w["cell"])].append(w)
    result=[]
    for cross in (25,50,75):
        valid={layout:True for layout in LAYOUTS}
        no_spike=valid.copy()
        for i,(share,rate) in enumerate(MATRIX):
            if share!=cross:
                continue
            buckets={label:sorted(groups[label,i],key=lambda w:w["seed"]) for label in LAYOUTS}
            for label,items in buckets.items():
                check([x["seed"] for x in items]==list("GHI"),"trace count")
                valid[label]&=passes(items)
                no_spike[label]&=max(field(items,"block100"))<=750
            for label,items in buckets.items():
                votes=all(robust_better(items,other) for alt,other in buckets.items() if label!=alt)
                row=dict(cross=cross,offer=rate,layout=label,passed=sum(x["pass_window"]=="True" for x in items),
                         contiguous=valid[label],common=all(valid.values()),max_guard=no_spike[label],
                         paired_lead=votes and no_spike[label] and all(valid.values()),
                         flags_GHI=" / ".join(x["flags"] for x in items),
                         pending_GHI=" / ".join(x["late"] for x in items))
                for key in ("ontime","rate","per_paid","charged_per_paid","block95","block99","block100",
                            "cross95","cross99","cross100","local95","local99","all95","all99","wait99",
                            "late","drain_s","steady","drain","reconcile","runq_frac","cut_lag_ms",
                            "proof_bytes","disk_bytes","rss_kib","steal","charged"):
                    vals=field(items,key)
                    for suffix,fn in (("_med",median),("_min",min),("_max",max)):
                        row[key+suffix]=fn(vals)
                result.append(row)
    return result


def export(rows,dest):
    with dest.open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base",type=Path,help="Directory with G.zip, H.zip, I.zip and SHA256SUMS")
    cli.add_argument("dest",type=Path,help="New directory for the recomputed comparisons")
    args=cli.parse_args()
    manifest=(args.base/"SHA256SUMS").read_text().splitlines()
    pins={line[66:]:line[:64] for line in manifest}
    paths=[args.base/(k+".zip") for k in "GHI"]
    rows,history=verify(paths,[pins[p.name] for p in paths])
    steps=tabulate(rows)
    args.dest.mkdir()
    for name,records in (("windows",rows),("histories",history),("steps",steps)):
        export(records,args.dest/(name+".csv"))
    print("Verified",len(history),"histories,",len(rows),"windows,",sum(int(r["ontime"]) for r in rows),
          "on time,",sum(int(r["late"]) for r in rows),"late")
    for r in steps:
        print(r["cross"],r["offer"],r["layout"],r["passed"],r["contiguous"],
              r["rate_med"],r["per_paid_med"],r["charged_per_paid_med"],r["pending_GHI"],r["paired_lead"])


if __name__=="__main__":
    main()
