"""Verify docket 184 public admission measurements and optionally the signed histories.

Use the untouched installed repeat wheel and provider. No candidate or signer inputs.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repeat_verify as prior
import repeat_cost as old
from repeat_cost import b, base, busy, c, ledger, job_cohort, require, S
import linked_192 as c1
from cryptogenesis import native_federation as fed
from cryptogenesis.linked_receipt import read

ROOT = HERE/"receipts"/"ready-jobs"
OLD = "b0c62e5e9c0791b1ea22daa7c28ad1cb913c7ccd4d32648c29fc5582d9be0422"
NEW = "f1c7ac22fe6678353bbdf3aa23d2f041426ff9756e77cf3354f0f9135d257b46"
RUNNER = "545e40fd3f4d51c6149e15fef5b368d188bb002040e135b40c10288079c3b36d"
QUEUE = "57577bd3e72d7b999e400b7b37604f9887addc1ba1f622770742ceb861d87858"
LIMIT = 750_000_000
LONG = ("control","extended1","extended2")
ORDER = {"sparse1":"AB","sparse2":"BA","sparse3":"AB","busy":"ABC","skew":"BA",
         "control":"AB","extended1":"BA","extended2":"AB"}
LINK = ("domain_claim","domain_settle")
STAGES = job_cohort.STAGES
q = base.percentiles


def historical(lanes):
    # The old runner timestamps the request within a bracket. It cannot
    # identify the cause of off-CPU time. Bound overlap with a lock holder
    # conservatively by excluding all unplaced time on each side.
    records = []
    for rows,paid in lanes:
        for j,r in enumerate(rows):
            end = rows[j+1]["begin_ns"] if j+1<len(rows) else paid[0]["payout_ns"]
            post = r["pack_ns"]+r["archive_write_ns"]+r["relay_wait_ns"]+r["relay"]["relay_ns"]
            lo = r["begin_ns"]+r["work_ns"]
            hi = end-post-r["ready_to_seal_ns"]
            require(lo<=hi, "invalid request bracket")
            records.append((r,lo,hi))
    for r,lo,hi in records:
        # Every point in [hi, lo + admission] is inside this request's wait.
        # Every point in [peer_hi + admission, peer_lo + ready_to_seal]
        # is inside the other critical section, even with unobserved overhead.
        bound = sum(max(0,min(lo+r["admission_ns"],a+t["ready_to_seal_ns"])-
                        max(hi,h+t["admission_ns"])) for t,a,h in records if t["slot"]!=r["slot"])
        yield dict(wave=r["wave"],slot=r["slot"],height=r["height"],phase=r["phase"],
                   bracket=hi-lo,queue=r["admission_ns"],held_lower=bound,
                   unassigned_upper=r["admission_ns"]-bound,envelope=r["envelopes_ns"],
                   block=r["block_ns"],exclusive=r["ready_to_seal_ns"]-r["admission_ns"],
                   inclusive=r["ready_to_seal_ns"],off_cpu=r["producer_off_cpu_ns"])


def old_samples(root,profile):
    old.configure(profile)
    arm = prior.arm_data(root,"parallel",2,pinned=True)
    samples = []
    for w in range(base.WAVES):
        lanes = prior.read(root/f"parallel-2-wave{w}.json")["lanes"]
        samples.extend(historical(lanes))
    return arm,samples


def historical_summary(samples):
    slow = [r for r in samples if r["inclusive"]>LIMIT]
    return dict(blocks=len(samples),misses=len(slow),block_misses=sum(r["block"]>LIMIT for r in samples),
                sum_wait_ns=sum(r["queue"] for r in samples),
                sum_holder_lower_ns=sum(r["held_lower"] for r in samples),
                slow_wait_ns=sum(r["queue"] for r in slow),
                slow_holder_lower_ns=sum(r["held_lower"] for r in slow),
                sum_block_ns=sum(r["block"] for r in samples),
                stages={phase:{k:q([r[k] for r in samples if phase=="all" or phase==r["phase"]])
                               for k in ("queue","held_lower","block","exclusive","inclusive")}
                        for phase in (*STAGES,"all")})


def workload(profile):
    if profile.startswith("sparse"):
        key = int(profile[-1])
        _, offers = c1.offers(2,"job","base",key)
        return offers[:4],10*S,c1.PINS[f"2/job/base/{key}"]
    old.configure(profile if profile in LONG else "bound")
    offers = []
    tasks = [list(old.tasks(i,w)) for w in range(base.WAVES) for i in range(2)]
    for wave in range(base.WAVES):
        for i in range(2):
            people = (0,1) if profile!="skew" else ((0,0,1) if i==wave%2 else (1,))
            for j,person in enumerate(people):
                _,budget,inputs = tasks[2*wave+i][person]
                if profile=="skew":
                    budget = dict(budget,job=f"skew-{i}-{wave}-{j}")
                offers.append(dict(id=budget["job"],due_ns=wave*base.STEP,src=i,dst=i,route="local",
                                   amount=15,actor=person,budget=budget,inputs=inputs))
    return offers,base.STEP,b.pin(offers if profile=="skew" else tasks)


def receipt(arm, history, offers, rows, paid):
    """Read only the pinned public objects. Verify serially without the producer."""
    ref = arm["history"]
    archive = history/ref["name"]
    require(archive.stat().st_size==ref["bytes"] and prior.sha(archive)==ref["sha256"],"archive mismatch")
    with TemporaryDirectory() as name:
        root = Path(name)
        prior.unpack(archive,root,histories=True)
        genesis = prior.read(root/"geneses.json")
        order = prior.read(root/"order.json")
        require(len(order)==len(rows)+56==len(list(root.iterdir()))-2,"wrong history length")
        index = busy.Index(root,genesis)
        service = {(r["slot"],r["height"]):r for r in rows}
        events = {x["offer"]["id"]:x for x in paid}
        tokens,delivered = {},set()
        for n,(i,h) in enumerate(order):
            require(i in (0,1) and 1<=h<=268,"invalid slot or height")
            index.update(i,h)
            if n<54 or n>=len(order)-2:
                continue
            chain = index.history._sources[i]
            r = service.pop((i,h))
            block,digest,*_ = old.read_item(root,(i,h))
            txs = block["body"]["transactions"]
            require(chain.tip==r["tip"] and digest.hex()==r["relay"]["sha256"] and
                    len(txs)==len(r["items"]),"wrong signed parent or membership")
            for tx,item in zip(txs,r["items"],strict=True):
                body = tx["body"]
                payload = body["payload"]
                job = item["job"]
                phase = r["phase"]
                result = events[job]
                e = result["offer"]
                src = index.history._sources[e["src"]]
                rec = src._state["compute"]["jobs"][job]
                require(item["actor"]==body["actor"],"wrong signing authority")
                if phase in STAGES:
                    require(body["kind"]=="compute" and payload["action"]==phase and
                            payload["input"]["job"]==job and
                            payload.get("batch",False)==(e["route"]=="local"),"wrong signed work")
                    if phase=="job_commission":
                        require(rec["escrow"]==e["amount"] and rec["status"]=="open","wrong escrow")
                else:
                    require(body["kind"]==phase and payload["entitlement"]==rec["route"]["entitlement"],
                            "wrong linked entitlement")
                    if phase=="domain_claim":
                        require(payload["job"]==job and payload["funding"]==result["funding"],"wrong claim")
                        tokens[job] = payload["entitlement"]
                    else:
                        require(tokens.pop(job)==payload["entitlement"],"wrong closure")
                if e["route"]=="cross" and phase in ("job_settle",*LINK):
                    proof = read(index.history,e["src"],job,result["funding"])
                    require(proof["payout_count"]==int(phase=="domain_settle"),"premature or missing payout")
                if phase==("domain_settle" if e["route"]=="cross" else "job_settle"):
                    expected = b.pin(proof) if e["route"]=="cross" else b.pin([chain.tip,job,rec])
                    require(job not in delivered and expected==result["receipt"] and
                            rec["status"]=="settled" and not rec["escrow"],"changed or duplicate receipt")
                    delivered.add(job)
        chains = [index.history._sources[i] for i in (0,1)]
        registry = index.history.registry
        if "actor" in offers[0]:
            for e in offers:
                rec = chains[e["src"]]._state["compute"]["jobs"][e["id"]]
                content = dict(job=e["id"],spec=e["budget"]["spec"],
                               evidence=old.codec.digest("sort-answer-v1",sorted(e["inputs"])))
                require(rec["sponsor"]==f'sponsor-{e["actor"]}' and
                        all(rec[k]==v for k,v in e["budget"].items() if k!="job") and
                        rec["evidence"]==content["evidence"] and
                        rec["verdict"]==old.codec.digest("sort-check-v1",content),"different output")
            totals = base.audit([old.SimpleNamespace(chain=x) for x in chains],registry)
        else:
            require(c1.verify_payouts(chains,registry,offers)==len(offers),"wrong linked payout")
            totals = fed.reconcile(chains,registry)
        require(not service and not tokens and len(delivered)==len(offers) and totals==arm["totals"]
                and [c.checkpoint(x) for x in chains]==arm["replay"]["checkpoints"] and
                index.hashes.hexdigest()==arm["replay"]["digest"],"different terminal cut")
        return dict(archive=ref,blocks=len(order),payouts=len(delivered),totals=totals)


def raw_rows(root,profile,mode,*,expected_wheel=NEW):
    offers,step,pin = workload(profile)
    plan = prior.read(root/"plan.json")
    require((plan["profile"],plan["mode"],plan["offers"],plan["step"],plan["registered"])==
            (profile,mode,offers,step,pin) and plan["wheel"]==expected_wheel and plan["cpus"]==[7,8] and
            plan["code"]["admission_run.py"]==RUNNER and plan["code"]["ready_jobs.py"]==QUEUE and
            plan["library"]==b.PROVIDER and plan["limits"]==base.LIMITS,"invalid plan")
    arm = prior.read(root/"result.json")
    rows,paid = [],[]
    for n,due in enumerate(sorted(set(e["due_ns"] for e in offers))):
        for lane,batch in prior.read(root/f"tick-{n}.json"):
            require(all(x["offer"]["due_ns"]==due for x in batch) and all(r["wave"]==n for r in lane),
                    "changed due time")
            rows.extend(lane)
            paid.extend(batch)
    require(arm["profile"]==profile and arm["mode"]==mode and
            sorted(offers,key=lambda e:e["id"])==sorted([x["offer"] for x in paid],key=lambda e:e["id"])
            and len({x["receipt"] for x in paid})==len(offers),"wrong payout inventory")
    replay,resources = arm["replay"],arm["resources"]
    require(replay["blocks_sha256"]==old.bind_rows(rows) and replay["verified_payouts"]==len(offers)
            and resources["journal_count"]==4*len(rows) and resources["journal_bytes"]>0
            and sum(r["relay"]["raw_bytes"] for r in rows)==resources["relay_bytes"],"wrong readback")
    totals = arm["totals"]
    require(replay["totals"]==totals and totals["supply"]==totals["spendable"]==120000
            and totals["in_transit"]==totals["application_escrow"]==totals["entitlements"]["pending"]==0
            and len(arm["exits"])==len(replay["checkpoints"])==2
            and all((x["tip"],x["height"])==(y["tip"],y["height"]) for x,y in
                    zip(arm["exits"],replay["checkpoints"])),"supply, exit or ownership differs")
    require([(r["wave"],r["slot"],r["phase"]) for r in rows if r["relay"]["fallback"]]==
            [(1,offers[1]["src"] if profile.startswith("sparse") else 0,"job_review")],"different fault")
    for r in rows:
        width = len(r["jobs"])
        require(1<=width<=2 and len({x["actor"] for x in r["items"]})==width
                and r["jobs"]==[x["job"] for x in r["items"]] and
                all(r["sign_"+k]==13+width and r["relay"]["check_"+k]>=4+width
                    for k in ledger.PQ_ONLY_ALGORITHMS) and not r["collection_ns"],"signature or actor")
        require(mode=="B" or width=={"A":1,"C":2}[mode],"wrong control")
        require(r["decision"]<=r["permit_request"]<=r["running"]<=r["sign_start"]<=r["envelope_end"]
                <=r["seal"]-r["block_ns"]<=r["seal"]<=r["release"]<=r["relay_start"]<=r["proof_verified"]
                <=r["verified"],"nonmonotonic time")
    for x in paid:
        e = x["offer"]
        path = [r for r in rows if e["id"] in r["jobs"]]
        require(tuple(r["phase"] for r in path)==STAGES+(LINK if e["route"]=="cross" else ()),
                "wrong settlement path")
        ready = e["due_ns"]
        for r in path:
            item = next(a for a in r["items"] if a["job"]==e["id"])
            require(r["slot"]==e["dst" if r["phase"]=="domain_claim" else "src"] and
                    ready==item["ready"]<=item["enqueued"]<=r["decision"] and item["offer"]==e["due_ns"],
                    "wait outside clock")
            ready = r["verified"]
        require(ready==x["verified"] and x["tip"]==path[-1]["tip"] and x["height"]==path[-1]["height"],
                "wrong terminal event")
    return arm,rows,paid,offers,step


def components(r,rows):
    first = min(x["ready"] for x in r["items"])
    overlap = lambda a,b,c,d: max(0,min(b,d)-max(a,c))
    # Admission before a grant includes producer work for the preceding
    # request and the preceding request's independent verification.
    prev = [x for x in rows if x["slot"]==r["slot"] and x["verified"]<=r["decision"]
            and x["verified"]>first]
    blocked = sum(overlap(first,r["decision"],x["seal"],x["verified"]) for x in prev)
    producing = sum(overlap(first,r["decision"],x["running"],x["seal"]) for x in prev)
    holder = sum(overlap(r["permit_request"],r["running"],x["running"],x["release"])
                 for x in rows if x["slot"]!=r["slot"] and x["wave"]==r["wave"]) if r["previous_holder"] else 0
    actor = max(x["actor_ns"] for x in r["items"])
    require(0<=holder<=r["running"]-r["permit_request"] and
            actor<=r["decision"]-first and producing+blocked<=r["decision"]-first,"overlap mismatch")
    return dict(queue=r["running"]-first,actor=actor,collection=r["collection_ns"],
                dispatch=max(x["enqueued"]-x["ready"] for x in r["items"]),
                same_pool_work=producing,same_pool_proof=blocked,
                dispatch_other=r["decision"]-first-producing-blocked,
                prepare=r["permit_request"]-r["decision"],held=holder,
                handoff=r["running"]-r["permit_request"]-holder,
                envelope=r["envelope_end"]-r["sign_start"],block=r["block_ns"],
                exclusive=r["seal"]-r["running"],inclusive=r["seal"]-first,
                relay_wait=r["relay_wait_ns"],fetch=r["relay"]["fetch_ns"],
                proof=r["relay"]["verify_ns"],relay=r["verified"]-r["seal"],sign=r["sign_ns"],
                verify=r["verify_ns"],journal=r["journal_ns"],seal_write=r["seal_write_ns"],
                seal_fetch=r["seal_fetch_ns"],runnable=r["producer_runnable_ns"],
                through_relay_runnable=r["through_relay_runnable_ns"])


def calculate(arm,rows,paid,offers,step):
    cutoff = offers[-1]["due_ns"]+step
    costs = arm["resources"]
    backlog = [sum(x["offer"]["due_ns"]<t<x["verified"] for x in paid) for t in range(step,cutoff+1,step)]
    timely = sum(x["verified"]<=min(cutoff,x["offer"]["due_ns"]+10*S) for x in paid)
    require(costs["wall_ns"]>=cutoff and costs["wall_ns"]>=max(x["verified"] for x in paid)
            and arm["total_cpu_ns"]>=costs["cpu_ns"]+arm["recovery_cpu_ns"],"excluded work")
    metrics = [components(r,rows) for r in rows]
    phases = {}
    for phase in ("all",*sorted({r["phase"] for r in rows})):
        subset = [m for m,r in zip(metrics,rows) if phase in ("all",r["phase"])]
        phases[phase] = {k:q([m[k] for m in subset]) for k in metrics[0]}
    job = {key:q([x["verified"]-x["offer"]["due_ns"] for x in paid if key in ("all",x["offer"]["route"])])
           for key in ["all",*sorted({e["route"] for e in offers})]}
    flags = dict(job=job["all"]["maximum"]>10*S,late=bool(backlog[-1]),
                 growth=max(backlog)>backlog[0] or sum((2*i-len(backlog)+1)*p for i,p in enumerate(backlog))>0,
                 recovery=arm["recovery_ns"]>30*S,block=phases["all"]["block"]["maximum"]>LIMIT,
                 inclusive=phases["all"]["inclusive"]["maximum"]>LIMIT)
    result = dict(offered=len(offers),confirmed=len(paid),on_time=timely,rate=timely*S/cutoff,
                  backlog=backlog,after_drain=0,drain_ns=max(0,max(x["verified"] for x in paid)-cutoff),
                  service_per=costs["cpu_ns"]/timely if timely else None,
                  full_per=arm["total_cpu_ns"]/timely if timely else None,
                  recovery_ns=arm["recovery_ns"],job_ns=job,blocks=len(rows),
                  pairs=sum(len(r["jobs"])==2 for r in rows),
                  misses={k+"_ns":sum(m[k]>LIMIT for m in metrics) for k in ("block","inclusive")},
                  flags=[k for k,v in flags.items() if v])
    return result,phases,metrics


def comparison(results):
    (a,ax),(z,zx) = results["A"],results["B"]
    flags = list(z["flags"])
    for k in ("service_per","full_per"):
        if not a[k] or not z[k] or z[k]>=a[k]:
            flags.append(k)
    if z["recovery_ns"]>a["recovery_ns"]:
        flags.append("recovery_regression")
    for key,x,y in (("job",a["job_ns"]["all"],z["job_ns"]["all"]),
                    ("block_ns",ax["all"]["block"],zx["all"]["block"]),
                    ("inclusive_ns",ax["all"]["inclusive"],zx["all"]["inclusive"])):
        flags.extend(key+"_"+p for p in ("p95","p99","maximum") if y[p]>x[p])
    return flags


def compact(label,arm,s,phases):
    costs = arm["resources"]
    table = dict(arm=label,confirmed=s["confirmed"],on_time=s["on_time"],rate=s["rate"],
                 pairs=s["pairs"],blocks=s["blocks"],block_misses=s["misses"]["block_ns"],
                 inclusive_misses=s["misses"]["inclusive_ns"],peak_pending=max(s["backlog"]),
                 cutoff=s["backlog"][-1],after_drain=s["after_drain"],drain_s=s["drain_ns"]/S,
                 service_s=costs["cpu_ns"]/S,full_s=arm["total_cpu_ns"]/S,
                 service_per_s=s["service_per"]/S if s["service_per"] else None,
                 full_per_s=s["full_per"]/S if s["full_per"] else None,
                 cold_s=arm["recovery_ns"]/S,cold_cpu_s=arm["recovery_cpu_ns"]/S,
                 relay_bytes=costs["relay_bytes"],storage_bytes=costs["storage_growth_bytes"],
                 journal_count=costs["journal_count"],journal_bytes=costs["journal_bytes"],
                 backup_bytes=costs["backup_bytes"],rss_kib=costs["rss_kib"],flags=" ".join(s["flags"]))
    for k in ("queue","exclusive","inclusive","block","actor","held","runnable","relay"):
        for p in ("p95","p99","maximum"):
            table[k+"_"+p+"_ms"] = phases["all"][k][p]/1e6
    for route in ("all","local","cross"):
        for p in ("p95","p99","maximum"):
            table["job_"+route+"_"+p+"_s"] = s["job_ns"][route][p]/S if route in s["job_ns"] else None
    return dict(table,**arm["history"])


def skew_timing(rows,paid):
    result = {}
    for role,count in (("concentrated",3),("opposite",1)):
        offered = Counter((x["offer"]["due_ns"],x["offer"]["src"]) for x in paid)
        group = [x for x in paid if offered[x["offer"]["due_ns"],x["offer"]["src"]]==count]
        names = {x["offer"]["id"] for x in group}
        subset = [r for r in rows if r["jobs"][0] in names]
        result[role] = dict(payout_ns=q([x["verified"]-x["offer"]["due_ns"] for x in group]),
                            queue_ns=q([r["running"]-min(i["ready"] for i in r["items"]) for r in subset]),
                            pairs=sum(len(r["jobs"])==2 for r in subset),blocks=len(subset),
                            misses=sum(r["seal"]-min(i["ready"] for i in r["items"])>LIMIT for r in subset))
    return result


def write_csv(path,rows):
    with path.open("w",newline="") as f:
        out = csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def check_controls(raw):
    """Ensure a shifted offer, lost wait or unverifiable payout cannot earn credit."""
    from copy import deepcopy
    from unittest.mock import patch
    source = raw/"sparse1-A"
    read_json = prior.read
    document = read_json(source/"tick-0.json")

    def corrupt(field):
        lane = deepcopy(document)
        rows,paid = lane[0]
        if field=="scheduled":
            paid[0]["offer"]["due_ns"] += 1
        if field=="dependency":
            rows[1]["items"][0]["ready"] += 1
        if field=="terminal":
            paid[0]["verified"] -= 1
        if field=="repeat":
            paid.append(paid[0])
        if field=="item_offer":
            rows[0]["items"][0]["offer"] += 1
        if field=="dual":
            rows[0]["relay"]["check_"+sorted(ledger.PQ_ONLY_ALGORITHMS)[-1]] = 0
        if field=="collection":
            rows[0]["collection_ns"] += 1
        if field=="block":
            rows[-1]["block_ns"] += rows[-1]["seal"]
        if field=="provider":
            rows[2]["relay"]["fallback"] = True
        return lane
    rejected = []
    for field in ("scheduled","dependency","terminal","repeat","item_offer","dual","collection","block","provider"):
        bad = corrupt(field)
        with patch.object(prior,"read",lambda p:bad if p.name=="tick-0.json" else read_json(p)):
            try:
                raw_rows(source,"sparse1","A")
            except ledger.LedgerError:
                rejected.append(field)
            else:
                raise AssertionError("accepted altered "+field)
    return rejected


def examine(raw,destination,history=None,only=None):
    results,stages,delays,legacy,misses,adverse = [],[],[],{},[],[]
    comparisons,skew,signed,events = {},{},[],[]
    def native(path,arm,fun):
        if history and (not only or path in only):
            require(arm["history"]["name"]==path and Path(path).name==path,"wrong archive identifier")
            signed.append(fun())

    with TemporaryDirectory() as scratch:
        original = Path(scratch)
        prior.unpack(prior.ROOT/"measurements.zip",original)
        for key in ("archived","fresh"):
            samples = []
            for profile in LONG:
                root = original/profile if key=="archived" else raw/("repro-"+profile)
                arm,items = old_samples(root,profile)
                for item in items:
                    if item["inclusive"]>LIMIT or item["block"]>LIMIT:
                        adverse.append(dict(series=key,profile=profile,**item))
                samples.extend(items)
                legacy[key+"-"+profile] = dict(**historical_summary(items),history=arm["history"],
                    job_ns=arm["score"]["scheduled_ns"],recovery_ns=arm["recovery_ns"],extra=arm["extra"])
                if key=="fresh":
                    path = profile+"-parallel-2.zip"
                    native(path,arm,lambda:prior.signed(history/path,arm))
            legacy[key] = historical_summary(samples)
    require(legacy["archived"]["misses"]==15 and legacy["archived"]["block_misses"]==0,
            "changed historical misses")
    logged = prior.read(raw/"comparisons.json")
    for profile,modes in ORDER.items():
        if profile not in logged:
            continue
        summary = {}
        for mode in modes:
            label = profile+"-"+mode
            root = raw/label
            data = raw_rows(root,profile,mode)
            arm,rows,paid,offers,step = data
            path = label+".zip"
            native(path,arm,lambda:receipt(arm,history,offers,rows,paid))
            s,phases,metrics = calculate(*data)
            stored = prior.read(root/"score.json")
            require(all(stored[k]==v for k,v in s.items()),"changed score")
            for phase,stats in phases.items():
                for key in ("queue","block","inclusive","actor","runnable","collection"):
                    require(stored["stages"][phase][key+"_ns"]==stats[key],"changed tail")
                for metric,values in stats.items():
                    stages.append(dict(arm=label,phase=phase,metric=metric,**values))
            for r,m in zip(rows,metrics,strict=True):
                event = dict(arm=label,slot=r["slot"],wave=r["wave"],phase=r["phase"],height=r["height"],
                             width=len(r["jobs"]),depth=r["depth"],helper=r["helper"],
                             fallback=r["relay"]["fallback"],**m)
                require(m["queue"]==sum(m[k] for k in ("same_pool_work","same_pool_proof","dispatch_other",
                                                        "prepare","held","handoff")),"missing queue time")
                delays.append(event)
                if m["block"]>LIMIT or m["inclusive"]>LIMIT:
                    misses.append(event)
            for x in paid:
                e = x["offer"]
                events.append(dict(arm=label,job=e["id"],src=e["src"],dst=e["dst"],route=e["route"],
                                   offer_ns=e["due_ns"],verified_ns=x["verified"],
                                   job_ns=x["verified"]-e["due_ns"],receipt=x["receipt"]))
            if profile=="skew":
                skew[mode] = skew_timing(rows,paid)
            summary[mode] = (s,phases)
            results.append(compact(label,arm,s,phases))
        comparisons[profile] = comparison(summary)
    require(comparisons==logged,"comparison flags differ")
    allowed = ("service_per","full_per","block","job","late","growth","inclusive","recovery","recovery_regression")
    blocked = any(f in allowed for f in comparisons["busy"])
    require(set(comparisons)==set(ORDER).difference(LONG if blocked else ()),"incomplete or ineligible series")
    require(not only or set(only)=={x["archive"]["name"] for x in signed},"unknown signed history")
    if destination:
        destination.mkdir(parents=True,exist_ok=True)
        for key,rows in (("results",results),("phases-ns",stages),("attribution-ns",delays),
                         ("payouts",events),("old-misses-ns",adverse)):
            write_csv(destination/(key+".csv"),rows)
        for key,data in (("legacy",legacy),("flags",comparisons),("skew",skew),("misses-ns",misses)):
            (destination/(key+".json")).write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    return dict(refusals=check_controls(raw),verified_arms=len(results)+3,archived_misses=legacy["archived"]["misses"],
                fresh_original_misses=legacy["fresh"]["misses"],new_payouts=len(events),
                new_stages=len(delays),inclusive_misses=sum(x["inclusive"]>LIMIT for x in delays),
                block_misses=sum(x["block"]>LIMIT for x in delays),flags=comparisons,
                signed=signed,live_credit=0)


def unpack(target):
    import re
    pattern = (r"(comparisons\.json|repro-(control|extended[12])/parallel-2(-wave[0-9]{1,2})?\.json|"
               r"(sparse[123]|busy|skew|control|extended[12])-[ABC]/(plan|result|score|tick-[0-9]{1,2})\.json)")
    with ZipFile(ROOT/"measurements.zip") as z:
        require(len(z.infolist())<=500 and sum(i.file_size for i in z.infolist())<32*1024**2,"zip size")
        for name in z.namelist():
            require(re.fullmatch(pattern,name),"unexpected record")
            path = target/name
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as f:
                f.write(z.read(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel",type=Path)
    parser.add_argument("--inventory",required=True)
    parser.add_argument("--histories",type=Path)
    parser.add_argument("--only",nargs="+")
    args = parser.parse_args()
    require(prior.sha(ROOT/"inventory.json")==args.inventory,"incorrect inventory")
    for name,pin in prior.read(ROOT/"inventory.json").items():
        require(Path(name).name==name and prior.sha(ROOT/name)==pin,"altered evidence")
    from contextlib import redirect_stdout
    with TemporaryDirectory() as t, redirect_stdout(sys.stderr):
        old.useful_regression.check(args.wheel,OLD)
        root = Path(t)
        unpack(root)
        result = examine(root,root/"derived",args.histories,args.only)
        for path in (root/"derived").iterdir():
            require(prior.sha(path)==prior.sha(ROOT/path.name),"different derived measurements")
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
