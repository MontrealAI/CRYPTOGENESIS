"""Recompute 184 tail trials on the original keyless verifier. No candidate code required."""
from pathlib import Path
import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from hashlib import file_digest
import csv
import gzip
import json
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import admission_audit as audit
import tail_intervals as spans
from tail_rotation import ORDERS
from admission_audit import prior,old,require,b,q,S,LIMIT

ROOT=HERE/"receipts/tail-traces"
BEFORE="f1c7ac22fe6678353bbdf3aa23d2f041426ff9756e77cf3354f0f9135d257b46"
AFTER="af4e6ebad08a7d0d4ac9aeee4b9b07d05e084f6eacda80e5550a29798087efac"
ORDER={"sparse1":"ABD","sparse2":"BDA","sparse3":"DAB","busy":"ABD","skew":"DBA","control":"ABD","extended1":"BDA","extended2":"DAB"}
PRIMARY=tuple(ORDER)
# The supplement hit an execution stop in its third position. Leave it
# incomplete. Its two earlier arms cannot enter the primary comparisons.
ORDER["busy2"]="BD"
MISSING=[profile+"-"+k for profile,order in ORDERS.items() for k in order if k not in ORDER.get(profile,"")]
SUITES=("ml-dsa-65","slh-dsa-sha2-128f")
LONG=("control","extended1","extended2")
READ=prior.read
SHA=prior.sha


def dump(dest,name,value):
    (dest/name).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def csv_file(dest,name,rows):
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with (dest/name).open("w",newline="") as f:
        out=csv.DictWriter(f,fields,lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def original():
    measurement=audit.ROOT/"measurements.zip"
    require(SHA(measurement)=="14bd24e41697676bfbb4d50a067bab4b4296a702f2a1d918194dc98f1d1c8f87","baseline")
    result={}
    with ZipFile(measurement) as z:
        for case in ("control","extended2","skew"):
            for mode in "AB":
                label=case+"-"+mode
                plan=json.loads(z.read(label+"/plan.json"))
                require(plan["wheel"]==BEFORE,"original build")
                rows=[r for name in z.namelist() if name.startswith(label+"/tick-")
                      for lane,paid in json.loads(z.read(name)) for r in lane]
                blocks=q([r["block_ns"] for r in rows])
                misses=[r for r in rows if r["seal"]-min(x["ready"] for x in r["items"])>LIMIT]
                result[label]=dict(pin=plan["registered"],p95=blocks["p95"],p99=blocks["p99"],
                                    maximum=blocks["maximum"],count=len(rows),misses=len(misses),
                                    top=sorted(rows,key=lambda r:-r["block_ns"])[:1])
                if label=="control-B":
                    events=sorted(misses,key=lambda r:r["wave"])
                    require([(r["seal"]-min(x["ready"] for x in r["items"]),r["seal"]-r["running"])
                             for r in events]==[(786363554,785754353),(752957367,747995776)],"old misses")
                    result[label]["original_events"]=events
    require([result["extended2-"+k]["p95"] for k in "AB"]==[334397636,345782220],"old p95")
    require([result["skew-"+k]["p99"] for k in "AB"]==[372688131,391841466],"old skew")
    return result


def read_arm(root,profile,key,previous):
    before,end=READ(root/"begin.json"),READ(root/"end.json")
    pin=AFTER if key=="D" else BEFORE
    mode="A" if key=="A" or (key=="D" and profile.startswith("sparse")) else "B"
    require((before["profile"],before["key"],before["mode"],before["pin"])==(profile,key,mode,pin),
            "wrong arm or pin")
    begin,finish=before["before"],end["after"]
    require(previous<begin["monotonic_ns"]<finish["monotonic_ns"] and begin["free_bytes"]>=1024**3,
            "overlap or space")
    work=root/"raw"/(profile+"-"+mode)
    plan=READ(work/"plan.json")
    require(plan["wheel"]==pin and plan["code"]["admission_run.py"]==audit.RUNNER and
            plan["code"]["ready_jobs.py"]==audit.QUEUE and SHA(work/"events.json.gz")==end["trace"],"input drift")
    arm,rows,paid,offers,step=audit.raw_rows(work,profile,mode,expected_wheel=pin)
    require(end["history"]==arm["history"] and arm["resources"]["rss_kib"]<=512*1024,"arm budget")
    score,phases,metrics=audit.calculate(arm,rows,paid,offers,step)
    saved=READ(work/"score.json")
    require(all(saved[k]==v for k,v in score.items()),"score changed")
    require(all(saved["stages"][phase][k+"_ns"]==values[k] for phase,values in phases.items()
                for k in ("queue","block","inclusive","actor","runnable","collection")),"clock changed")
    require(not any(x["collection_ns"] for x in rows),"batch fill delay")
    require(arm["replay"]["totals"]["entitlements"]["refunded"]==2 and
            arm["replay"]["totals"]["entitlements"]["settled"]==2+sum(x["route"]=="cross" for x in offers),
            "refund or closure disagreement")
    return arm,rows,paid,offers,score,phases,work,finish["monotonic_ns"]


def partition(row,events):
    """Disjoint elapsed categories. Do not add nested call or helper times."""
    from collections import Counter
    cuts=defaultdict(list)
    start,stop=row["running"],row["seal"]
    cuts[start]=[]
    cuts[stop]=[]
    counts=Counter()
    for n,(tag,t,w,used,thread) in enumerate(events):
        if t>=stop or w<=0 or tag in ("derive_public","barrier","voters"):
            continue
        require(start<=t<=t+w<=stop,"operation crossed seal boundary")
        kind=tag.split(".")[0]
        if kind=="sign":
            name=("owner_" if t<row["envelope_end"] else "voter_")+tag.split(".")[1].split("-")[0]
            priority=0
        elif kind in ("verify","memo"):
            name=kind+"_"+tag.split(".")[1].split("-")[0]
            priority=0
        elif kind in ("journal_sql","journal_commit"):
            name="journal"
            priority=0
        else:
            name=kind
            priority=1 if name=="assemble_quorum" else 2
        item=(priority,w,n,thread,name)
        cuts[t].append((True,item))
        cuts[t+w].append((False,item))
    active=set()
    previous=start
    for t,changes in sorted(cuts.items()):
        during={}
        for _,_,_,thread,kind in sorted(active):
            during.setdefault(thread,kind)
        key="overlap" if len(during)>1 else next(iter(during.values()),"other")
        counts[key]+=t-previous
        previous=t
        for add,item in changes:
            if add:
                active.add(item)
            else:
                active.remove(item)
    require(not active and sum(counts.values())==stop-start,"elapsed decomposition mismatch")
    return dict(counts)


def limiting_path(row, events):
    """Measure elapsed gates, tracking the last arrival in each parallel phase.

    The path follows the parent outside the split. At a barrier neither group
    can advance before the later arrival. Follow the next limiting thread from
    that arrival (including its release delay). The final join follows the
    later voter exit. Never add time spent concurrently on the other thread.
    """
    begin, stop, parent = row["running"], row["seal"], row["thread"]
    voter, waits = {}, defaultdict(list)
    for tag, t, w, used, thread in events:
        if tag == "voters":
            require(thread not in voter, "reentrant voter")
            voter[thread] = (t, t+w)
        if tag == "barrier":
            waits[thread].append((t, t+w))
    require(bool(voter)==row["helper"], "helper drift")
    segments = []
    gates = []
    if voter:
        require(len(voter)==2 and set(waits)==set(voter) and parent in voter and
                all(len(seq)==3 for seq in waits.values()), "missing voter synchronization")
        start = min(t for t,end in voter.values())
        segments.append((begin,start,parent))
        for n in range(3):
            arrival, last = max((waits[thread][n][0],thread) for thread in voter)
            require(start <= arrival <= min(seq[n][1] for seq in waits.values()),"nonoverlapping barriers")
            segments.append((start,arrival,last))
            gates.append((arrival,last))
            start = arrival
        end, last = max((t,thread) for thread,(s,t) in voter.items())
        require(start<=end<=stop, "unjoined voter")
        segments.append((start,end,last))
        gates.append((end,last))
        segments.append((end,stop,parent))
    else:
        require(not waits, "spurious wait")
        segments.append((begin,stop,parent))

    # Clip leaf observations to the limiting thread, treating blocked barrier
    # time before the other branch arrives as concurrent work on that branch.
    counts = defaultdict(int)
    for lo, hi, worker in segments:
        clipped = []
        release = 0
        for tag,t,w,used,thread in events:
            if worker!=thread or t>=hi or t+w<=lo:
                continue
            a,finish=max(lo,t),min(hi,t+w)
            if tag=="barrier":
                release+=finish-a
            elif tag not in ("voters","derive_public"):
                clipped.append((tag,a,finish-a,used,thread))
        values=partition(dict(running=lo,seal=hi,envelope_end=row["envelope_end"]),clipped)
        require(values.get("other",0)>=release,"barrier overlap")
        values["other"]=values.get("other",0)-release
        values["release"]=release
        for k,v in values.items():
            counts[k]+=v
    require(sum(counts.values())==stop-begin and not counts.get("overlap"),"invalid limiting path")
    result={"path_"+k:v for k,v in sorted(counts.items())}
    for index,(instant,thread) in enumerate(gates):
        result[f"join_{index}_ns"]=instant
        result[f"join_{index}_thread"]=thread
    return result


def critical(work,label,rows):
    by_id={(x["slot"],x["height"]):x for x in rows}
    timeline={(i,h):events for i,h,events in json.loads(gzip.decompress((work/"events.json.gz").read_bytes()))}
    events=spans.read_arm(work)
    for obs in events:
        r=by_id.pop((obs["slot"],obs["height"]))
        calls=obs["calls"]
        require(obs["other"]>=0 and obs["thread_overlap"]>=0 and
                obs["inclusive"]==obs["queue"]+obs["running_to_seal"] and
                obs["running_to_seal"]==obs["union"]+obs["other"],"uncovered elapsed time")
        line=dict(arm=label,slot=r["slot"],height=r["height"],wave=r["wave"],phase=r["phase"],
                  width=len(r["jobs"]),helper=r["helper"],fallback=r["relay"]["fallback"],
                  scheduled=r["items"][0]["offer"],ready=min(i["ready"] for i in r["items"]),
                  decision=r["decision"],grant=r["running"],sign_start=r["sign_start"],
                  owner_signed=r["envelope_end"],seal=r["seal"],receipt=r["verified"],
                  queue=obs["queue"],exclusive=obs["running_to_seal"],inclusive=obs["inclusive"],
                  **obs["intervals"],runnable=obs["runnable"],producer_cpu=r["producer_cpu_ns"],
                  helper_cpu=r.get("helper_cpu_ns",0),covered=obs["union"],other=obs["other"],
                  thread_overlap=obs["thread_overlap"],relay_wait=r["relay_wait_ns"],
                  journal=r["journal_ns"],journal_cpu=r["journal_cpu_ns"],relay_fetch=r["relay"]["fetch_ns"])
        for family in SUITES:
            short=family.split("-")[0]
            for kind in ("sign","verify","memo","external"):
                v=calls.get(kind+"."+family,dict(n=0,union=0,summed=0,cpu=0))
                for k in ("n","union","cpu","summed"):
                    line[f"{short}_{kind}_{k}"]=v[k]
            require(line[short+"_sign_n"]==r["sign_"+family] and
                    line[short+"_verify_n"]+line[short+"_memo_n"]==r["check_"+family] and
                    line[short+"_external_n"]==r["relay"]["check_"+family],"missing signer or proof intervals")
        for key in ("assemble_quorum","remember_finality","check_seal","assemble_components","publish",
                    "readback","journal_sql","journal_commit","proposal_prepare","proposal_admit","relay",
                    "receipt","barrier","voters","derive_public"):
            for k in ("union","cpu"):
                line[key+"_"+k]=calls.get(key,{}).get(k,0)
        require(calls["publish"]["n"]==calls["readback"]["n"]==1 and calls["journal_commit"]["n"]>0,
                "durable boundary missing")
        split=partition(r,timeline[(r["slot"],r["height"])])
        line.update({"elapsed_"+key:v for key,v in sorted(split.items())})
        line.update(limiting_path(r,timeline[(r["slot"],r["height"])]))
        metrics=audit.components(r,rows)
        for key in ("same_pool_work","same_pool_proof","actor","collection","dispatch_other","held","handoff"):
            line[key]=metrics[key]
        require(line["dispatch"]==line["same_pool_work"]+line["same_pool_proof"]+line["dispatch_other"]
                and line["queue"]==line["dispatch"]+line["prepare"]+line["permit"]
                and line["grant"]+line["exclusive"]==line["seal"]
                and line["seal"]+line["to_proof"]+line["to_readback"]==line["receipt"],"critical clock drift")
        line["opposite_last_receipt"]=max((x["verified"] for x in rows
                   if x["slot"]!=r["slot"] and x["wave"]==r["wave"]),default=None)
        yield line
    require(not by_id,"missing stage")


def by_lane(stages):
    """Stay on the measured intervals. A runnable wait can overlap any traced operation."""
    output={}
    for slot in sorted({r["slot"] for r in stages}):
        rows=[r for r in stages if r["slot"]==slot]
        bad=[r for r in rows if r["inclusive"]>LIMIT]
        # The last peer receipt is observable. Thread exit after that event is
        # not timed, so an earlier receipt is not proof of a free processor.
        paired=[r for r in bad if r["opposite_last_receipt"] is not None]
        fields=("inclusive","block","producer_cpu","runnable","queue","thread_overlap",
                "ml_sign_cpu","slh_sign_cpu","ml_verify_cpu","slh_verify_cpu","journal_cpu")
        output[str(slot)]=dict(blocks=len(rows),misses=len(bad),block_misses=sum(r["block"]>LIMIT for r in rows),
                peer_pending_at_grant=sum(r["opposite_last_receipt"]>r["grant"] for r in paired),
                peer_pending_at_seal=sum(r["opposite_last_receipt"]>r["seal"] for r in paired),
                misses_with_other_lane=len(paired),all_ns={m:q([r[m] for r in rows]) for m in fields},
                missed_ns={m:q([r[m] for r in bad]) for m in fields} if bad else {})
    return output


def phase_table(label,details):
    for name in ("all",*sorted({r["phase"] for r in details})):
        selection=[r for r in details if name in ("all",r["phase"])]
        for metric in ("queue","dispatch","prepare","envelopes","block","inclusive","exclusive","runnable",
                       "covered","other","thread_overlap","to_proof","to_readback","producer_cpu","helper_cpu",
                       "journal","journal_cpu","assemble_quorum_union","check_seal_union","assemble_components_union",
                       "publish_union","readback_union","relay_wait","relay_fetch","derive_public_union",
                       *[family+"_"+kind+"_"+stat for family in ("ml","slh")
                         for kind in ("sign","verify","memo","external") for stat in ("union","cpu")]):
            values=[x[metric] for x in selection]
            yield dict(arm=label,stage=name,metric=metric,total_ns=sum(values),**q(values))


def tails(score,stats):
    out={"cold":score["recovery_ns"]}
    for key,data in (("job",score["job_ns"]["all"]),("block",stats["all"]["block"]),
                     ("inclusive",stats["all"]["inclusive"])):
        for p in ("p95","p99","maximum"):
            out[key+"_"+p]=data[p]
    return out


def decisions(data):
    failures=[]
    by_case={}
    for profile in PRIMARY:
        case=data[profile]
        d=case["D"]
        flags=list(d["flags"])
        if d["timely"]!=d["paid"] or d["pending"] or d["after_drain"]:
            flags.append("outcomes")
        for cost in ("service","full"):
            if profile in LONG and (not d[cost] or not case["A"][cost] or d[cost]>0.8*case["A"][cost]):
                flags.append("under_20pct_"+cost)
        relative={k:[metric for metric,value in d["tails"].items() if value>case[k]["tails"][metric]]
                  for k in ("A","B")}
        if profile.startswith(("busy","skew")):
            flags.extend("A_"+name for name in relative["A"])
        by_case[profile]=dict(absolute_and_individual_vetoes=flags,above_reference=relative)
        failures.extend([profile+"/"+flag for flag in flags])
    repeated={}
    for group,profiles in (("sparse",("sparse1","sparse2","sparse3")),("long",LONG)):
        for ref in ("A","B"):
            counts=defaultdict(int)
            for p in profiles:
                for name in by_case[p]["above_reference"][ref]:
                    counts[name]+=1
            repeated[group+"-"+ref]={name:n for name,n in counts.items() if n>=2}
            failures.extend(group+"-"+ref+"/"+name for name,n in counts.items() if n>=2)
    return dict(local_performance="HOLD" if failures or MISSING else "PASS",live="HOLD",promotion="HOLD",
                supplement="HOLD",missing_complete_arms=MISSING,interrupted_attempts=3,
                vetoes=failures,repeated=repeated,by_case=by_case)


def groups(records,stages,payouts):
    grouped={}
    for key in "ABD":
        for scope,items in (("long",LONG),("sparse",("sparse1","sparse2","sparse3")),("busy",("busy",)),("skew",("skew",))):
            labels={p+"-"+key for p in items}
            subset=[r for r in records if r["arm"] in labels]
            blocks=[r for r in stages if r["arm"] in labels]
            jobs=[r for r in payouts if r["arm"] in labels]
            timely=sum(r["on_time"] for r in subset)
            require(len(jobs)==sum(r["confirmed"] for r in subset) and
                    len(blocks)==sum(r["blocks"] for r in subset),"wrong aggregate count")
            result=dict(arms=len(subset),paid=len(jobs),on_time=timely,blocks=len(blocks),
                        pairs=sum(x["width"]==2 for x in blocks),cold_max_s=max(x["cold_s"] for x in subset),
                        service_per_on_time_s=sum(x["service_s"] for x in subset)/timely if timely else None,
                        full_per_on_time_s=sum(x["full_s"] for x in subset)/timely if timely else None,
                        service_per_paid_s=sum(x["service_s"] for x in subset)/len(jobs),
                        full_per_paid_s=sum(x["full_s"] for x in subset)/len(jobs),
                        cutoff=sum(r["cutoff"] for r in subset),after_drain=sum(r["after_drain"] for r in subset),
                        raw_relay_bytes=sum(r["relay_bytes"] for r in subset),storage_bytes=sum(r["storage_bytes"] for r in subset),
                        job_ns=q([x["duration"] for x in jobs]),
                        block_misses=sum(x["block"]>LIMIT for x in blocks),inclusive_misses=sum(x["inclusive"]>LIMIT for x in blocks),
                        post_grant_over=sum(x["exclusive"]>LIMIT for x in blocks),
                        mean_cpu_ns={kind:sum(x["ml_"+kind+"_cpu"]+x["slh_"+kind+"_cpu"] for x in blocks)/len(blocks)
                                     for kind in ("memo","verify","sign","external")})
            result["metrics_ns"]={m:q([r[m] for r in blocks]) for m in ("block","inclusive","exclusive","queue","runnable")}
            grouped[scope+"-"+key]=result
    return grouped


def unpack(path,root):
    pattern=r"(begin|end)\.json|raw/(sparse[123]|busy|skew|control|extended[12])-[AB]/((tick-[0-9]{1,2}|score|plan|result)\.json|events\.json\.gz)"
    with ZipFile(path) as z:
        require(1<=len(z.infolist())<=30 and sum(e.file_size for e in z.infolist())<16*1024**2,"measurement size")
        for name in z.namelist():
            require(re.fullmatch(pattern,name),"unknown file")
            file=root/name
            file.parent.mkdir(parents=True,exist_ok=True)
            with file.open("xb") as f:
                f.write(z.read(name))


def signed(label,histories,arm,offers,rows,paid):
    # Native exports retain their pinned bytes. Prefix outer names by arm to
    # disambiguate D's use of the original immediate and paired entry points.
    path=histories/(label+".zip")
    mapped=dict(arm,history=dict(arm["history"],name=path.name))
    return audit.receipt(mapped,histories,offers,rows,paid)


def diagnostics(histories,only):
    """The exploratory runs are outside the prospective denominator."""
    records=READ(ROOT/"unscored.json")
    verified=[]
    for name,trial in sorted(records["trials"].items()):
        label="diag-"+name
        if only and label not in only:
            continue
        path=ROOT/("diagnostic-"+name+".zip")
        require(SHA(path)==records["pins"][name],"wrong diagnostic trace")
        with ZipFile(path) as z:
            plan=json.loads(z.read("plan.json"))
            arm=json.loads(z.read("result.json"))
            require(plan["wheel"]==trial["wheel"] and plan["code"]==trial["code"],"wrong diagnostic build")
            offers,step,binding=audit.workload(plan["profile"])
            require(offers==plan["offers"] and binding==plan["registered"] and step==plan["step"],
                    "diagnostic workload")
            lanes=[lane for n in range(1+offers[-1]["due_ns"]//step)
                   for lane in json.loads(z.read(f"tick-{n}.json"))]
            rows=[r for stage,results in lanes for r in stage]
            paid=[x for stage,results in lanes for x in results]
            require(old.bind_rows(rows)==arm["replay"]["blocks_sha256"] and
                    arm["totals"]==arm["replay"]["totals"] and
                    arm["totals"]["entitlements"]["refunded"]==2 and
                    arm["history"]["sha256"]==trial["history"]["sha256"],"diagnostic mismatch")
            if histories:
                verified.append(signed(label,histories,arm,offers,rows,paid))
    return verified


def interrupted(histories, only):
    """Verify incomplete certified prefixes as separate cuts, never as completed trials."""
    result=[]
    data=READ(ROOT/"interruption.json")
    require(len(data["attempts"])==3,"lost interruption")
    offers,step,registered=audit.workload("busy")
    offered={e["id"]:e for e in offers}
    for n,item in enumerate(data["attempts"],1):
        label="interrupted"+str(n)
        plan=item["plan"]
        require(item["name"]==label+".zip" and item["credit"]==0 and
                plan["wheel"]==BEFORE and plan["mode"]=="A" and plan["offers"]==offers and
                plan["registered"]==registered and plan["step"]==step, "different interrupted workload")
        if not histories or (only and label not in only):
            continue
        archive=histories/item["name"]
        require(SHA(archive)==item["sha256"] and archive.stat().st_size==item["bytes"], "changed prefix")
        with TemporaryDirectory() as scratch:
            target=Path(scratch)
            prior.unpack(archive,target,histories=True)
            genesis=READ(target/"geneses.json")
            order=READ(target/"order.json")
            heights=item["heights"]
            expected=[[i,h] for lo,hi in [(1,23),(24,25),(26,27),(28,41)] for i in [0,1]
                      for h in range(lo,min(hi,heights[i])+1)]
            require(order==expected and len(order)==sum(heights)==len(list(target.iterdir()))-2,"wrong cut")
            index=audit.busy.Index(target,genesis)
            tick_receipts={e["offer"]["id"]:e for tick in item["ticks"] for lane,paid in tick for e in paid}
            receipts={}
            for i,h in order:
                index.update(i,h)
                if h<=27:
                    continue
                chain=index.history._sources[i]
                for job,record in chain._state["compute"]["jobs"].items():
                    event=offered[job]
                    require(event["src"]==i and record["sponsor"]==f'sponsor-{event["actor"]}' and
                            all(record[k]==v for k,v in event["budget"].items() if k!="job"),"unfunded job")
                    if job not in receipts and record["status"]=="settled":
                        receipts[job]=b.pin([chain.tip,job,record])
            require(set(tick_receipts)==set(receipts) and all(tick_receipts[j]["receipt"]==v and
                    tick_receipts[j]["offer"]==offered[j] for j,v in receipts.items()), "lost prefix receipt")
            chains=[index.history._sources[i] for i in (0,1)]
            totals=audit.fed.reconcile(chains,index.history.registry)
            jobs=[dict(slot=i,id=j,status=r["status"],escrow=r["escrow"]) for i,c in enumerate(chains)
                  for j,r in sorted(c._state.get("compute",{}).get("jobs",{}).items())]
            require(sum(x["escrow"] for x in jobs)==totals["application_escrow"],"outstanding obligation")
            result.append(dict(archive={k:item[k] for k in ("name","sha256","bytes")},
                    blocks=len(order),heads=[c.tip for c in chains],totals=totals,
                    jobs=jobs,verified_receipts=receipts,credit=0))
    return result


def process(root,out,histories=None,only=None):
    ref=original()
    previous=0
    records,details,payouts,metrics,missed,verified=[],[],[],[],[],[]
    controls,headroom={},{}
    matching=[]
    skew,lanes={},{}
    for profile,order in ORDER.items():
        controls[profile]={}
        for key in order:
            label=profile+"-"+key
            workdir=root/label
            schedule=profile[:-1] if profile in ORDERS else profile
            arm,rows,paid,offers,s,phases,work,previous=read_arm(workdir,schedule,key,previous)
            if schedule=="skew":
                skew[label]=audit.skew_timing(rows,paid)
            records.append(dict(audit.compact(label,arm,s,phases),name=label+".zip",
                        fallback=sum(r["relay"]["fallback"] for r in rows),
                        events_sha256=SHA(work/"events.json.gz"),plan_sha256=SHA(work/"plan.json")))
            require(records[-1]["fallback"]==1 and records[-1]["after_drain"]==0,"fault or drain drift")
            controls[profile][key]=dict(tails=tails(s,phases),flags=s["flags"],service=s["service_per"],
                full=s["full_per"],timely=s["on_time"],paid=s["confirmed"],
                pending=s["backlog"][-1],after_drain=s["after_drain"])
            headroom[label]=dict(start=READ(workdir/"begin.json"),finish=READ(workdir/"end.json"),
                storage=arm["resources"],pending_by_wave=s["backlog"],cold_phases=arm["replay"]["phases"])
            stages=list(critical(work,label,rows))
            lanes[label]=by_lane(stages)
            metrics.extend(phase_table(label,stages))
            details.extend(stages)
            for x in paid:
                offer=x["offer"]
                payouts.append(dict(arm=label,job=offer["id"],route=offer["route"],source=offer["src"],
                            destination=offer["dst"],due=offer["due_ns"],verified=x["verified"],
                            duration=x["verified"]-offer["due_ns"],receipt=x["receipt"]))
            for stage in stages:
                if stage["inclusive"]>LIMIT or stage["block"]>LIMIT:
                    missed.append(stage)
                if profile=="control" and ((stage["wave"],stage["slot"],stage["phase"]) in
                         ((0,0,"job_review"),(19,1,"job_commission"))):
                    matching.append(stage)
            if histories and (not only or label in only):
                verified.append(signed(label,histories,arm,offers,rows,paid))
    verified.extend(diagnostics(histories,only))
    partial=interrupted(histories,only)
    require(not only or {x["archive"]["name"] for x in verified+partial}=={s+".zip" for s in only},"missing requested arm")
    verdict=decisions(controls)
    grouped=groups(records,details,payouts)
    csv_file(out,"arms.csv",records)
    csv_file(out,"critical-path-ns.csv",details)
    csv_file(out,"phases-ns.csv",metrics)
    csv_file(out,"payouts-ns.csv",payouts)
    dump(out,"prior.json",ref)
    dump(out,"skew.json",skew)
    dump(out,"lanes.json",lanes)
    dump(out,"corresponding-stages.json",matching)
    dump(out,"misses.json",missed)
    dump(out,"controls.json",controls)
    dump(out,"headroom.json",headroom)
    dump(out,"groups.json",grouped)
    dump(out,"gates.json",verdict)
    return dict(signed=verified,interrupted=partial,primary_arms=24,completed_supplemental=2,
                arms=len(records),certificates=len(details),payouts=len(payouts),
                decision=verdict,independent_credit=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel",type=Path)
    parser.add_argument("--inventory",required=True)
    parser.add_argument("--histories",type=Path)
    parser.add_argument("--only",nargs="+")
    args=parser.parse_args()
    require(SHA(ROOT/"inventory.json")==args.inventory,"wrong external pin")
    for name,pin in READ(ROOT/"inventory.json").items():
        require(Path(name).name==name and SHA(ROOT/name)==pin,"file mismatch")
    with TemporaryDirectory() as folder,redirect_stdout(sys.stderr):
        old.useful_regression.check(args.wheel,audit.OLD)
        root=Path(folder)
        for profile,order in ORDER.items():
            for key in order:
                label=profile+"-"+key
                unpack(ROOT/(label+".zip"),root/label)
        out=root/"derived"
        out.mkdir()
        results=process(root,out,args.histories,args.only)
        for f in out.iterdir():
            require(SHA(f)==SHA(ROOT/f.name),"derived file mismatch "+f.name)
    print(json.dumps(results,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
