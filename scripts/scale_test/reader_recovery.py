"""Offline rendering for the one 250-a3 reader only. Never create a ref or start a job."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import exact_ladder as exact
from exact_ladder import require
import legacy_cutover as lc
import route_stage as route
import successor_capacity as prior

RUN = 49030351092
PRODUCER = 150812608997
SOURCE = "439d33f6523276afc993f60080967ae249e5d098"
TREE = "5f1485a9e4c0129fb79aeffeac748c670de98084"
HOST = "967c1a3175854979499b2610e12e474e5ffd41eefc861a124074468d99283b73"
DRAW = "17b1a82e7019d7f619ddcb8bc8adf263799bac9d65b051011f6ebb1066fa5c5a"
REF = "research/docket-184-recheck-250-r1"
BASE = dict(n=250,run=RUN,source=SOURCE,tree=TREE,host_pin=HOST)


def origin(snapshot,folder):
    r = snapshot["run"]
    jobs = lc.unique(snapshot["jobs"],"name")
    require(r["id"]==RUN and r["workflow_id"]==lc.WORKFLOW and r["head_sha"]==SOURCE
            and r["head_commit"]["tree_id"]==TREE and r["head_branch"]==exact.RECOVERY_REF
            and r["run_attempt"]==1 and r["conclusion"]=="failure" and r["status"]=="completed"
            and r["event"]=="push" and r["repository"]["id"]==1478386594 and r["repository"]["private"] is False
            and set(jobs)=={"produce","replay"} and jobs["produce"]["id"]==PRODUCER
            and jobs["produce"]["conclusion"]=="success" and jobs["replay"]["conclusion"]=="failure"
            and all(j["status"]=="completed" and j["run_attempt"]==1 and j["head_sha"]==SOURCE
                    and j["run_id"]==RUN for j in jobs.values()), "no terminal producer pass and reader failure")
    failed = [s["name"] for s in jobs["replay"]["steps"] if s["conclusion"]=="failure"]
    require(failed==[lc.REPLAY[2]],"not the reader step")
    detail=(folder/"original-replay.log").read_text(encoding="utf-8-sig")
    require("receipt_bridge.py" in detail and "independent replay mismatch for reconciliation.json" in detail,
            "require demonstrated streamed reconciliation mismatch")
    p=(folder/"producer.log").read_text(encoding="utf-8-sig")
    require(re.findall(r"Pre-worker TEST draw SHA-256 ([0-9a-f]{64}) scheduled=250 duties=1578",p)==[DRAW],
            "changed preworker draw")
    pins={k:lc.log_pin(p,rf"(?:^|\s){k}=([0-9a-f]{{64}})\s*$") for k in ("index","subsets","route_pin")}
    arts=lc.unique(snapshot["artifacts"],"name")
    plan=lc.one(folder/"host.zip",arts["host-250-"+HOST],"host.json",HOST)
    exact.validate(plan,250,SOURCE,TREE)
    meta=lc.one(folder/"stage.zip",arts[f"stage-250-{RUN}"],"route.json",pins["route_pin"])
    require(plan["host"]["run"]==RUN and meta["plan"]["inventory"]==pins["index"]
            and route.groups.group_pin(meta["plan"])==meta["pin"],"changed host or route")
    for group in meta["plan"]["groups"]:
        a=arts[group["name"]]
        require(a["digest"]=="sha256:"+group["sha256"] and a["size_in_bytes"]==group["bytes"]
                and not a["expired"] and a["workflow_run"]["id"]==RUN,"missing original group")
    return pins


def verify_repair(snapshot,folder,prev):
    pins=origin(snapshot,folder)
    require(all(prev[k]==v for k,v in BASE.items()) and pins["index"]==prev["inventory_pin"],"wrong predecessor")
    fixed=snapshot["repair"]
    r=fixed["run"]
    jobs=lc.unique(fixed["jobs"],"name")
    j=jobs["replay"]
    a,=fixed["artifacts"]
    require(r["id"]!=RUN and r["status"]=="completed" and r["conclusion"]=="success"
            and r["repository"]["id"]==1478386594 and r["repository"]["private"] is False
            and r["workflow_id"]==lc.WORKFLOW and r["event"]=="push" and r["run_attempt"]==1
            and r["head_sha"]==fixed["registered_source"] and r["head_commit"]["tree_id"]==fixed["registered_tree"]
            and r["head_branch"]==REF and set(jobs)=={"produce","replay"}
            and jobs["produce"]["conclusion"]=="skipped" and j["labels"]==["ubuntu-24.04"]
            and j["head_sha"]==r["head_sha"] and j["run_attempt"]==1 and j["head_branch"]==REF
            and j["run_id"]==r["id"] and j["conclusion"]=="success"
            and j["started_at"]>=max(old["completed_at"] for old in snapshot["jobs"])
            and a["name"]==f"verified-250-{RUN}" and not a["expired"]
            and a["workflow_run"]["id"]==r["id"] and a["workflow_run"]["head_sha"]==r["head_sha"]
            and a["workflow_run"]["head_branch"]==REF
            and a["workflow_run"]["repository_id"]==a["workflow_run"]["head_repository_id"]==1478386594,
            "unregistered or overlapping reader repair")
    return dict(run=r["id"],job=j["id"],source=r["head_sha"],tree=r["head_commit"]["tree_id"],
                original_reader_sha256=sha256((folder/"original-replay.log").read_bytes()).hexdigest())


def render(src,pins):
    require(set(pins)=={"index","route_pin","subsets"} and all(
            re.fullmatch("[0-9a-f]{64}",v) for v in pins.values()),"incomplete original pins")
    src=src.replace("research/docket-184-exact-*-a*",REF).replace("github.event.created &&","false && github.event.created &&")
    left,right=src.split("\n  replay:\n")
    right=right.replace("if: github.run_attempt == 1",
        "if: always() && needs.produce.result == 'skipped' && github.run_attempt == 1 && github.event.created && github.repository == 'MontrealAI/CRYPTOGENESIS' && github.event.repository.private == false")
    for k,v in dict(pins,plan=HOST,draw=DRAW,route=pins["route_pin"]).items():
        right=right.replace("${{ needs.produce.outputs."+k+" }}", "'"+v+"'")
    right=right.replace("${{ github.run_id }}",str(RUN))
    for field in ("name: host-", "name: stage-", "pattern: 'test-group-"):
        require(right.count(field)==1,"unexpected download")
        right=right.replace(field,"github-token: ${{ github.token }}\n          run-id: '"+str(RUN)+"'\n          "+field)
    right=right.replace('scripts/scale_test/exact_controller.py inputs >> "$GITHUB_ENV"',
                        'scripts/scale_test/reader_recovery.py inputs >> "$GITHUB_ENV"')
    right=right.replace("route_stage.py reader","reader_recovery.py reader").replace(
        "exact_controller.py check","reader_recovery.py check")
    right=right.replace('do cmp "$path"', 'do [[ "$path" == scale-public/source-tree.txt ]] && continue; cmp "$path"')
    right=right.replace('echo "$PLAN  downloaded/host.json"', 'echo "'+SOURCE+' '+TREE+'" | cmp - downloaded/source-tree.txt\n          echo "$PLAN  downloaded/host.json"')
    right=right.replace('--source "$GITHUB_SHA" --tree "$(git rev-parse HEAD^{tree})"', '--source '+SOURCE+' --tree '+TREE)
    require("needs.produce.outputs" not in right and "installed.sh" not in right
            and right.count("run-id: '")==3 and "false && github.event.created" in left,"unsafe repair template")
    return left+"\n  replay:\n"+right


def check(mode):
    import exact_controller
    require(os.environ["GITHUB_REF_NAME"]==REF and os.environ["GITHUB_JOB"]=="replay"
            and os.environ["GITHUB_RUN_ATTEMPT"]=="1" and int(os.environ["GITHUB_RUN_ID"])!=RUN
            and os.environ["PLAN"]==HOST and os.environ["DRAW"]==DRAW,"wrong repair")
    req=exact_controller.request()
    route.registered(req)
    if mode=="inputs":
        print("N=250")
        return
    restored=mode=="check"
    require(mode in ("reader","check"),"unknown reader mode")
    root=Path("downloaded") if restored else Path(os.environ["RUNNER_TEMP"])/"admission"
    plan=prior.read(root/"host.json",HOST)
    exact.validate(plan,250,SOURCE,TREE)
    require(plan["request"]==req,"wrong request")
    if not restored:
        os.environ["READER_START"]=str(route.clock("replay"))
        route.value("GITHUB_ENV","READER_START",os.environ["READER_START"])
    route.check_reader(plan,root,restored,producer_run=RUN)
    # Match the normal clean VM boundary used by grouped_history.durations.
    # Never emit a successful download boundary before admission or on HOLD.
    if not restored:
        route.stamp("reader-end")


if __name__=="__main__":
    require(sys.flags.isolated and __debug__,"isolated reader only")
    if sys.argv[1]=="render":
        pins=origin(prior.read(Path(sys.argv[2])),Path(sys.argv[3]))
        sys.stdout.write(render(route.WORKFLOW.read_text(),pins))
    else:
        check(sys.argv[1])
