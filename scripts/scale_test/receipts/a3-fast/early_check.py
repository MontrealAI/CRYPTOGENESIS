"""Separate CPU set for a speculative seal experiment. Never pool the timings."""
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
base=runpy.run_path(str(HERE/"compare.py"))
need,pin,root=base["need"],base["pin"],base["ROOT"]


def verify(folder):
    def read(name):
        return json.loads((folder/(name+".json")).read_bytes())
    data={m:read("early-"+m) for m in ("negative","isolated","competing")}
    data["share"]=read("share")
    ref=read("refusals")
    need(data["share"]["placement"]==dict(allowed=[4,5,6,7],temporary_reader_affinity=[6,7],
         source=pin(root/"recovery_share.py"),restored=3))
    for mode,row in data.items():
        trial=row["experimental"]
        w=trial["work"]
        need(trial["mode"]==("competing" if mode=="share" else mode) and trial["source"]==pin(root/"early_seal.py")
             and trial["inputs"]==pin(root/"concurrent_restart.py") and row["dispatch"] is False
             and row["qualification_credit"] is False and row["inventory"]==base["GAP"]["inventory"]
             and w["width"]==2 and w["started"]==w["consumed"]+w["unused"]
             and w["consumed"]>0 and w["helper_cpu_ns"]>0)
        if mode=="negative":
            need(row["result"]==ref["result"] and len(set(row["result"]["both_refused"]))==24)
        else:
            result=row["result"]
            need(row["native"]==ref["native"] and row["mode"]=="candidate" and row["experiment"]=="gap"
                 and row["affinity"]==result["affinity"]==[4,5,6,7] and row["provider"]==base["GAP"]["provider_sha256"]
                 and row["sources"]=={s:pin(root/s) for s in base["SOURCE"]}
                 and result["metrics"]==base["GAP"]["metrics"] and result["discovery"]==base["GAP"]["discovery"]
                 and (mode in ("competing","share"))==("load" in row)
                 and ("placement" in row)==(mode=="share") and w["consumed"]==4491 and w["unused"]==0)
            for field in ("source_sha256","inventory","run","role","unavailable","indexed",
                          "opening_status","checkpoint","damaged_page_replaced","engine_files_verified","python",
                          "opening_calls","verification_calls","provider_sha256","wallet_calls","decision"):
                need(result[field]==base["GAP"][field])
            need(result["dispatch"] is False and result["qualification_credit"] is False
                 and result["private_journal_checked"] is False and
                 result["within_30s"] is (result["recovery"]["wall_ns"]<=30_000_000_000))
            for key in ("wall_ns","process_cpu_ns"):
                times=[result[k][key] for k in ("opening","first","second_including_wait")]
                need(all(base["positive"](n) for n in times) and sum(times)==result["recovery"][key])
    cores={}
    for name in ("competing","share"):
        readers=data[name]["load"]
        need(readers["script"]==pin(root/"fast_load.py") and readers["hz"]>0 and len(readers["readers"])==3
             and all(r["cpu_ticks"]>0 and r["sha256"]==base["AUDIT"] and r["total_verifications"]==28410
                     for r in readers["readers"]))
        cores[name]=round(sum(r["cpu_ticks"] for r in readers["readers"])*1e9/readers["hz"]
                          /data[name]["result"]["recovery"]["wall_ns"],4)
    return dict(scope="experimental public probe on CPUs 4-7 only",qualification_credit=False,
                dispatch=False,hosted="HOLD",refusals=24,competing_cores=cores,
                timings={m:dict(**data[m]["result"]["recovery"],within_30s=data[m]["result"]["within_30s"],
                                **data[m]["experimental"]["work"]) for m in ("isolated","competing","share")})


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)>1 else HERE),indent=2,sort_keys=True))
