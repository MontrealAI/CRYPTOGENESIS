"""Register precisely one successor to a verified single-host TEST result."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exact_ladder as exact
from exact_ladder import require
import host_ladder
import ladder_index
import successor_capacity as previous
import route_stage


def request():
    data = json.loads((HERE/"exact-request.json").read_bytes())
    exact.live_request(data)
    if data["target"] == 250:
        require(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "wrong recovery attempt")
        exact.recovery_ref(os.environ["GITHUB_REF_NAME"],int(os.environ["GITHUB_RUN_ID"]))
    return data


def preflight(req, original, verified, dest):
    """Use the prior inventory and signed replay pins authenticated before ref creation."""
    if req["target"] == 250:
        import recover250
        import combined_250
        projection = combined_250.price(recover250.from_archives(original.parent,original))
    else:
        projection = previous.from_verified(original,verified=verified,**req["previous"])
    stage = original if req["target"] == 250 else original / ("stage-" + str(req["previous"]["n"]))
    require((stage/"profile-samples.jsonl.gz").stat().st_size > 0 and
            previous.read(stage/"profile-summary.json").get("safety_stop") is None,
            "missing measured samples or aborted predecessor")
    sha, tree = subprocess.check_output(["git","show","-s","--format=%H %T","HEAD"],text=True).split()
    require(sha == os.environ["GITHUB_SHA"], "unregistered source")
    host = route_stage.host_plan(req,original,projection,dest.parent)
    plan = exact.budget(req,projection,host,sha,tree)
    with dest.open("x") as stream:
        json.dump(plan,stream,sort_keys=True,indent=2,allow_nan=False)
    print(json.dumps(plan,sort_keys=True))
    return plan


def cutover(snapshot, directory):
    """Build an unarmed request from authenticated public exports. No launch authority."""
    import legacy_cutover
    result = legacy_cutover.boundary(snapshot,directory)
    require(result["boundary_clear"] is True and result["next_candidate"] == 256
            and result["plan_sha256"] == exact.FIRST["host_pin"], "unconfirmed cutover")
    req = dict(target=256,policy=exact.POLICY,
               previous=dict(exact.FIRST,inventory_pin=result["inventory_sha256"],
                             verified_pin=result["verified_sha256"]))
    exact.registration(req)
    return req


def main():
    require(sys.flags.isolated and __debug__, "isolated installed preflight only")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["inputs","plan","check","cutover"])
    parser.add_argument("--snapshot",type=Path)
    parser.add_argument("--evidence",type=Path)
    args = parser.parse_args()
    if args.mode == "cutover":
        require(args.snapshot and args.evidence, "need authenticated snapshot and original exports")
        print(json.dumps(cutover(json.loads(args.snapshot.read_bytes()),args.evidence),sort_keys=True,indent=2))
        return
    req = request()
    stage = exact.registration(req)
    n = stage["operators"]
    if args.mode == "inputs":
        record = route_stage.registered(req)
        require(re.fullmatch(rf"research/docket-184-exact-{n}-a[1-9][0-9]*", os.environ["GITHUB_REF_NAME"])
                and os.environ["GITHUB_RUN_ATTEMPT"] == "1", "wrong branch or attempt")
        for k,v in dict(N=n,EPOCHS=stage["epochs"],PRIOR=req["previous"]["n"],
                        PRIOR_RUN=req["previous"]["run"],
                        PRIOR_REPLAY=record.get("repair",{}).get("run",req["previous"]["run"])).items():
            print(f"{k}={v}")
    elif args.mode == "plan":
        root = Path(os.environ["RUNNER_TEMP"])
        dest = Path("scale-public/host.json")
        plan = preflight(req,root/"prior",root/"prior-replay/verified.json",dest)
        pin = ladder_index.digest(dest)
        with open(os.environ["GITHUB_OUTPUT"],"a") as out:
            print(f"plan={pin}",file=out)
        require(not plan["hold"],"HOLD "+", ".join(plan["hold"]))
        exact.validate(plan,n,plan["source"],plan["tree"])
        with open(os.environ["GITHUB_ENV"],"a") as out:
            print(f"PLAN_SHA256={pin}",f"EXACT_N={n}",f"SCALE_STOP_AT={plan['host']['stop_at']}",sep="\n",file=out)
    else:
        path = Path("downloaded/host.json")
        p = previous.read(path,os.environ["PLAN"])
        tree = subprocess.check_output(["git","rev-parse","HEAD^{tree}"],text=True).strip()
        exact.validate(p,n,os.environ["GITHUB_SHA"],tree)
        require(p["request"] == req and p["host"]["run"] == int(os.environ["GITHUB_RUN_ID"]),
                "wrong stage authorization or host")
        route_stage.check_reader(p,path.parent,True)


if __name__ == "__main__":
    main()
