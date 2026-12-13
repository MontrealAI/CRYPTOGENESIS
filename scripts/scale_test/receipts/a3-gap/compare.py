"""Compare three independent runs. The measurements never grant admission."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]/"cold_gap.py"


def require(ok):
    if not ok:
        raise ValueError("different recovery fixture or accounting")


def compare(rows):
    require(len(rows)==3)
    reference=rows[0]
    pin=sha256(SOURCE.read_bytes()).hexdigest()
    for row in rows:
        require(row["source_sha256"]==pin and row["role"]=="seat-117" and row["unavailable"]=="seat-158"
            and row["indexed"]==498 and row["checkpoint"]["height"]==500 and row["run"]==49030351092
            and row["decision"]=="HOLD" and row["qualification_credit"] is False and row["dispatch"] is False
            and row["wallet_calls"]==0 and row["private_journal_checked"] is False and row["engine_files_verified"]==922
            and row["verification_calls"]==15068 and row["opening_calls"]==15010
            and row["metrics"]["body_bytes"]>0 and row["metrics"]["cache_hits"]==0)
        for field in ("inventory","provider_sha256","opening_status","checkpoint","damaged_page_replaced","affinity","python"):
            require(row[field]==reference[field])
        for h in (499,500):
            require([h,"seat-158"] in row["discovery"] and any(n==h and key in ("seat-169","seat-208","seat-42")
                                                           for n,key in row["discovery"]))
        for field in ("wall_ns","process_cpu_ns"):
            times=[row[p][field] for p in ("opening","first","second_including_wait")]
            require(all(type(t) is int and t>0 for t in times) and sum(times)==row["recovery"][field])
        require((row["recovery"]["wall_ns"]<=30_000_000_000) is row["within_30s"])
    return dict(repeats=len(rows),within_30s=sum(x["within_30s"] for x in rows),
        median_wall_s=median(x["recovery"]["wall_ns"] for x in rows)/1e9,
        median_process_cpu_s=median(x["recovery"]["process_cpu_ns"] for x in rows)/1e9,
        median_open_s=median(x["opening"]["wall_ns"] for x in rows)/1e9,
        median_after_open_s=median(x["recovery"]["wall_ns"]-x["opening"]["wall_ns"] for x in rows)/1e9,
        total_open_percent=100*sum(x["opening"]["wall_ns"] for x in rows)/sum(x["recovery"]["wall_ns"] for x in rows),
        prefix_checks=reference["opening_calls"],terminal_checks=reference["verification_calls"],
        source_sha256=pin,decision="HOLD",qualification_credit=False)


if __name__=="__main__":
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    print(json.dumps(compare([json.loads((folder/f"{i}.json").read_bytes()) for i in range(1,4)]),
                     indent=2,sort_keys=True))
