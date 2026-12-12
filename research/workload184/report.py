"""Regenerate W1 descriptive diagnostics from the public traces, no RPC."""
from math import ceil
from statistics import median
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from plan import SEEDS, NS, schedule
from repro import require

ROOT=Path(__file__).resolve().parent/"evidence"


def summary(values):
    vals=sorted(values)
    return dict(n=len(vals),minimum=vals[0],median=median(vals),p95=vals[ceil(.95*len(vals))-1],
                p99=vals[ceil(.99*len(vals))-1],maximum=vals[-1])


def cohort(runs, meters, probe=False):
    require([r["seed"] for r in runs]==list(SEEDS),"seed order")
    for run in runs:
        expected=schedule(run["seed"])[:34 if probe else 36]
        for row,want in zip(run["rows"],expected,strict=True):
            require({k:row[k] for k in want}==want and row["due_ns"]<=row["sent_ns"]<row["final_ns"],
                    "nonmatching workload")
    rows=[r for run in runs for r in run["rows"] if r["kind"]!="warmup"]
    by_kind={}
    for kind in ("local","hot","burst","payments","paid","refund"):
        group=[r for r in rows if r["kind"]==kind or
               (kind=="payments" and r["kind"] in ("local","hot","burst"))]
        if not group:
            continue
        lats=[(r["final_ns"]-r["due_ns"])/NS for r in group]
        submitted=[(r["final_ns"]-r["sent_ns"])/NS for r in group]
        chain=[(r["final_ns"]-r["sent_ns"]-r.get("offchain_ns",0))/NS for r in group]
        by_kind[kind]=dict(offer_s=summary(lats),submission_s=summary(submitted),ex_work_s=summary(chain),
                           late=sum(t>256 for t in lats),rejected=0,unresolved=0,
                           offchain_wall_ns=[r["offchain_ns"] for r in group if r.get("offchain_ns")],
                           final_after_last_offer=sum(r["final_ns"]>(26 if probe else 48)*NS for r in group))
    # Snapshot immediately before the arrivals at each specified boundary.
    outstanding={t:[sum(r["due_ns"]<t*NS<r["final_ns"] for r in run["rows"]) for run in runs]
                 for t in (2,14,26,34,48)}
    total={key:sum(m[key] for m in meters) for key in ("cpu_s","loopback_tx_bytes","disk_delta_bytes","wall_ns")}
    total["peak_rss_bytes"]=max(m["peak_rss_bytes"] for m in meters)
    total["paid_count"]=sum(r["kind"]!="refund" for r in rows)
    total["paid_per_cpu_hour"]=3600*total["paid_count"]/total["cpu_s"]
    total["paid_per_elapsed_s_including_drain"]=NS*total["paid_count"]/total["wall_ns"]
    if "cold_replay" in meters[0]:
        cold=sum(m["cold_replay"]["cpu_s"] for m in meters)
        total["plus_replay_cpu_s"]=total["cpu_s"]+cold
        total["paid_per_cpu_hour_plus_replay"]=3600*total["paid_count"]/(total["cpu_s"]+cold)
        total["cold_wall_s"]=summary([m["cold_replay"]["wall_ns"]/NS for m in meters])
    return dict(resources=total,per_window=meters,latency=by_kind,outstanding=outstanding,
                measurements=[dict(seed=r["seed"],payment_p99_s=summary([(e["final_ns"]-e["due_ns"])/NS
                               for e in r["rows"][2:34]])["p99"],paid_offer_s=None if probe else
                               (r["rows"][-2]["final_ns"]-r["rows"][-2]["due_ns"])/NS) for r in runs])


def report():
    with ZipFile(ROOT/"ethereum.zip") as z:
        data=json.loads(z.read("eth.json"))
        result={"ethereum":cohort(data["runs"],[data["resources"]])}
    for name in ("baseline","candidate","pairs"):
        probe=name=="pairs"
        runs,meters=[],[]
        for seed in SEEDS:
            sub=seed if probe else name+"-"+seed
            path=ROOT/("pairs" if probe else "sov")/(sub+".zip")
            with ZipFile(path) as z:
                runs.append(json.loads(z.read(sub+"/receipt.json")))
                meters.append(json.loads(z.read(sub+"/resources.json")))
        result[name]=cohort(runs,meters,probe)
    effects={}
    for field in ("cpu_s","loopback_tx_bytes","wall_ns","peak_rss_bytes","disk_delta_bytes"):
        ab=[(a[field],b[field]) for a,b in zip(result["baseline"]["per_window"],result["candidate"]["per_window"],strict=True)]
        effects[field]=dict(reduction_pct=summary([100*(1-b/a) for a,b in ab]),
                            pooled_pct=100*(1-sum(b for a,b in ab)/sum(a for a,b in ab)))
    result["paired_effects"]=effects
    return result


if __name__=="__main__":
    print(json.dumps(report(),indent=2,sort_keys=True))
