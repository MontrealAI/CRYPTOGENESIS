"""Read only the authenticated incomplete 250 a3 profile. Never grants duty credit."""
from collections import Counter
from bisect import bisect_right
import gzip
import json
from math import ceil
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from subset_check import bind, duty, reg, RuntimeRows, INDEX
from ladder_index import digest

AUDIT = "d688a062ced5cb92e4f34822eead442d2f964429ad50643b4a919572a9153231"
NEXT = "de94165bb0ea34f5a19985b9c72709826348f2896a30d1927112a74e3e30661c"


def stats(seq):
    ordered = sorted(seq)
    return dict(n=len(seq),mean=round(sum(seq)/len(seq),3),maximum=max(seq),
                **{f"p{p}":ordered[ceil(len(seq)*p/100)-1] for p in (50,95,99)})


def inspect(root,audit_path,next_path):
    native,plan = bind(root)
    assert digest(audit_path)==AUDIT and digest(next_path)==NEXT
    audit,more = duty.read(audit_path),duty.read(next_path)
    assert audit["checkpoint"]["height"]==more["prefix"]==706 and audit["checkpoint"]["tip"]==more["parent"]
    assert more["status"]=="certificate-observed" and more["next_verified"]==6 and not more["credit"]
    stage = native.parent
    policy = plan["stage"]
    draw, (_,_,roles,_) = duty.require_draw(native,policy,reg.DRAW)
    prefix = audit["verified_elections"]
    assert prefix==draw["rotations"][:105] and prefix[-1]["height"]==706
    window = duty.read(native/"duty-coverage.json")
    observed = list(range(policy["first"],707))
    assert window["start_after_height"]==500 and window["end_height"]==706
    assert audit["observed_heights"]==observed and audit["queued_17_test"]==[498]
    assert audit["handoff"]==dict(height=497,disjoint=True) and not audit["exit_events"] and not audit["key_events"]
    assert window["common_synchronized"]==roles and window["performed"]==window["scheduled"]==roles
    assert not window["without_verified_duty"]
    assert all(window[k]==x for k,x in audit["duty_identities"].items())
    assert {p.name for p in (native/"duties").iterdir()}=={f"{h:08}.json" for h in observed}
    scheduled = Counter()
    inclusion = Counter()
    for h in observed:
        row = duty.read(native/"duties"/f"{h:08}.json")
        assert row["scheduled"]==prefix[2+(h-501)//2]["outgoing"]
        assert set(row["scheduled"])==set(row["included"])|set(row["performed_outbox"])
        assert all(set(v)==duty.FAMILIES for v in row["performed_outbox"].values())
        scheduled.update(row["scheduled"])
        inclusion.update(row["included"])
    assert sorted(scheduled)==roles and sorted(inclusion)==window["certificate_included"]
    counts = audit["counts"]
    assert sum(scheduled.values())==counts["performed_duties"]==counts["scheduled_duties"]
    assert sum(inclusion.values())==counts["certificate_included_duties"]
    t0,t1 = window["start_utc_ms"],window["end_utc_ms"]
    by_height = {r["height"]:r["incoming"] for r in prefix}
    checked = []
    boundaries,committees = [],[]
    pids = None
    cutoff_maps = {}
    costs,elapsed,events = [],[],{}
    samples = RuntimeRows(native/"local-runtime-samples.jsonl",250)
    with (native/"verified-finality.jsonl").open("rb") as f:
        for h,x,y in zip(range(1,707),samples,map(json.loads,f),strict=True):
            assert x["height"]==h==y["height"] and x["tip"]==y["tip"]
            assert 0<=y["verified_ms"]<=x["submission_to_retention_ms"]
            if h in by_height:
                active = by_height[h]
            if h in observed:
                assert t0<=x["observed_at_ms"]<=t1
                pids = duty.workers(x,dict(resulting=active),roles,pids)
                change = prefix[2+(h-501)//2]
                boundaries.append(x["observed_at_ms"])
                committees.append(set(change["outgoing"]+change["incoming"]))
            costs.append(y["verified_ms"])
            elapsed.append(x["submission_to_retention_ms"])
            if 493<=h<=501 or h==706:
                events[h]=dict(operation=x["operation"],verified_ms=costs[-1],retention_ms=elapsed[-1])
                cutoff_maps[h] = {r:v["pid"] for r,v in x["runtimes"].items()}
            if h in (496,497,498,500):
                checked.append(x["observed_at_ms"])
    late = [(i,t) for i,t in enumerate(elapsed,1) if t>plan["limits"]["max_offer_to_retention_ms"]]
    assert late==[(498,108289)]
    recovery = duty.read(native/"cold-proof-recovery.json")
    assert recovery["checkpoint"]["height"]==500 and recovery["refetched_seals"]==2
    assert recovery["corrupt_proof_refused"] and recovery["unavailable_provider"]!=recovery["returning_role"]
    metrics = duty.read(stage/"profile-summary.json")
    assert metrics["return_code"]==-2 and metrics["safety_stop"]=="hosted job limit, reserve remaining minutes for adverse evidence"
    initial,last,first,count,gap = None,0,0,0,0
    off_committee = 0
    previous_cpu = {}
    phases = [dict(samples=0) for _ in range(5)]
    restarted = [new for r,new in cutoff_maps[497].items() if new!=cutoff_maps[496][r]]
    returning = cutoff_maps[501][recovery["returning_role"]]
    assert len(restarted)==2 and returning!=cutoff_maps[498][recovery["returning_role"]]
    for line in gzip.open(stage/"profile-samples.jsonl.gz","rb"):
        frame = json.loads(line)
        wall = frame["observed_at_ms"]
        if wall<checked[0] or wall>t1:
            continue
        j = sum(wall>t for t in [*checked[1:],t0])
        phase = phases[j]
        proc = {x["pid"]:x for x in frame["processes"]}
        assert len(proc)==len(frame["processes"])
        cpu = {(k,v["start_ticks"]):v["cpu_seconds_to_date"] for k,v in proc.items()}
        if not phase["samples"]:
            phase.update(start=wall,first=cpu)
        phase.update(end=wall,last=cpu,samples=phase["samples"]+1)
        if wall<t0:
            continue
        assert set(pids.values())<proc.keys()
        tick = {k:proc[v]["start_ticks"] for k,v in pids.items()}
        assert all(duty.positive(t) for t in tick.values()) and wall>last
        if initial is None:
            first,initial = wall,tick
        else:
            assert tick==initial
            gap=max(gap,wall-last)
            # Conservative union across every draw touched by this interval.
            # Include the preceding and following heights at the boundaries.
            left = max(0,bisect_right(boundaries,last)-1)
            right = min(len(committees),bisect_right(boundaries,wall)+2)
            assigned = set.union(*committees[left:right])
            for role in roles:
                if role not in assigned:
                    key = pids[role],tick[role]
                    off_committee += cpu[key]-previous_cpu[key]
        previous_cpu = cpu
        last = wall
        count+=1
    assert count>=2
    for i,phase in enumerate(phases):
        start,end = phase.pop("first"),phase.pop("last")
        seconds = (phase.pop("end")-phase.pop("start"))/1000
        used = sum(v-start.get(k,0) for k,v in end.items())
        phase.update(wall_s=seconds,retained_process_cpu_s=round(used,3),
                     mean_cores=round(used/seconds,3),new_processes=len(end.keys()-start.keys()))
        if i in (0,3):
            wanted = restarted if i==0 else [returning]
            totals = sorted(v for k,v in end.items() if k[0] in wanted)
            assert len(totals)==len(wanted)
            phase["restart_process_lifetime_cpu_s_at_last_sample"] = totals
        elif i==4:
            workers = set(pids.values())
            worker_seconds = sum(v-start[k] for k,v in end.items() if k[0] in workers)
            phase["workers_cpu_s"] = round(worker_seconds,3)
            phase["outside_adjacent_committees_cpu_s"] = round(off_committee,3)
            assert 0<=off_committee<=worker_seconds<=used
            phase["other_profiled_cpu_s"] = round(used-worker_seconds,3)
    names = ["h497","h498","h499_500","after_500_to_window","h501_706"]
    duration = (t1-t0)/1000
    remaining = policy["last"]-706
    assert (stage/"kernel-start.txt").read_bytes()==(stage/"kernel-end.txt").read_bytes()==b"oom_kill 0\n"
    capacity = plan["host"]
    campaign_s = capacity["stop_at"]-capacity["sampled_at"]
    # The profile includes shutdown. Project only from the recorded window end,
    # before the stop, never charge that shutdown as successful live work.
    to_window_end = t1/1000-capacity["sampled_at"]
    pace_s = duration*remaining/len(observed)
    return dict(run=reg.RUN,source=reg.SOURCE,inventory=INDEX,decision="HOLD",qualification_credit=False,
        cause=metrics["safety_stop"],return_code=metrics["return_code"],first_miss=late[0],
        retention_limit_ms=plan["limits"]["max_offer_to_retention_ms"],cold_ms=recovery["recovery_ms"],
        cold_limit_ms=plan["limits"]["max_cold_proof_recovery_ms"],heights=events,
        prefix_finality_ms=stats(costs),prefix_retention_ms=stats(elapsed),
        duties_finality_ms=stats(costs[500:]),duties_retention_ms=stats(elapsed[500:]),
        ready=len(pids),assigned=len(scheduled),performers=len(window["performed"]),certificate_identities=len(inclusion),
        duty_totals=counts,duties_outstanding=policy["duties"]-sum(scheduled.values()),
        duty_audit_sha256=AUDIT,extra_certificate_replay_sha256=NEXT,simultaneous_samples=count,
        verified_worker_generations_sha256=duty.fp([[r,pids[r],initial[r]] for r in roles]),
        first_lag_ms=first-t0,last_lag_ms=t1-last,max_sample_gap_ms=gap,
        duty_window_observed_s=duration,duty_heights_remaining=remaining,
        additional_duty_seconds_at_observed_pace=round(pace_s,3),
        seconds_from_plan_sample_through_h706=round(to_window_end,3),
        registered_seconds_from_plan_sample=campaign_s,
        gap_at_observed_pace_before_terminal_s=round(to_window_end+pace_s-campaign_s,3),
        available_cores=capacity["effective_cores"],pss_envelope_kib=plan["limits"]["peak_pss_kib"],
        workspace_envelope=plan["storage"],kernel_oom_delta=0,
        original_proof_allowance_bytes=plan["runtime"]["public_proof_reservation_bytes"],
        phase_observations=dict(zip(names,phases)),profile=metrics)


if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated:
        raise RuntimeError("isolated installed Python with assertions required")
    print(json.dumps(inspect(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
