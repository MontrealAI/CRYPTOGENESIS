"""Paired descriptive analysis. Archived data never earn new comparison credit."""
import argparse
import csv
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from statistics import median

LAYOUTS = ("2x96", "3x64", "4x48")
CELLS = ((50,1.25),(25,1.75),(75,1.125),(50,1.50),(25,2.0),(75,1.25),(75,1.375))
HOURS = (1,8,24,168)
PINS = {"windows":"9f100df600616909f2bf0276ec6c22fe50b4e801d772fb6907717b6f6c4ead0d",
        "histories":"32cf5afbe36241051a4568f40b793bb1d888c8eab3351beb177e156b8b5eaf0b"}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def save(path, rows):
    with path.open("x",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def guarded(w):
    return (str(w["pass_window"])=="True" and int(w["count_over_750"])==0
            and float(w["block100"])<=750 and float(w["cross99"])<=2000
            and float(w["charged"]) <= float(w["span_s"])
            and int(w["late"])<=1)


def terms(w, h):
    n = int(w["ontime"])
    check(n>0, "zero timely payments")
    rate = n/float(w["span_s"])
    steady = float(w["steady"])/n
    return dict(n=n,rate=rate,steady=steady,low=max(0,steady-float(w["cut_lag_ms"])/1000/n),
                charged=float(w["charged"])/n,setup=float(h["setup"])/rate,
                replay=float(h["cold_cpu"])/rate)


def saving(a,b):
    return 100*(1-b/a)


def material(a,b):
    # B must beat even A's lower bound. Never turn a late payment into a saving.
    return b["n"]>=a["n"] and b["steady"]<=0.95*a["low"] and b["charged"]<=0.95*a["charged"]


def cost(x,hours,cold=False):
    return x["charged"]+(x["setup"]+cold*x["replay"])/(hours*3600)


def compare(windows,histories,seeds,eligible):
    check(seeds==("JKL" if eligible else "GHI"),"wrong campaign")
    check(len(windows)==63 and len(histories)==9,"incomplete comparison")
    w = {(r["layout"],r["seed"],int(r["cell"])):r for r in windows}
    hist = {(r["layout"],r["seed"]):r for r in histories}
    check(len(w)==63 and len(hist)==9,"duplicate row")
    active,summary,pairs,deltas = {},[],[],[]
    for layout in LAYOUTS:
        running=defaultdict(lambda:True)
        for i,(cross,load) in enumerate(CELLS):
            rows=[w[layout,s,i] for s in seeds]
            for row in rows:
                n=200 if cross==50 else 400
                check((int(row["cross_pct"]),float(row["offer_s"]))==(cross,load) and
                      int(row["offered"])==n==int(row["ontime"])+int(row["late"])
                      and abs(float(row["span_s"])-n/load)<1e-6,"wrong offer or duration")
            passed=sum(map(guarded,rows))
            running[cross] &= passed==3
            active[layout,i]=running[cross]
            summary.append(dict(layout=layout,cross_pct=cross,offers_s=load,guarded_passes=passed,
                                continuous=running[cross],timely_s_median=median(float(x["rate"]) for x in rows),
                                late=sum(int(x["late"]) for x in rows),
                                max_block_ms=max(float(x["block100"]) for x in rows)))
    for i,(cross,load) in enumerate(CELLS):
        for left,right in combinations(LAYOUTS,2):
            common=active[left,i] and active[right,i]
            key=dict(cross_pct=cross,offers_s=load,A=left,B=right,common_continuous=common)
            gains,savings,votes=[],[],[]
            for seed in seeds:
                x,y=(w[l,seed,i] for l in (left,right))
                row=dict(key,seed=seed,A_timely=int(x["ontime"]),B_timely=int(y["ontime"]),
                         A_late=int(x["late"]),B_late=int(y["late"]),A_guard=guarded(x),B_guard=guarded(y))
                metrics=dict.fromkeys(["steady_saving_pct","charged_saving_pct","switch_hours","lower_after_switch"]+
                                 [f"save_{h}h{tail}_pct" for h in HOURS for tail in ("","_one_replay")],"")
                if common:
                    a,b=(terms(w[l,seed,i],hist[l,seed]) for l in (left,right))
                    metrics["steady_saving_pct"]=saving(a["steady"],b["steady"])
                    metrics["charged_saving_pct"]=saving(a["charged"],b["charged"])
                    gains.append(metrics["steady_saving_pct"])
                    savings.append(metrics["charged_saving_pct"])
                    votes.append(right if material(a,b) else left if material(b,a) else "")
                    dc=a["charged"]-b["charged"]
                    diff=b["setup"]-a["setup"]
                    if dc and diff/dc>0:
                        metrics["switch_hours"]=diff/dc/3600
                        metrics["lower_after_switch"]=right if dc>0 else left
                    for h in HOURS:
                        for replay in (False,True):
                            suffix="_one_replay" if replay else ""
                            metrics[f"save_{h}h{suffix}_pct"]=saving(cost(a,h,replay),cost(b,h,replay))
                pairs.append(dict(row,**metrics))
            verdict="historical only" if not eligible else "ineligible"
            if common and eligible:
                verdict=votes[0] if len(set(votes))==1 and votes[0] else "inconclusive"
            rec=dict(key,preference=verdict)
            for name,seq in (("steady",gains),("charged",savings)):
                for desc,fn in (("min",min),("median",median),("max",max)):
                    rec[f"{name}_{desc}_pct"]=fn(seq) if seq else ""
            deltas.append(rec)
    return summary,pairs,deltas


def tables(folder,windows,histories,seeds,eligible):
    for name,rows in zip(("steps","pairs","ranges"),compare(windows,histories,seeds,eligible),strict=True):
        save(folder/(name+".csv"),rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    records=[]
    for name,pin in PINS.items():
        raw=(a.archive/(name+".csv")).read_bytes()
        check(sha256(raw).hexdigest()==pin,"prior table digest")
        records.append(list(csv.DictReader(raw.decode().splitlines())))
    a.output.mkdir()
    tables(a.output,*records,"GHI",False)
