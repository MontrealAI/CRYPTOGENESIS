"""Keyless readback for the isolated forked return adapter."""
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
base=runpy.run_path(str(HERE/"compare.py"))
root=base["ROOT"]
need=base["need"]


def check(row):
    need(row["sources"]=={s:base["pin"](root/s) for s in ("fast_fork.py","fast_worker.py",
         "first_join.py","fast_public.py","public_json.c","cold_gap.py","return_worker.py",
         "early_seal.py","concurrent_restart.py")})
    work=row["opening_work"]
    need(work["started"]==work["consumed"]==4491 and work["unused"]==0 and work["width"]==2
         and base["positive"](work["helper_cpu_ns"]) and row["qualification_credit"] is False
         and row["dispatch"] is False)
    result=row["result"]
    need(result["metrics"]==base["GAP"]["metrics"] and result["discovery"]==base["GAP"]["discovery"])
    base["check_gap"]([base["GAP"],json.loads((HERE/"fork.json").read_bytes())["result"],result])
    return dict(recovery=result["recovery"],within_30s=result["within_30s"],hosted="HOLD",
                qualification_credit=False,dispatch=False)


if __name__=="__main__":
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"return.json"
    print(json.dumps(check(json.loads(path.read_bytes())),sort_keys=True))
