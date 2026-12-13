"""Read retained successor groups from an authenticated completed run, never dispatch."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import zipfile
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import exact_ladder as exact
from exact_ladder import require
import legacy_cutover as lc
import route_budget as budget
import route_stage as stage
import route_meter
import block_writes
from route_timing import at, events, span
import successor_capacity as prior


def grouped_objects(rows, artifacts, p, v):
    objects = []
    for item in rows:
        name = item["name"]
        a = artifacts[name]
        pin = item["sha256"]
        size, uid = item["bytes"], a["id"]
        require(a["digest"] == "sha256:"+pin and a["size_in_bytes"] == size, "group metadata mismatch")
        i = at(p,"SHA256 digest of uploaded artifact is "+pin)
        at(p,f"Artifact artifact has been successfully uploaded! Final size is {size} bytes. Artifact ID is {uid}",start=i)
        j = at(v,f"- {name} (ID: {uid}, Size: {size}, Expected Digest: sha256:{pin})")
        at(v,"SHA256 digest of downloaded artifact is "+pin,start=j)
        objects.append(dict(id=uid,bytes=size,sha256=pin))
    return objects


def operation_s(events, first, last):
    """Charge the entire operation, including final checks and receipt writes."""
    def tick(i):
        m = re.fullmatch(r"route_event=[a-z]+-(?:begin|end) ns=([0-9]+)",events[i][1].strip())
        require(m is not None,"missing monotonic route clock")
        return int(m[1])
    elapsed = tick(last)-tick(first)
    require(elapsed > 0, "reversed route clock")
    return elapsed/1e9


def staging(p,v,meta):
    # Setup also runs offline tests, so never parse samples before these markers.
    pack_start = at(p,"route_event=pack-begin ")
    pack_end = at(p,"route_event=pack-end ",start=pack_start)
    read_start = at(v,"route_event=restore-begin ")
    read_end = at(v,"route_event=restore-end ",start=read_start)
    producer = route_meter.one(p[pack_start:pack_end],"package")
    restore = route_meter.one(v[read_start:read_end],"restore")
    bridge = route_meter.one(v[read_end:],"bridge")
    unpack, = [json.loads(body.split("=",1)[1]) for _,body in v[read_start:read_end] if body.startswith("route_restore=")]
    require(producer == meta["staging"] and restore == unpack["staging"]
            and producer["elapsed_ns"] >= meta["packaging_ns"] ==
            sum(budget.units(meta[k]) for k in ("segment_ns","group_ns","readback_ns"))
            and restore["elapsed_ns"] >= unpack["unpack_and_verify_ns"] ==
            sum(budget.units(unpack[k]) for k in ("group_readback_ns","segment_restore_ns")),
            "staging measurement does not match authenticated route")
    return dict(package=producer,restore=restore,bridge=bridge)


def durations(p, v, meta, objects, seconds):
    # Pin boundaries to actual operations rather than source lines echoed by the shell.
    command = at(p,'bash scripts/scale_test/installed.sh "stage-$N"')
    start = at(p,"##[group]Run ",stop=command,last=True)
    seal_cmd = at(p,'index="$(python -IB scripts/scale_test/ladder_index.py',start=command)
    seal = at(p,"##[group]Run ",stop=seal_cmd,last=True)
    pack = at(p,"route_event=pack-begin ",start=seal)
    upload = at(p,"route_event=pack-end ",start=pack)
    sent = at(p,"Artifact stage-",start=upload)
    reader = at(v,"route_event=reader-end ")
    restore = at(v,"route_event=restore-begin ",start=reader)
    restored = at(v,"route_event=restore-end ",start=restore)
    replay_done = at(v,"##[group]Run actions/upload-artifact@",start=restored)
    unpack = json.loads(v[at(v,"route_restore=",start=restore,stop=restored)][1].split("=",1)[1])
    return dict(archive_bytes=sum(o["bytes"] for o in objects),
                pack_step_s=operation_s(p,pack,upload),restore_step_s=operation_s(v,restore,restored),
                producer_setup_to_campaign_s=span(p,at(p,"Current runner version:"),start),
                profiled_elapsed_s=seconds, campaign_command_s=span(p,start,seal),
                command_outside_profile_s=round(span(p,start,seal)-seconds,6),
                inventory_seal_s=span(p,seal,pack), separate_zip_s=meta["packaging_ns"]/1e9,
                upload_action_s=span(p,upload,sent), producer_tail_s=span(p,sent,len(p)-1),
                verifier_setup_s=span(v,at(v,"Current runner version:"),reader),
                download_action_s=span(v,reader,restore),separate_unpack_s=unpack["unpack_and_verify_ns"]/1e9,
                replay_and_verify_s=span(v,restored,replay_done),
                verifier_result_and_cleanup_s=span(v,replay_done,len(v)-1))


def producer_admission(producer, plan, host_pin):
    """Recompute the last capacity check from the original timestamped job log."""
    prefix = "TEST prelaunch "
    start = at(producer,'bash scripts/scale_test/installed.sh "stage-$N"')
    draw = at(producer,"Pre-worker TEST draw SHA-256 ",start=start)
    hits = [i for i, (_, body) in enumerate(producer) if body.strip().startswith(prefix)]
    require(len(hits) == 1 and start < hits[0] < draw, "missing, late or repeated prelaunch sample")
    timestamp, body = producer[hits[0]]
    row = json.loads(body.strip()[len(prefix):])
    sample = row["sample"]
    require(row["plan_sha256"] == host_pin and type(sample["sampled_at"]) is int
            and int(producer[start][0]) <= sample["sampled_at"] <= timestamp <= producer[draw][0],
            "unbound prelaunch sample")
    delta = exact.before_workers(plan, sample)
    require(not delta["hold"] and row["result"] == delta, "failed or inconsistent prelaunch assessment")
    return row


def participation_log(producer, verifier, plan, verdict):
    """Bind the one pre-worker draw to both the producer log and the clean job."""
    stage = plan["stage"]
    start = at(producer,'bash scripts/scale_test/installed.sh "stage-$N"')
    seal = at(producer,'index="$(python -IB scripts/scale_test/ladder_index.py',start=start)
    prefix = "Pre-worker TEST draw SHA-256 "
    draw = verdict["draw_sha256"]
    line = f"{prefix}{draw} scheduled={stage['operators']} duties={stage['duties']}"
    published = [(i, body.strip()) for i, (_, body) in enumerate(producer) if body.strip().startswith(prefix)]
    require(len(published) == 1 and start < published[0][0] < seal and published[0][1] == line
            and re.fullmatch("[0-9a-f]{64}",draw) and verdict["participation"]["draw_sha256"] == draw,
            "missing, late or repeated TEST draw publication")
    prefix = "TEST readback "
    phases = [json.loads(body.strip()[len(prefix):]) for _,body in verifier if body.strip().startswith(prefix)]
    names = ["restore_and_verify_subsets","copy_and_replay","participation_and_terminal",
             "inflate_and_rebuild","installed_bridge"]
    require([row["phase"] for row in phases] == names and
            all(row["completed"] is True and row["operators"] == stage["operators"]
                and budget.units(row["start_utc_ns"]) and budget.units(row["elapsed_ns"]) for row in phases)
            and sum(row["elapsed_ns"] for row in phases[:-1]) <= phases[-1]["elapsed_ns"],
            "missing, adverse or overlapping TEST readback timings")
    return dict(draw_sha256=draw, phases=phases)


def reader_admissions(events, job, plan, meta):
    """Recompute both reader decisions from the completed job and pinned transfer."""
    start = job["started_at"]
    require(start.endswith("Z"), "missing UTC reader start")
    started = int(datetime.fromisoformat(start).timestamp())
    clock = f"Bound replay job {job['id']} to original start {start}"
    bound, = [i for i, (_, body) in enumerate(events) if body.strip() == clock]
    admitted = at(events, "route_event=reader-end ")
    restore = at(events, "route_event=restore-begin ")
    restored = at(events, "route_event=restore-end ")
    bridge = at(events, "TEST readback ")
    hits = [i for i, (_, body) in enumerate(events) if body.strip().startswith("reader_check=")]
    require(len(hits) == 2 and bound < hits[0] < admitted < restore < restored < hits[1] < bridge,
            "missing or misplaced clean reader check")
    actual = (2 * sum(budget.units(g["bytes"]) for g in meta["plan"]["groups"])
              + budget.units(meta["stream"]["stream_bytes"]))
    projection = plan["projection"]
    checks = []
    for i in hits:
        timestamp, body = events[i]
        row = json.loads(body.split("=",1)[1])
        host = row["host"]
        require(host["run"] == job["run_id"] and host["attempt"] == 1
                and type(host["sampled_at"]) is int
                and int(events[bound][0]) <= host["sampled_at"] <= timestamp
                and 0 <= host["busy_fraction"] <= 1, "unbound reader measurement")
        if checks:
            first = checks[0]["host"]
            require(first["sampled_at"] < host["sampled_at"] and int(events[restored][0]) <= host["sampled_at"]
                    and all(host[k] == first[k] for k in ("effective_cores","affinity","cpu_max")),
                    "stale reader recheck or changed CPU allocation")
        expected = budget.verifier(host,plan["host"]["route"],started,
                                   projection["staging_replay_bytes"],projection["peak_pss_kib"],
                                   restored=bool(checks),actual=actual,
                                   reference_cores=plan["host"]["effective_cores"],
                                   initial=checks[0]["reserve"] if checks else None)
        require(not expected["hold"] and row == expected, "reader costs differ from job clock or archive")
        checks.append(expected)
    return checks


def replay_resources(events, participation, run):
    """Only the independent replay job supplies the measured verifier basis."""
    checks = [json.loads(body.strip().split("=",1)[1]) for _,body in events
              if body.strip().startswith("reader_check=")]
    require(len(checks) == 2 and checks[0]["restored"] is False and checks[1]["restored"] is True
            and checks[0]["host"]["effective_cores"] == checks[1]["host"]["effective_cores"]
            and all(c["hold"] is False and not any(c["deficits"].values())
                    and c["host"]["run"] == run and c["host"]["attempt"] == 1 for c in checks),
            "missing independent verifier admission")
    initial = budget.reader_reserve(checks[0]["host"])
    for check in checks:
        host = check["host"]
        reserve = budget.reader_reserve(host, initial)
        require(check.get("reserve") == reserve and
                host["free_bytes"] >= reserve["os_floor"] + check["space"] and
                host["available_kib"] >= reserve["os_reserve_kib"] + check["pss_kib"],
                "unprotected independent reader reserve")
    outer = participation["phases"][-1]
    require(outer["phase"] == "installed_bridge" and outer["completed"] is True and
            isinstance(outer.get("resources"),dict), "missing clean replay measurements")
    measured = outer["resources"]
    return dict(measured, reference_cores=checks[-1]["host"]["effective_cores"],
                admission_reserve=initial, replay_reserve=checks[-1]["reserve"])


def check_staging_reserves(usage, producer_floor, reader):
    require(usage["package"]["minimum_free"] >= producer_floor,
            "producer staging consumed the OS reserve")
    require(usage["restore"]["minimum_free"] >= reader["admission_reserve"]["os_floor"]
            and usage["bridge"]["minimum_free"] >= reader["replay_reserve"]["os_floor"],
            "reader staging consumed the OS reserve")


def check(snapshot, folder, prev, branch, *, measure=False):
    run,n = prev["run"],prev["n"]
    if n == 250:
        exact.recovery_ref(branch,run)
    if n >= 250:
        r = snapshot["run"]
        require(r.get("workflow_id") == lc.WORKFLOW and r.get("head_branch") == branch
                and r.get("event") == "push" and r.get("run_attempt") == 1
                and r.get("head_sha") == prev["source"] and r.get("head_commit",{}).get("tree_id") == prev["tree"]
                and r.get("repository",{}).get("private") is False
                and r["repository"].get("id") == 1478386594
                and all(j.get("head_sha") == prev["source"] and j.get("run_attempt") == 1
                        and j.get("head_branch") == branch and j.get("labels") == ["ubuntu-24.04"]
                        for j in snapshot["jobs"]), "unmatched registered producer or reader")
    exact.successor(n)
    repair = None
    if "repair" in snapshot:
        import reader_recovery as recovery
        repair = recovery.verify_repair(snapshot,folder,prev)
    require(re.fullmatch(rf"research/docket-184-exact-{n}-a[1-9][0-9]*",branch)
            and snapshot["run"]["id"] == run and snapshot["run"]["name"] == "Docket 184 exact single-host TEST stage"
            and snapshot["run"]["status"] == "completed" and snapshot["run"]["conclusion"] == ("failure" if repair else "success"),
            "no successful registered stage")
    jobs = lc.unique(snapshot["jobs"],"name")
    require(set(jobs) == {"produce","replay"} and jobs["produce"]["id"] != jobs["replay"]["id"],
            "wrong clean job")
    if repair:
        jobs["replay"] = lc.unique(snapshot["repair"]["jobs"],"name")["replay"]
    for key,j in jobs.items():
        label = lc.CAMPAIGN if key == "produce" else lc.REPLAY[2]
        require(j["run_id"] == (repair["run"] if repair and key == "replay" else run) and j.get("run_attempt",1) == 1 and j["status"] == "completed"
                and j["conclusion"] == "success" and {label,lc.BUILD} <= {s["name"] for s in j["steps"]}
                and all(s["conclusion"] == "success" for s in j["steps"] if s["name"] in (label, lc.BUILD)),
                "missing campaign or replay")
    arts = lc.unique(snapshot["artifacts"],"name")
    lc.unique(snapshot["artifacts"],"id")
    for a in arts.values():
        w = a["workflow_run"]
        require(w["id"] == run and w["head_sha"] == prev["source"] and w["head_branch"] == branch
                and w["repository_id"] == w["head_repository_id"] == 1478386594 and not a["expired"],
                "wrong or missing original artifact")
    if repair:
        result, = snapshot["repair"]["artifacts"]
        require(result["name"] not in arts, "duplicate replay")
        arts[result["name"]] = result
    raw = [(folder/name).read_bytes() for name in ("producer.log","replay.log")]
    logs = [data.decode("utf-8-sig") for data in raw]
    p,v = map(events,logs)
    index,subsets,verified = lc.log_pins(*logs)
    route = lc.log_pin(logs[0],r"(?:^|\s)route_pin=([0-9a-f]{64})\s*$")
    host = f"host-{n}-{prev['host_pin']}"
    catalog, result = f"stage-{n}-{run}", f"verified-{n}-{run}"
    plan = lc.one(folder/"host.zip",arts[host],"host.json",prev["host_pin"])
    require(plan["host"]["run"] == run and plan["host"]["attempt"] == 1,"wrong run in envelope")
    exact.validate(plan,n,prev["source"],prev["tree"])
    meta = lc.one(folder/"stage.zip",arts[catalog],"route.json",route)
    verdict = lc.one(folder/"verified.zip",arts[result],"verified.json",verified)
    require(index == prev["inventory_pin"] and verified == prev["verified_pin"]
            and verdict["subsets"]["manifest_sha256"] == subsets, "different published pins")
    participation = participation_log(p,v,plan,verdict)
    participation["producer_admission"] = producer_admission(p,plan,prev["host_pin"])
    rows = meta["plan"]["groups"]
    require(set(arts) == {host,catalog,result} | {r["name"] for r in rows}, "wrong retained set")
    checks = reader_admissions(v,jobs["replay"],plan,meta)
    require(checks[-1]["host"]["sampled_at"] * 10**9 <= participation["phases"][-1]["start_utc_ns"],
            "reader recheck after bridge start")
    downloads = v[at(v,"route_event=reader-end "):at(v,"route_event=restore-begin ")]
    objects = grouped_objects(rows,arts,p,downloads)
    with TemporaryDirectory(dir=folder) as temp:
        root = Path(temp)
        stage.restore(folder/"groups",root/"parts",root/"public",meta,index)
        path = root/"verified.json"
        with zipfile.ZipFile(folder/"verified.zip") as z:
            path.write_bytes(z.read("verified.json"))
        m = prior.from_verified(root/"public",verified=path,**prev)["measurements"]
        profile = prior.read(root/"public"/f"stage-{n}"/"profile-summary.json")
        proc_io = profile.get("sampled_disk_io_bytes_lower_bound") or {}
        proc_writes = proc_io.get("write_bytes")
        require(proc_writes is None or type(proc_writes) is int and proc_writes >= 0,
                "invalid process write observation")
        reader = replay_resources(v, participation, jobs["replay"]["run_id"])
        if measure:
            reader["expanded_bytes"] = (m["selected_bytes"] + m["subset_bytes"]
                                         + m["metrics"]["shared_pool_bytes"])
            if n == 250:
                from replay_meter import compare, validate_comparison
                relative = "stage-250/native/reconciliation.json"
                manifest = prior.read(root/"public/inventory.json", index)
                comparison = compare(root/"public"/relative, manifest[relative][1],
                                     verdict["subsets"]["checkpoint"])
                validate_comparison(comparison,root/"public"/relative)
    timing = durations(p,v,meta,objects,m["seconds"])
    rec = dict(previous=prev,control=budget.CONTROL,objects=objects,route_pin=route,timing=timing,
               participation=participation,reader_admissions=checks,
               unpacked_public_bytes=meta["stream"]["stream_bytes"],public_files=meta["stream"]["files"],
               peak_profiled_workspace_bytes=m["metrics"]["peak_workspace_growth_bytes"],
               producer_log_sha256=sha256(raw[0]).hexdigest(),replay_log_sha256=sha256(raw[1]).hexdigest(),
               launch_authorized=False)
    if measure:
        rec["reader"] = reader
        if n == 250:
            rec["reader_comparison"] = comparison
    if repair:
        rec["repair"] = repair
    # Every new exact producer, including a fresh 250, uses the metered
    # controller. Failed runs have no qualifying predecessor path here.
    rec["staging"] = staging(p,v,meta)
    rec["writes"] = dict(producer_sampled_process_bytes_lower_bound=proc_writes,
                         producer=block_writes.read(p,"produce"),
                         verifier=block_writes.read(v,"replay"))
    check_staging_reserves(rec["staging"],plan["storage"]["os_floor"],reader)
    rec["proof_bytes"] = m["metrics"]["shared_pool_bytes"]
    rec["subset_transport_bytes"] = m["subset_bytes"]
    budget.estimate(rec,prev)
    return rec


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("--evidence",type=Path,required=True)
    parser.add_argument("--previous",type=Path,required=True)
    parser.add_argument("--branch",required=True)
    args = parser.parse_args()
    print(json.dumps(check(prior.read(args.snapshot),args.evidence,prior.read(args.previous),args.branch),
                     sort_keys=True,indent=2))
