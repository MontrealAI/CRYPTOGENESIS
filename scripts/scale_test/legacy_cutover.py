"""Read-only evidence boundary for the one pre-registered TEST run on #184.

Use current authenticated GitHub records. Never changes a ref, run, or reservation.
A clean boundary permits consideration of a fresh 256 plan only.
"""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import successor_capacity as predecessor

RUN = 49015875901
WORKFLOW = 451445568
PRODUCER = 150765741671
SOURCE = "09bb59d284a8f2a72590a03607644802d57d142d"
TREE = "599bb3a310fc1d939534b5defa34926d25db9fac"
BRANCH = "research/docket-184-host-ladder-250-a1"
HOST = 16635021031
HOST_BYTES = 1203
HOST_ZIP = "505acc19e7ac4d828bba9db80856ea5d6b23f5a867e1957b3646187466772211"
PLAN = "d31023b3d912c9c6d7387bd35639866a5063c5e797702fb0236524486bce7008"
HOST_NAME = "host-250-cpu-4-pssKiB-13464826-free-90507620352-proof-49503951642-" + PLAN
STAGE = f"stage-250-{RUN}"
VERIFIED = f"verified-250-{RUN}"
CAMPAIGN = "One installed chain through paid retirement and final settlement"
NAMES = {f"{verb}{n}" for n in (250, 500, 1000) for verb in ("run", "replay")}
BUILD = "Qualify runner and verifier and match the sealed 922-file install"
PRODUCE = [BUILD, "Measure net resources and register full stage",
           "Preserve immutable host envelope before startup", CAMPAIGN,
           "Seal complete or adverse public inventory",
           "Preserve every public proof and runtime sample even on failure"]
REPLAY = [BUILD, "Retrieve full stage on an independent clean VM without signer state",
          "Verify all bytes and replay sealed TEST chain and every certificate subset",
          "Retain verified disposition"]


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def unique(rows, key):
    table = {row[key]: row for row in rows}
    require(len(table) == len(rows), f"duplicate {key}")
    return table


def record(snapshot):
    """GitHub Actions API fields shared with the GitHub connector.

    Its compact run schema lacks attempt/head. Job ID, pinned workflow's
    run_attempt == 1 guards and the artifact workflow_run also bind these.
    """
    r = snapshot["run"]
    require(r["id"] == RUN and r["workflow_id"] == WORKFLOW and r["run_number"] == 1
            and r["name"] == "Docket 184 measured single-host TEST ladder"
            and r.get("run_attempt", 1) == 1 and r.get("event", "push") == "push"
            and r.get("head_sha", SOURCE) == SOURCE and r.get("head_branch", BRANCH) == BRANCH,
            "wrong controller or attempt")
    jobs = unique(snapshot["jobs"], "name")
    unique(snapshot["jobs"], "id")
    require(jobs.keys() <= NAMES and jobs["run250"]["id"] == PRODUCER, "wrong job set")
    for job in jobs.values():
        require(job["run_id"] == RUN and job.get("run_attempt", 1) == 1
                and job.get("head_sha", SOURCE) == SOURCE, "foreign or repeated job")
    artifacts = unique(snapshot["artifacts"], "name")
    unique(snapshot["artifacts"], "id")
    for a in artifacts.values():
        w = a["workflow_run"]
        require(w["id"] == RUN and w["head_sha"] == SOURCE and w["head_branch"] == BRANCH
                and w["repository_id"] == w["head_repository_id"] == 1478386594,
                "wrong artifact provenance")
    host = artifacts[HOST_NAME]
    require(host["id"] == HOST and host["size_in_bytes"] == HOST_BYTES and host["digest"] == "sha256:"+HOST_ZIP,
            "unrecognized 250 plan")
    return jobs, artifacts


def phase(job):
    """Never assume a queued job ran or its worker population was active."""
    if not job:
        return "not observed"
    if job["conclusion"] == "skipped":
        return "skipped"
    steps = unique(job.get("steps") or [], "number")
    work = steps.get(8)
    if work and work["name"] == CAMPAIGN and work["status"] == "in_progress":
        return "campaign command running"
    if work and work["name"] == CAMPAIGN and work["conclusion"] in ("success", "failure"):
        return "campaign command " + work["conclusion"]
    if work and work["name"] == CAMPAIGN and work["conclusion"] == "skipped":
        if steps.get(6, {}).get("conclusion") == "failure":
            return "host preflight failed, campaign skipped"
        return "campaign skipped"
    return "job observed, campaign start unconfirmed"


def status(snapshot):
    jobs, artifacts = record(snapshot)
    r = snapshot["run"]
    return dict(run=RUN, source=SOURCE, tree=TREE, status=r["status"], conclusion=r["conclusion"],
                jobs={name: dict(id=j["id"], status=j["status"], conclusion=j["conclusion"])
                      for name,j in jobs.items()},
                campaigns={str(n): phase(jobs.get(f"run{n}")) for n in (250,500,1000)},
                artifacts={name: {k:a[k] for k in ("id","size_in_bytes","digest")}
                           for name,a in artifacts.items()}, boundary_clear=False, launch_authorized=False)


def successful(j, expected):
    steps = unique(j["steps"], "number")
    require(j["status"] == "completed" and j["conclusion"] == "success"
            and all(s["status"] == "completed" and s["conclusion"] == "success" for s in steps.values())
            and [steps[i]["name"] for i in range(5,5+len(expected))] == expected,
            "incomplete 250 producer or independent replay")


def ended(snapshot):
    jobs, artifacts = record(snapshot)
    r = snapshot["run"]
    # A refusal of the legacy 500/1,000 preflight does not revoke a completed 250.
    require(r["status"] == "completed" and r["conclusion"] in ("success","failure")
            and all(j["status"] == "completed" and j["conclusion"] for j in jobs.values()),
            "legacy controller not safely terminal")
    require(set(jobs) == NAMES, "incomplete legacy job history")
    return passed250(snapshot)


def passed250(snapshot):
    """Review the h819 result independently of downstream status. No cutover."""
    jobs, artifacts = record(snapshot)
    require("replay250" in jobs, "independent replay pending")
    successful(jobs["run250"], PRODUCE)
    successful(jobs["replay250"], REPLAY)
    require(all(not a["expired"] and a["size_in_bytes"] > 0 and
                re.fullmatch(r"sha256:[a-f0-9]{64}", a["digest"])
                for a in (artifacts[k] for k in (HOST_NAME,STAGE,VERIFIED))),
            "missing original downloaded evidence")
    return artifacts


def zip_pin(path, artifact):
    require(path.stat().st_size == artifact["size_in_bytes"], "artifact size changed")
    with path.open("rb") as f:
        require("sha256:"+file_digest(f, "sha256").hexdigest() == artifact["digest"], "wrong ZIP digest")


def one(path, artifact, member, pin):
    zip_pin(path, artifact)
    with ZipFile(path) as z:
        require(z.namelist() == [member], "unrecognized artifact members")
        data = z.read(member)
    require(sha256(data).hexdigest() == pin, "inner file digest differs")
    return json.loads(data)


def host_plan(path, artifact):
    plan = one(path, artifact, "host.json", PLAN)
    predecessor.ladder.validate(plan, 250, SOURCE, TREE)
    require(plan["host"]["run"] == RUN, "wrong 250 host reservation")
    return plan


def log_pin(log, pattern):
    # Timestamps and formatting may precede actual shell output. Reject missing
    # values, multiple different values and echoed unexpanded shell commands.
    pins = set(re.findall(pattern, log, re.M))
    require(len(pins) == 1, "missing or ambiguous published SHA-256")
    return pins.pop()


def log_pins(producer, replay):
    return (log_pin(producer, r"(?:^|\s)index=([0-9a-f]{64})\s*$"),
            log_pin(producer, r"(?:^|\s)subsets=([0-9a-f]{64})\s*$"),
            log_pin(replay, r"(?:^|\s)([0-9a-f]{64})  verified\.json\s*$"))


def inventory(z, expected):
    files = unique([dict(name=i.filename, entry=i) for i in z.infolist() if not i.is_dir()], "name")
    data = z.read("inventory.json")
    require(sha256(data).hexdigest() == expected, "original public inventory hash mismatch")
    index = json.loads(data)
    require(files.keys() == (set(index) | {"inventory.json"}) and "inventory.json" not in index,
            "missing or extra public evidence")
    for name, (size, pin) in index.items():
        require(size == files[name]["entry"].file_size, "wrong public file length")
        with z.open(name) as f:
            require(file_digest(f, "sha256").hexdigest() == pin, "corrupt public evidence")
    return index


def verified_stage(z, plan, result, index_pin, subset_pin):
    index = inventory(z, index_pin)
    root = "stage-250/"
    native = root+"native/"
    pool = native+"proof-subsets/"
    receipt = json.loads(z.read(native+"verified-local-stage.json"))
    profile = json.loads(z.read(root+"profile-summary.json"))
    require(index["host.json"][1] == index[root+"stage-plan.json"][1] == PLAN
            and result["host_sha256"] == PLAN and result["source"] == SOURCE and result["tree"] == TREE
            and z.read("source-tree.txt").decode().split() == [SOURCE,TREE]
            and result["receipt_sha256"] == index[native+"verified-local-stage.json"][1]
            and result["subsets"]["manifest_sha256"] == index[pool+"manifest.json"][1] == subset_pin
            and result["binding"]["report_sha256"] == index[native+"report.json"][1]
            == index[root+"campaign-stdout.json"][1] == profile["campaign_stdout_sha256"],
            "wrong source, plan, receipt or proof set")
    wheel, = [v[1] for k,v in index.items() if k.endswith(".whl")]
    installed = json.loads(z.read("installed-files.json"))
    require(wheel == plan["wheel"] and len(installed) == 922
            and sha256(json.dumps(installed,separators=(",",":")).encode()).hexdigest() == plan["inventory"]
            and z.read("provider.sha256").decode().split()[0] == plan["provider"], "wrong install")
    predecessor.check(result, plan, receipt)
    metrics = receipt["metrics"]
    require(profile["return_code"] == 0 and profile["safety_stop"] is None
            and profile["workspace_disk_floor_hit"] is False
            and profile["peak_sampled_process_pss_kib"] == metrics["peak_pss_kib"]
            and profile["peak_sampled_workspace_growth_bytes"] == metrics["peak_workspace_growth_bytes"]
            and profile["child_cpu_seconds"] == metrics["cpu_seconds"]
            and profile["child_cpu_seconds"]/profile["elapsed_s"] == metrics["mean_cpu_cores"],
            "adverse or inconsistent resource trace")
    transport = sum(v[0] for k,v in index.items() if k.startswith(pool))
    require(transport > metrics["shared_pool_bytes"], "missing subset inventory")
    return dict(metrics=metrics, elapsed_s=profile["elapsed_s"], subset_transport_bytes=transport,
                selected_bytes=sum(v[0] for v in index.values())-transport, duties=result["duties"],
                included_identities=result["included_identities"], performers=result["performers"],
                simultaneous=result["simultaneous"], terminal=result["replayed"],
                binding=result["binding"], receipt_sha256=result["receipt_sha256"])


def boundary(snapshot, directory, *, review_only=False):
    out = status(snapshot)
    a = passed250(snapshot) if review_only else ended(snapshot)
    plan = host_plan(directory/"host.zip", a[HOST_NAME])
    index, subsets, replay = log_pins((directory/"producer.log").read_text(encoding="utf-8-sig"),
                                     (directory/"replay.log").read_text(encoding="utf-8-sig"))
    result = one(directory/"verified.zip", a[VERIFIED], "verified.json", replay)
    path = directory/"stage.zip"
    zip_pin(path, a[STAGE])
    with ZipFile(path) as z:
        prior = verified_stage(z, plan, result, index, subsets)
    return dict(out, boundary_clear=not review_only, next_candidate=None if review_only else 256, prior=prior,
                plan_sha256=PLAN, inventory_sha256=index, subsets_sha256=subsets, verified_sha256=replay)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--evidence", type=Path, help="original GitHub ZIPs and both downloaded job logs")
    parser.add_argument("--host", type=Path, help="check the registered 250 host alone, never clear the boundary")
    args = parser.parse_args()
    try:
        data = json.loads(args.snapshot.read_bytes())
        info = status(data)
        if args.host:
            info["host_verified"] = host_plan(args.host, record(data)[1][HOST_NAME])["host"]["run"] == RUN
        if args.evidence:
            info = boundary(data, args.evidence)
        print(json.dumps(info, sort_keys=True, indent=2))
        sys.exit(0 if info["boundary_clear"] else 2)
    except (OSError, ValueError, TypeError, IndexError, KeyError, BadZipFile) as error:
        print(json.dumps(dict(boundary_clear=False, launch_authorized=False, reason=str(error))))
        sys.exit(2)
