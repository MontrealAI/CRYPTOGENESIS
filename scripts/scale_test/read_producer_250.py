"""Read-only grouped producer evidence for the registered 250 a3 TEST run.

The qualification reader requires a successful producer and clean job. This
separate diagnostic can inspect the sealed prefix even after a producer stop.
It cannot arm, dispatch, resume, register a successor or grant scale credit.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import subprocess
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import exact_ladder as exact
from exact_ladder import require
import ladder_index
import legacy_cutover as lc
import reader_recovery as reg
import rotation_readback
import route_budget
import route_meter
import route_stage
import subset_replay

REPO=1478386594
HOST_ARTIFACT=16640771805
HOST_ZIP="33becefb63561f33952f4621da2d322b2c79b229444710985ff94706592426f8"


def source(snapshot):
    run=snapshot["run"]
    jobs=lc.unique(snapshot["jobs"],"name")
    job=jobs["produce"]
    require(run["id"]==job["run_id"]==reg.RUN and job["id"]==reg.PRODUCER
            and run["workflow_id"]==lc.WORKFLOW and run["event"]=="push"
            and run["repository"]["id"]==REPO and run["repository"]["private"] is False
            and run["head_commit"]["tree_id"]==reg.TREE
            and run["head_sha"]==job["head_sha"]==reg.SOURCE
            and run["head_branch"]==job["head_branch"]==exact.RECOVERY_REF
            and run["run_attempt"]==job["run_attempt"]==1 and job["labels"]==["ubuntu-24.04"],
            "different producer or run")
    require(job["status"]=="completed" and job["conclusion"] in ("success","failure","timed_out","cancelled"),
            "producer still active or never started")
    steps=sorted(job["steps"],key=lambda step:step["number"])
    campaign,=[s for s in steps if s["name"]==lc.CAMPAIGN]
    require(campaign["started_at"] and campaign["conclusion"] in ("success","failure","timed_out","cancelled"),
            "campaign never ran")
    return dict(job=job["id"],conclusion=job["conclusion"],campaign=campaign["conclusion"],
                first_unsuccessful_step=next((s["name"] for s in steps
                    if s["conclusion"] not in ("success","skipped")),None))


def pins(log):
    draws=re.findall(r"Pre-worker TEST draw SHA-256 ([0-9a-f]{64}) scheduled=250 duties=1578",log)
    require(draws==[reg.DRAW],"missing, changed or repeated draw")
    found={k:lc.log_pin(log,rf"(?:^|\s){k}=([0-9a-f]{{64}})\s*$") for k in ("index","route_pin")}
    # A stopped campaign may have sealed an inventory before its independent
    # subset manifest could be exported. Never invent a missing external pin.
    subset=re.findall(r"(?:^|\s)subsets=([0-9a-f]{64})\s*$",log,re.M)
    require(len(subset)<=1,"ambiguous subset pin")
    return dict(found,subsets=subset[0] if subset else None)


def catalog(snapshot,folder):
    observed=source(snapshot)
    raw=(folder/"producer.log").read_bytes()
    links=pins(raw.decode("utf-8-sig"))
    arts=lc.unique(snapshot["artifacts"],"name")
    lc.unique(snapshot["artifacts"],"id")
    def artifact(name):
        a=arts[name]
        w=a["workflow_run"]
        require(not a["expired"] and w["id"]==reg.RUN and w["head_sha"]==reg.SOURCE
                and w["head_branch"]==exact.RECOVERY_REF and w["repository_id"]==w["head_repository_id"]==REPO,
                "wrong producer artifact")
        return a
    host=artifact("host-250-"+reg.HOST)
    require(host["id"]==HOST_ARTIFACT and host["digest"]=="sha256:"+HOST_ZIP,"unregistered host archive")
    plan=lc.one(folder/"host.zip",host,"host.json",reg.HOST)
    exact.validate(plan,250,reg.SOURCE,reg.TREE)
    require(plan["host"]["run"]==reg.RUN and plan["host"]["attempt"]==1,"host run mismatch")
    receipt=lc.one(folder/"stage.zip",artifact(f"stage-250-{reg.RUN}"),"route.json",links["route_pin"])
    group=receipt["plan"]
    cfg=plan["host"]["route"]["geometry"]
    rows=group["groups"]
    require(route_stage.groups.group_pin(group)==receipt["pin"] and group["inventory"]==links["index"]
            and group["payload_bytes"]==cfg["payload_bytes"] and 0<len(rows)<=group["slots"]==cfg["slots"]
            and {n for n in arts if n.startswith("test-group-")}=={r["name"] for r in rows},
            "changed group index")
    objects=[]
    for i,row in enumerate(rows):
        a=artifact(row["name"])
        require(row["name"]==f"test-group-{i:06d}.zip" and a["size_in_bytes"]==row["bytes"]
                and 0<row["bytes"]<=cfg["payload_bytes"] and a["digest"]=="sha256:"+row["sha256"],
                "group digest or size mismatch")
        objects.append(dict(id=a["id"],name=row["name"],bytes=row["bytes"],sha256=row["sha256"]))
    return dict(scope="250 a3 producer only",qualification_credit=False,decision="HOLD",
                run=reg.RUN,source=reg.SOURCE,tree=reg.TREE,host=reg.HOST,draw=reg.DRAW,**observed,
                producer_log_sha256=sha256(raw).hexdigest(),pins=links,objects=objects,
                wire_bytes=sum(x["bytes"] for x in objects),stream_bytes=receipt["stream"]["stream_bytes"]),receipt


def classify(rotation):
    if rotation["certificate"] is not None:
        return "certified with full report" if rotation["complete_report"] else "certified without full report"
    diagnostic=rotation["timeout_observation"]
    if diagnostic and diagnostic["certificate"] is not None:
        return "certified outside the collected prefix, full report unproved"
    return "no verified certificate in retained evidence"


def verify(snapshot,folder,*,replay=False,readers=1):
    result,receipt=catalog(snapshot,folder)
    disk=dict(free_bytes=route_meter.free(folder))
    # The downloaded groups are already charged on disk. During replay remove
    # temporary transport parts before restoring the independent subset pool.
    fit=route_budget.transfer_fit(disk,"restore" if replay else "fetch",result["wire_bytes"],result["stream_bytes"])
    result["transfer_fit"]=fit
    if not replay or fit["missing_bytes"]:
        return result
    links=result["pins"]
    with TemporaryDirectory(dir=folder) as tmp:
        root=Path(tmp)/"public"
        with TemporaryDirectory(dir=tmp) as transit:
            result["restore"]=route_stage.restore(folder/"groups",Path(transit)/"parts",root,receipt,links["index"])
        registration=dict(reg.BASE,inventory_pin=links["index"])
        rotation=rotation_readback.first_rotation(root,registration,reg.DRAW)
        result.update(first_rotation=rotation,h494=classify(rotation))
        native=root/"stage-250"/"native"
        manifest=native/subset_replay.FOLDER/"manifest.json"
        if (native/"adverse-subsets").is_dir():
            # a3 stopped with an incomplete retention audit. The adverse
            # manifest is authenticated through the original sealed inventory.
            require(links["subsets"] is None and not manifest.exists(),"mixed successful and adverse receipts")
            with route_meter.sample(folder,"adverse_replay") as usage:
                # Keep forked readers out of the meter thread.
                scanner=Path(__file__).with_name("adverse_seals.py")
                observed=json.loads(subprocess.check_output([sys.executable,"-IB",str(scanner),str(root),str(readers)]))
                raw=subprocess.check_output([sys.executable,"-IB",str(Path(__file__).with_name("audit_duties.py")),str(native)])
                duties=json.loads(raw)
                require(duties["checkpoint"]==observed["collected"],"duty and variant readers disagree")
                require(ladder_index.index(root,links["index"])==links["index"],"public evidence changed")
            result.update(adverse=observed,adverse_sha256=sha256((json.dumps(observed,sort_keys=True)+"\n").encode()).hexdigest(),
                          duty_sha256=sha256(raw).hexdigest(),duties=duties["counts"],
                          distinct={k:len(v) for k,v in duties["duty_identities"].items()},
                          queued_17=duties["queued_17_test"],handoff=duties["handoff"],adverse_staging=usage)
            return result
        if links["subsets"] is None or not manifest.is_file():
            result.update(subsets=None,subset_issue="missing external subset pin or manifest")
            return result
        data=route_stage.prior.read(manifest,links["subsets"])
        require(type(data["complete"]) is bool,"invalid completion marker")
        partial=not data["complete"]
        size=route_budget.units(data["bytes"])
        policy=exact.POLICY["capacity"]
        free=route_meter.free(folder)
        floor=max(fit["os_floor"],(free*policy["storage_headroom_percent"]+99)//100)
        unit=os.statvfs(tmp).f_frsize
        objects=[route_budget.units(n) for _,n in data["objects"]]
        require(sum(objects)==size,"wrong subset geometry")
        allocated=sum((n+unit-1)//unit*unit for n in objects)
        needed=(allocated*(100+policy["projection_margin_percent"])+99)//100
        result["subset_space"]=dict(measured_free=free,logical_bytes=size,rounded_bytes=allocated,with_margin=needed,
                                    reserve=floor,missing_bytes=max(0,needed+floor-free))
        if result["subset_space"]["missing_bytes"]:
            return result
        pool=Path(tmp)/"pool"
        with route_meter.sample(folder,"subset_readback") as usage:
            subset_replay.restore(native,links["subsets"],pool,partial=partial)
            verified=subset_replay.verify_pool(native,pool,partial=partial)
        result.update(subsets=verified,subset_staging=usage)
        require(ladder_index.index(root,links["index"])==links["index"],"public inputs changed")
    return result


if __name__=="__main__":
    require(sys.flags.isolated and __debug__,"use installed isolated Python")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--replay",action="store_true")
    parser.add_argument("--readers",type=int,default=1,help="admitted local verification CPUs, including parent")
    args=parser.parse_args()
    answer=verify(route_stage.prior.read(args.snapshot),args.folder,replay=args.replay,readers=args.readers)
    print(json.dumps(answer,sort_keys=True,allow_nan=False))
