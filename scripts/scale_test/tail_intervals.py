"""Actual interval unions, with thread CPU kept independent of elapsed wall time."""
import gzip,json,sys
from pathlib import Path
from collections import defaultdict,Counter
from math import ceil


def spans(seq):
    end=elapsed=0
    for start,stop in sorted(seq):
        elapsed += max(0,stop-max(end,start))
        end = max(end,stop)
    return elapsed


def read_arm(root):
    rows={(r["slot"],r["height"]):r for f in root.glob("tick-*.json") for lane,p in json.loads(f.read_bytes()) for r in lane}
    trace=json.loads(gzip.decompress((root/"events.json.gz").read_bytes()))
    assert len(trace)==len(rows)
    for slot,h,events in trace:
        row=rows.pop((slot,h))
        stats=defaultdict(list)
        by_thread=defaultdict(list)
        for tag,t,w,c,thread in events:
            start=t-row["running"]
            assert 0<=start and t+w<=row["verified"]
            stats[tag].append((start,start+w,c))
            if t+w<=row["seal"] and tag not in ("voters","barrier"):
                by_thread[thread].append((t,t+w))
        values={}
        for key,calls in stats.items():
            values[key]=dict(n=len(calls),cpu=sum(x[2] for x in calls),summed=sum(b-a for a,b,_ in calls),
                             union=spans([(a,b) for a,b,_ in calls]))
        first=min(x["ready"] for x in row["items"])
        points=[first,row["decision"],row["permit_request"],row["running"],row["sign_start"],
                row["envelope_end"],row["seal"]-row["block_ns"],row["seal"],row["proof_verified"],row["verified"]]
        keys=["dispatch","prepare","permit","to_sign","envelopes","to_block","block","to_proof","to_readback"]
        elapsed={k:b-a for k,a,b in zip(keys,points,points[1:])}
        assert min(elapsed.values())>=0 and sum(elapsed.values())==row["verified"]-first
        covered=spans([pair for calls in by_thread.values() for pair in calls])
        yield dict(slot=slot,height=h,phase=row["phase"],wave=row["wave"],width=len(row["jobs"]),
                   inclusive=row["seal"]-first,queue=row["running"]-first,
                   running_to_seal=row["seal"]-row["running"],runnable=row["producer_runnable_ns"],
                   intervals=elapsed,union=covered,
                   thread_overlap=sum(spans(calls) for calls in by_thread.values())-covered,
                   other=row["seal"]-row["running"]-covered,calls=values)
    assert not rows


def analyze(root):
    rows=list(read_arm(root))
    def avg(arr):
        return round(sum(arr)/len(rows)/1e6,4)
    keys=sorted(set.union(*(set(row["calls"]) for row in rows)))
    mean={k:dict(n=sum(r["calls"].get(k,{}).get("n",0) for r in rows),
                 **{field:avg([r["calls"].get(k,{}).get(field,0) for r in rows])
                    for field in ("union","cpu","summed")}) for k in keys}
    return dict(certificates=len(rows),over=sum(r["inclusive"]>750_000_000 for r in rows),
                max_ns=max(r["inclusive"] for r in rows),p95_ns=sorted(r["inclusive"] for r in rows)[ceil(len(rows)*.95)-1],
                mean_per_certificate_ms=mean,mean_thread_overlap_ms=avg([r["thread_overlap"] for r in rows]),
                mean_runnable_ms=avg([r["runnable"] for r in rows]))


if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1])),sort_keys=True,indent=2))
