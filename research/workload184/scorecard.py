"""C1 extension of the #184 pool scorecard. Evidence arithmetic, no launch authority."""
from collections import defaultdict
from hashlib import sha256
from math import isfinite
from pathlib import Path
from statistics import median
from zipfile import ZipFile
import argparse
import csv
import io
import json

JOINT = "64f7c97d56aa231268f1dc1f5e93fcb6f024c7c32c1b7dbea423796a2123f2b7"
SHAPES = (2, 3, 4)
COUNT = 2400
NS = 10**9
LEVELS = {"pay":{"base":1, "double":2}, "job":{"base":.1, "double":.2}}
REQUIRED = {"operator_independence","custody","distinct_witness","signed_readback","site_loss",
            "supply","exact_once","paid_exit","rotation","cold_restore","backup","dual_signatures",
            "replay","rejection_controls","matched_budget","link_loss","refund_control"}
COSTS = {"compute", "network", "storage", "standby", "relay", "proofs", "backup",
         "recovery", "witness", "labor", "energy", "capital"}
RESOURCES = {"cpu_s","peak_ram_bytes","disk_growth_bytes","network_bytes","relay_bytes",
             "backup_bytes","proof_cpu_s","recovery_cpu_s","recovery_s"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def quantity(n, minimum=0):
    return type(n) in (float, int) and isfinite(n) and n >= minimum


def checksum(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def offers(pools, work, level, repeat):
    check(pools in SHAPES and repeat in (1,2,3), "unknown shape or seed")
    seed = f"184-C1/{work}/{level}/{repeat}"
    period = int(NS/LEVELS[work][level])
    next_pool = {kind:int(checksum([seed,kind])[:8],16)%pools for kind in ("local","cross")}
    for i in range(COUNT):
        name = checksum([seed, i])
        flip = int(checksum([seed,i//2,"route"])[0],16)%2
        route = ("local","cross")[(i%2)^flip]
        src = next_pool[route]
        next_pool[route] = (src + 1)%pools
        yield dict(id=name, due_ns=i*period, route=route, src=src, dst=(src+(route=="cross"))%pools,
                   amount=1 if work=="pay" else 20)


def latency(values):
    check(len(values)==COUNT//2,"incomplete tail sample")
    s = sorted(values)
    # Central distribution-free interval for the population p99 under i.i.d.
    # order statistics X_(1181) to X_(1195). See SCORECARD.md for caveats.
    return dict(n=len(s),p95_ns=s[1139],p99_ns=s[1187],max_ns=s[-1],p99_interval_ns=[s[1180],s[1194]])


def score(pools, work, level, repeat, events):
    samples = defaultdict(list)
    ends = []
    blocks = []
    period = int(NS/LEVELS[work][level])
    for expected, event in zip(offers(pools,work,level,repeat),events,strict=True):
        check(all(event[k]==v for k,v in expected.items()),"different offer trace")
        due, sent, end = (event[key] for key in ("due_ns","submitted_ns","final_ns"))
        check(all(type(v) is int for v in (due,sent,end)) and due<=sent<end,"invalid timeline")
        check(event["verified"] is True and event["closures"]==1 and event["escrow"]==0,"incomplete closure")
        route = expected["route"]
        check(event["principal"]==expected["amount"] and event["recipient_verified"] is True,"wrong principal")
        if route=="cross":
            check(event["bound_remote_closure"] is True and event["proof_ready_ns"]<=end
                  and event["proof_ready_ns"]>=sent and 0<=event["partition_ns"]<=end-sent,"unbound route")
        if work=="job":
            check(event["job_steps"]==["fund","submit","review","accept","payout"]
                  and event["work_verified"] is True,"incomplete work")
            check(0<=event["offchain_ns"]<end-sent,"work time")
            samples[route+"_chain"].append(end-sent-event["offchain_ns"])
        b = event["block_ns"]
        check(len(b)>=(1 if work=="pay" else 5)+(2 if route=="cross" else 0)
              and all(type(v) is int and 0<v<=750_000_000 for v in b),"block tail or missing legs")
        blocks.extend(b)
        limit = 10*NS if work=="job" else (2*NS if route=="cross" else 750_000_000)
        check(end-due<=limit,"tail breach")
        samples[route].append(end-sent)
        samples[route+"_offer"].append(end-due)
        ends.append(end)
    span = period*COUNT
    backlog = [sum(i*period<t<end for i,end in enumerate(ends)) for t in [span*k//4 for k in range(1,5)]]
    check(max(backlog)==backlog[0] and sum(x*y for x,y in zip((-3,-1,1,3),backlog))<=0,"growing backlog")
    return dict(by_route={k:latency(v) for k,v in samples.items()}, backlog=backlog,
                timely=COUNT, closed_by_cutoff=COUNT-backlog[-1], closed_s=(COUNT-backlog[-1])*NS/span,
                block_p99_ns=sorted(blocks)[(len(blocks)*99+99)//100-1],
                drain_ns=max(0,max(ends)-span),target=NS/period)


def eligible(record, reviewed):
    """External review binds the full record. Never infer independence from identity count."""
    check(checksum(record) in reviewed,"no externally accepted record commitment")
    gates = record["gates"]
    check(all(gates.get(k) is True for k in REQUIRED),"unqualified operation")
    p = record["pools"]
    domains = record["operators"]
    check(len(domains)==p and len(set(domains))==p and record["witness"] not in domains,"operator overlap")
    check(record["active"]==192 and record["members"]*p==192,"wrong population")
    resources = record["resources"]
    check(all(quantity(resources[k], -10**30 if k=="disk_growth_bytes" else 0) for k in RESOURCES)
          and 0<resources["recovery_s"]<=30 and resources["cpu_s"]>0,"unqualified resources")
    return score(p,record["work"],record["level"],record["repeat"],record["events"])


def cost(record):
    """Non-overlapping line items, including explicit bundled or absorbed components."""
    lines = record["cost_CAD"]
    check(set(lines)==COSTS,"cost gap")
    out = dict(measured=0,estimated=0,low=0,high=0,incremental=0)
    for line in lines.values():
        basis = line["basis"]
        check(basis in ("measured","estimated") and line["source"].strip(),"unclassified cost")
        check(all(quantity(line[k]) for k in ("value","low","high","incremental")) and
              line["low"]<=line["value"]<=line["high"] and line["incremental"]==0,"invalid range or spend")
        out[basis]+=line["value"]
        for k in ("low","high","incremental"):
            out[k]+=line[k]
    check(out["low"]>0,"unsubstantiated free operation")
    return {k:v/COUNT for k,v in out.items()}


def ranking(records, reviewed):
    """Aggregate only exact matched triples with independent authority outside this arithmetic checker."""
    groups, errors = defaultdict(list), []
    base_runs = {}
    for r in records:
        try:
            result=eligible(r,reviewed)
            groups[r["work"],r["level"],r["pools"]].append((r,result))
        except (ValueError,KeyError,TypeError,IndexError) as e:
            errors.append([checksum(r),str(e)])
    report = {}
    for w in LEVELS:
        passed = set()
        for level in LEVELS[w]:
            rows = []
            for p in SHAPES:
                g = groups[w,level,p]
                if sorted(r["repeat"] for r,_ in g)!=[1,2,3] or (level=="double" and p not in passed):
                    continue
                if level=="base":
                    passed.add(p)
                    base_runs[w,p]=sorted(checksum(r) for r,_ in g)
                elif any(r.get("qualified_base")!=base_runs[w,p] for r,_ in g):
                    errors.append([f"{w}-{level}-{p}","missing baseline qualification binding"])
                    continue
                try:
                    rates=[cost(r) for r,_ in g]
                except (KeyError,TypeError,ValueError) as e:
                    errors.append([f"{w}-{level}-{p}",str(e)])
                    continue
                rows.append(dict(pools=p,min_cad=min(t["low"] for t in rates),
                                 max_cad=max(t["high"] for t in rates),unit_costs=rates,
                                 closed_s=[s["closed_s"] for _,s in g]))
            lowest=None
            if len(rows)>1:
                for a in rows:
                    if all(a is b or a["max_cad"]<b["min_cad"] for b in rows):
                        lowest=a["pools"]
            report[w,level]=dict(target=LEVELS[w][level],eligible_costs=rows,lowest_cost_pools=lowest)
    return {"stages":{f"{w}-{l}":v for (w,l),v in report.items()},"errors":errors}


def historical(path):
    check(sha256(path.read_bytes()).hexdigest()==JOINT,"wrong control")
    with ZipFile(path) as z:
        rows = list(csv.DictReader(io.StringIO(z.read("windows.csv").decode())))
    out = []
    for p in SHAPES:
        exact = [x for x in rows if int(x["population"])==192 and int(x["pools"])==p]
        control = [x for x in exact if x["workload"]=="mixed"]
        check(len(control)==3 and all(float(x["offered_s"])==1 and int(x["closed"])==8 and
                                     int(x["backlog"])==0 for x in control),"wrong historical control")
        def med(key,div=1):
            return median(float(x[key])/div for x in control)
        closed = {}
        for x in exact:
            closed[x["seed"]] = closed.get(x["seed"],0)+int(x["closed"])
        summary = dict(pools=p,members=192//p,observed_short_mixed_s=med("closed_s"),
                       service_cpu_s_per_on_time=med("cpu_s",8),relay_bytes_per_drained=med("relay_bytes_per_drained"),
                       whole_campaign_cpu_s=med("campaign_cpu_s"),cold_s=med("recovery_s"),
                       campaign_cpu_s_per_on_time=median(float(x["campaign_cpu_s"])/closed[x["seed"]] for x in control),
                       peak_rss_kib=med("peak_rss_kib"),workspace_bytes=med("workspace_bytes"),
                       sustained_payment_s=None,sustained_job_s=None,full_cad_per_payment=None,full_cad_per_job=None,
                       doubled_status="not eligible",independent=False,
                       mixed2_closed=[int(x["closed"]) for x in exact if x["workload"]=="sweep_2"])
        out.append(summary)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("joint_archive",type=Path)
    p.add_argument("--records",type=Path,help="JSON list of C1 independent observation records")
    p.add_argument("--reviewed",type=Path,help="independently authenticated JSON list of accepted record hashes")
    args=p.parse_args()
    if bool(args.records) != bool(args.reviewed):
        p.error("supply both records and independently authenticated hashes")
    records=json.loads(args.records.read_text()) if args.records else []
    reviewed=set(json.loads(args.reviewed.read_text())) if args.reviewed else set()
    print(json.dumps(dict(offline_history=historical(args.joint_archive),independent=ranking(records,reviewed),
          schedule_pins={f"{n}/{w}/{level}/{i}":checksum(list(offers(n,w,level,i)))
                         for n in SHAPES for w in LEVELS for level in LEVELS[w] for i in (1,2,3)}),
                     indent=2,sort_keys=True))
