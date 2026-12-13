"""Offline TEST receipt comparator. No signer, scheduler or admission authority."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PREVIOUS=HERE.parent/"a3-gap"
check_gap=runpy.run_path(str(PREVIOUS/"compare.py"))["compare"]
GAP=json.loads((PREVIOUS/"1.json").read_bytes())
SEALS=json.loads((HERE.parent/"a3-certified/all-seals.json").read_bytes())
AUDIT="d688a062ced5cb92e4f34822eead442d2f964429ad50643b4a919572a9153231"
ORDER=("duties-1-candidate","duties-2-reference","gap-1-reference","gap-2-candidate",
       "gap-3-candidate","gap-4-reference","duties-3-reference","duties-4-candidate",
       "duties-5-audit","load-candidate","load-reference")
SOURCE=("fast_measure.py","fast_public.py","public_json.c","cold_gap.py","audit_duties.py")


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def need(ok):
    if not ok:
        raise ValueError("unmatched public benchmark receipts")


def positive(v):
    return type(v) is int and v>0


def split(row):
    for name in ("wall_ns","process_cpu_ns"):
        need(positive(row[name]))


def load(folder):
    return {n:json.loads((folder/(n+".json")).read_bytes()) for n in (*ORDER,"refusals","fork")}


def verify(rows):
    need(set(rows)=={*ORDER,"refusals","fork"})
    fork=rows["fork"]
    need(fork["dispatch"] is False and fork["qualification_credit"] is False and
         fork["sources"]=={p:pin(ROOT/p) for p in ("fast_fork.py","fast_worker.py","first_join.py",
                                                 "fast_public.py","public_json.c","cold_gap.py")})
    check_gap([GAP,rows["gap-1-reference"]["result"],fork["result"]])
    ref=rows[ORDER[0]]
    need(len(bytes.fromhex(ref["native"]))==32)
    sources={s:pin(ROOT/s) for s in SOURCE}
    for name,v in rows.items():
        if name=="fork":
            continue
        need(v["inventory"]==SEALS["inventory"]==GAP["inventory"] and v["native"]==ref["native"]
             and v["dispatch"] is False and v["qualification_credit"] is False)
        result=v["result"]
        if name=="refusals":
            calls=result["both_refused"]
            need(v["source"]==pin(ROOT/"fast_refusals.py") and result["source_sha256"]==pin(ROOT/"restart_refusals.py")
                 and len(calls)==len(set(calls))==24 and result["height"]==1 and result["qualification_credit"] is False)
            for phase in ("prevotes","precommits","native_block"):
                for family in ("ml-dsa-65","slh-dsa-sha2-128f","family","quorum"):
                    need(sum(c.startswith(phase+"/") and c.endswith("/"+family) for c in calls)==
                         (1 if family in ("family","quorum") else 3))
            need(all(positive(v["checked"][key]) for key in ("clones","canonical","blocks")))
            continue
        kind=name.split("-")[0]
        mode=name.split("-")[-1]
        need(v["mode"]==mode and v["experiment"]==("gap" if kind=="load" else kind)
             and v["sources"]==sources and v["provider"]==GAP["provider_sha256"]
             and v["python"]==GAP["python"] and v["affinity"]==GAP["affinity"]
             and positive(v["peak_rss_kib"]) and ("load" in v)==(kind=="load"))
        split(v["build"])
        if mode=="reference":
            need(v["checked"] is None)
        elif mode=="audit":
            need(all(positive(v["checked"][key]) for key in ("clones","canonical","blocks")))
        else:
            need(v["checked"]==dict(clones=0,canonical=0,blocks=0))
        if kind=="duties":
            need(result["audit_sha256"]==AUDIT and result["checkpoint"]==SEALS["collected"]
                 and result["duty_heights"]==206 and result["duty_verifications"]==13356
                 and result["total_verifications"]==28410 and result["cache_hits"]==1644
                 and result["roles"]==dict(scheduled=250,performed=250,certificate_included=232)
                 and result["counts"]==dict(certificate_included_duties=822,performed_duties=1028,
                    scheduled_duties=1028,without_matching_application_duty=0))
            split(result["prefix"])
            split(result["duty"])
            need(0<result["duty_backend_cpu_ns"]<=result["duty"]["process_cpu_ns"])
        else:
            need(result["inventory"]==v["inventory"] and result["affinity"]==v["affinity"] and
                 result["metrics"]==GAP["metrics"] and result["discovery"]==GAP["discovery"])
            split(result["setup"])
            if kind=="load":
                load=v["load"]
                need(load["script"]==pin(ROOT/"fast_load.py") and positive(load["hz"])
                     and len(load["readers"])==3 and all(r["sha256"]==AUDIT and r["total_verifications"]==28410
                     and positive(r["cpu_ticks"]) for r in load["readers"]))
    # Reuse the original recovery comparator in pairs anchored to the historical receipt.
    for a,b in (("gap-1-reference","gap-2-candidate"),("gap-3-candidate","gap-4-reference"),
                ("load-reference","load-candidate")):
        check_gap([GAP,rows[a]["result"],rows[b]["result"]])


def compare(rows):
    verify(rows)
    def times(names,phase,metric):
        return [rows[n]["result"][phase][metric] for n in names]
    def pair(prefix,phase):
        group={}
        for metric in ("wall_ns","process_cpu_ns"):
            a,b=[times([n for n in ORDER if n.startswith(prefix+"-") and n.endswith("-"+mode)],phase,metric)
                 for mode in ("reference","candidate")]
            need(len(a)==len(b) and len(a)>0)
            group[metric]=dict(reference=a,candidate=b,
                reduction_pct=round(100*(sum(a)-sum(b))/sum(a),4),
                pairs_pct=[round(100*(x-y)/x,4) for x,y in zip(a,b)])
        return group
    duty=pair("duties","duty")
    cold=pair("gap","recovery")
    stress=pair("load","recovery")
    wall=duty["wall_ns"]
    load_cores={k:round(sum(r["cpu_ticks"] for r in rows[k]["load"]["readers"])*1e9
                        /rows[k]["load"]["hz"]/rows[k]["result"]["recovery"]["wall_ns"],4)
                for k in ("load-candidate","load-reference")}
    return dict(scope="signed public prefix only, isolated local TEST",inventory=SEALS["inventory"],
                audit_sha256=AUDIT,differential=rows["duties-5-audit"]["checked"],refusals=24,
                forked_worker=rows["fork"]["result"]["recovery"],
                duty=duty,opening=pair("gap","opening"),recovery=cold,loaded_recovery=stress,
                competing_cpu_cores=load_cores,
                each_pair_at_least_34_7_pct=all(1000*y<=653*x for x,y in zip(wall["reference"],wall["candidate"])),
                all_candidate_recoveries_within_30s=all(t<=30_000_000_000 for t in
                    cold["wall_ns"]["candidate"]+stress["wall_ns"]["candidate"]
                    +[rows["fork"]["result"]["recovery"]["wall_ns"]]),
                hosted_decision="HOLD",qualification_credit=False,dispatch=False)


if __name__=="__main__":
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    print(json.dumps(compare(load(path)),indent=2,sort_keys=True))
