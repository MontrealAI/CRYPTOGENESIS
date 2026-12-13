"""Reconcile the original hosted 250 timings. No signer, network, runner or new credit.

Use python3 -IB service_floor.py /path/to/verified/public on the a3 export.
Clock sensitivities fix the original machine, input, setup and export reserve.
Intervals to first observer verification include all earlier work and peer waits.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

INDEX = "022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(root):
    raw = (root/"inventory.json").read_bytes()
    need(sha256(raw).hexdigest()==INDEX, "changed inventory")
    index = json.loads(raw)
    def get(name):
        path = root/name
        with path.open("rb") as f:
            data = f.read()
        length, digest = index[name]
        need(len(data)==length and sha256(data).hexdigest()==digest, "changed "+name)
        return data
    native = "stage-250/native/"
    plan = json.loads(get("host.json"))
    host, stage, limits = plan["host"], plan["stage"], plan["limits"]
    need(host["run"]==49030351092 and (stage["first"],stage["last"],stage["terminal"])==(501,816,819), "wrong stage")
    need(not json.loads(get("stage-250/failure.json"))["gate_pass"], "unexpected result")
    clocks = json.loads(get(native + "duty-coverage.json"))
    need(clocks["end_height"]==706 and clocks["start_after_height"]==500, "wrong observed height")
    recovery = json.loads(get(native + "cold-proof-recovery.json"))
    need(recovery["checkpoint"]["height"]==500 and recovery["corrupt_proof_refused"]
         and recovery["refetched_seals"]==2,"cold fault evidence")
    verify = list(map(json.loads,get(native+"verified-finality.jsonl").splitlines()))
    data = {}
    for h,(line,v) in enumerate(zip(get(native+"local-runtime-samples.jsonl").splitlines(),verify,strict=True),1):
        r = json.loads(line)
        need(h==r["height"]==v["height"] and r["tip"]==v["tip"], "different observation")
        elapsed, first = r["submission_to_retention_ms"], v["verified_ms"]
        need(0<=first<=elapsed, "clock order")
        data[h] = (elapsed, first, r["observed_at_ms"])
    need(len(data)==706 and len(clocks["common_synchronized"])==250, "incomplete readback")
    return calculate(data, host, clocks, limits, recovery)


def calculate(data, host, clocks, limits, recovery):
    # h497 and h498 overlap. Difference of UTC report timestamps is a
    # resolution-limited estimate of the elapsed gap, not another stopwatch.
    start, end = clocks["start_utc_ms"], clocks["end_utc_ms"]
    need(host["stop_at"]==host["job_started_at"]+359*60-host["route"]["producer_reserve_s"], "clock basis")
    available = host["stop_at"]*1000-start
    observed = end-start
    count, target = 206,316
    cap = available/target
    mean = observed/count
    post = {}
    for op,h in (("entropy",501),("rotation",502)):
        rows = [data[i] for i in range(h,707,2)]
        total = sum(x[0] for x in rows)
        verified = sum(x[1] for x in rows)
        post[op] = dict(n=len(rows), submission_to_retention_ms=total,
                        through_first_verified_ms=verified,after_first_verified_ms=total-verified)
    first = sum(r["through_first_verified_ms"] for r in post.values())
    after = sum(r["after_first_verified_ms"] for r in post.values())
    a,b = data[497], data[498]
    capms = limits["max_offer_to_retention_ms"]
    after_handoff = b[2]-a[2]
    payment_limit_at_handoff = capms-(b[0]-after_handoff)
    return dict(run=49030351092, decision="HOLD", dispatch=False, independent_credit=False,
                first_miss=min(h for h,v in data.items() if v[0]>capms),
                overlap_ms=dict(estimated_payment_start_offset=a[0]+after_handoff-b[0],
                                estimated_payment_budget_at_h497_retention=payment_limit_at_handoff,
                                observed_report_gap=after_handoff,
                                offer_to_first_verification=b[1], post_verification=b[0]-b[1],
                                payment_over_limit=b[0]-capms,
                                over_limit_even_if_both_post_verification_intervals_free=b[1]-capms-(a[0]-a[1])),
                recovery_over_limit_ms=recovery["recovery_ms"]-limits["max_cold_proof_recovery_ms"],
                duties=dict(source_pairs=103, observed_heights=count, required_heights=target,
                            observed_ms=observed,through_first_verified_ms=first,
                            post_verification_ms=after, other_wall_ms=observed-first-after,
                            available_ms_before_terminal=available, breakdown=post,
                            mean_first_verified_ms=round(first/count,3),
                            maximum_mean_duty_ms_before_terminal=round(cap,3),
                            minimum_through_verification_cut_pct_if_all_other_duty_time_free=round(100*(1-cap/(first/count)),3),
                            minimum_through_verification_cut_pct_if_other_duty_times_fixed=round(100*((mean-cap)/(first/count)),3),
                            duty_only_shortfall_ms_at_original_means=round(target*mean-available),
                            projected_shortfall_ms_if_all_other_duty_time_free=round(target*first/count-available)))


if __name__ == "__main__":
    print(json.dumps(read(Path(sys.argv[1])), sort_keys=True, indent=2))
