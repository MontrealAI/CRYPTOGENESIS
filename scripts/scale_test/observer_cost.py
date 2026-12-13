"""Compare public packing in isolation and test the enrollment-only hypothesis."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from measure_observer_pairs import PIN, PINS, require, digest
from combined_readback import BASE_MS, BASE_HEIGHTS, CUT_PER_100000


def account(public, result):
    require(digest(public/"inventory.json") == PIN, "wrong inventory")
    index = json.loads((public/"inventory.json").read_bytes())

    def read(name):
        path = "stage-250/native/"+name
        raw = (public/path).read_bytes()
        require([len(raw),sha256(raw).hexdigest()] == index[path], "wrong original sample")
        return raw

    require(result["inventory"] == PIN and result["groups"] == list(PINS)
            and result["qualification_credit"] is False and result["dispatch"] is False,
            "wrong measurement")
    require(set(result["source"]) == {"observer_pairs.py","measure_observer_pairs.py","fast_public.py","public_json.c"}
            and all(digest(HERE/f)==pin for f,pin in result["source"].items()),"changed measurement code")
    known = set()
    remaining = {}
    times = {}
    roster = {f"seat-{i}" for i in range(250)}
    for h,line in enumerate(read("local-runtime-samples.jsonl").splitlines(),1):
        r = json.loads(line)
        require(r["height"] == h and (h < 501 or set(r["runtimes"])==roster), "runtime gap")
        known.update(k for k,v in r["runtimes"].items() if v["active"] is True)
        require(known <= roster,"unknown role")
        remaining[h] = len(roster-known)
        times[h] = r["observed_at_ms"]
    full = min(k for k,v in remaining.items() if not v)
    clock = json.loads(read("duty-coverage.json"))
    start, end = clock["start_utc_ms"], clock["end_utc_ms"]
    require(501 < full < h == 706 and times[h]<=end and end-start == BASE_MS and h-500 == BASE_HEIGHTS, "unbound time origin")
    require([r["height"] for r in result["rows"]] == list(range(497,707)), "wrong measurement range")
    effects = {}
    for r in result["rows"]:
        height = r["height"]
        for page in r["pages"]:
            require(index[f"stage-250/native/seals/{height:08d}/parts/{page}.bin"][1]==page, "page drift")
        samples = r["samples"]
        require("".join(x for x,_,_ in samples) == ("ABBA" if height%2 else "BAAB")
                and all(type(t) is int and t>0 for _,a,b in samples for t in (a,b)), "bad pair")
        effects[height] = [[sum(s[i] for s in samples if s[0]==arm) for arm in "AB"] for i in (1,2)]

    def pair(first, last, dimension):
        vals = [effects[i][dimension] for i in range(first,last+1)]
        a,b = map(sum,zip(*vals))
        return dict(A_ns=a, B_ns=b, observations_each=len(vals)*2, reduced_heights=sum(y<x for x,y in vals),
                    reduction_pct=round((a-b)*100/a,4))

    # Sensitivity only. Substitute per-height local CPU deltas at the
    # observed counts of not-yet-selected roles. Not a hosted forecast.
    sensitivity = sum(remaining[k]*(effects[k][0][0]-effects[k][0][1]) for k in range(501,h+1))/2e9
    limit = BASE_MS*316*(100000-CUT_PER_100000)//(BASE_HEIGHTS*100000)
    tail = times[h]-times[full]
    return dict(after_last_sample_ms=end-times[h], first_all_ever_active=full, pre_membership_role_heights=sum(remaining[k] for k in range(501,h+1)),
                weighted_local_delta_cpu_s=round(sensitivity,6), post_coverage_ms=tail,
                post_coverage_heights=h-full, full_duty_limit_ms=limit,
                post_coverage_mean_ms=round(tail/(h-full),3),
                post_coverage_projection_ms=round(tail*(816-full)/(h-full)),
                original_pre_coverage_ms=times[full]-start,
                packing={f"{a}_{b}":dict(cpu=pair(a,b,0),wall=pair(a,b,1))
                         for a,b in ((497,500),(501,706),(501,full-1),(full,h))},
                dispatch=False,qualification_credit=False)


if __name__ == "__main__":
    print(json.dumps(account(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes())),indent=2,sort_keys=True))
