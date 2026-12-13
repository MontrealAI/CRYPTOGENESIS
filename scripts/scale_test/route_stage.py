"""Measured transport for the single registered producer and its fresh TEST verifier."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import artifact_groups as groups
import exact_ladder as exact
from exact_ladder import require
import host_ladder as ladder
import ladder_index
import public_segments as stream
import route_budget as budget
import route_meter
import successor_capacity as prior

RECORD = HERE/"exact-route.json"
WORKFLOW = HERE.parents[1]/".github/workflows/docket-184-host-ladder.yml"
OPEN = "      # BEGIN MEASURED GROUPS\n"
CLOSE = "      # END MEASURED GROUPS\n"


def workflow(source, slots):
    """Generate a deterministic number of static actions before registration."""
    require(1 <= slots <= budget.SLOTS, "insufficient platform slots")
    before, rest = source.split(OPEN)
    _, after = rest.split(CLOSE)
    steps = []
    for i in range(slots):
        steps.append("""      - name: Preserve group %06d
        id: group%d
        if: always() && steps.pack.outcome == 'success' && steps.pack.outputs.count > %d
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          path: bundles/test-group-%06d.zip
          archive: false
          retention-days: 30
          if-no-files-found: error
""" % (i,i,i,i))
    # Keep a single raw fallback if any upload failed, including an adverse run.
    outcomes = " ".join("${{ steps.group%d.outcome }}" % i for i in range(slots))
    steps.append("""      - name: Confirm all group uploads
        id: sent
        if: always() && steps.pack.outcome == 'success'
        env:
          STEP_RESULTS: "%s"
          GROUP_COUNT: ${{ steps.pack.outputs.count }}
        run: |
          python -IB - <<'PYTHON'
          import os
          count = int(os.environ["GROUP_COUNT"])
          if not count or os.environ["STEP_RESULTS"].split()[:count] != ["success"] * count:
              raise SystemExit("incomplete grouped delivery")
          PYTHON
""" % outcomes)
    return before+OPEN+"".join(steps)+CLOSE+after


def registered(req):
    exact.live_request(req)
    record = prior.read(RECORD)
    if req["target"] == 256:
        require(record["route_pin"] is not None
                and record.get("participation",{}).get("draw_sha256"),
                "failed 250 or missing grouped recovery readback")
    if req["target"] >= 256:
        require("reader" in record and record["reader"] is not None,
                "missing measured independent verifier")
    route = budget.estimate(record,req["previous"])
    src = WORKFLOW.read_text()
    require(workflow(src,route["geometry"]["slots"]) == src, "mismatched grouped route")
    return record


def clock(role):
    from attempt_clock import read_clock
    return read_clock(role)


def value(name, key, output):
    with open(os.environ[name], "a") as out:
        print(f"{key}={output}",file=out)


def stamp(label):
    import block_writes
    boundary = {"pack-begin":"seal", "pack-end":"package", "reader-end":"setup",
                "restore-begin":"download", "restore-end":"restore"}.get(label)
    if boundary and "GITHUB_JOB" in os.environ:
        block_writes.mark(boundary)
    print(f"route_event={label} ns={monotonic_ns()}",flush=True)


def package(public, parts, bundles, pin, cfg, *, phase="package"):
    with route_meter.sample(public,phase,parts.parent,bundles.parent) as usage:
        start = monotonic_ns()
        root = stream.pack(public,parts,pin,cfg["part_bytes"])
        mid = monotonic_ns()
        plan = groups.group(parts,bundles,pin,root,cfg["payload_bytes"],cfg["slots"])
        grouped = monotonic_ns()
        pin_group = groups.group_pin(plan)
        manifest = stream.check_parts(parts,pin,root)
        usage["output_allocated_bytes"] = route_meter.allocated(parts,bundles)
        end = monotonic_ns()
    return dict(plan=plan,pin=pin_group,segment_ns=mid-start,staging=usage,
                group_ns=grouped-mid,readback_ns=end-grouped,packaging_ns=end-start,stream=manifest)


def restore(folder, parts, destination, receipt, index, *, phase="restore"):
    plan = receipt["plan"]
    require(plan["inventory"] == index,"wrong grouped inventory")
    with route_meter.sample(folder,phase,parts.parent,destination.parent) as usage:
        start = monotonic_ns()
        groups.unpack(folder,parts,plan,receipt["pin"])
        mid = monotonic_ns()
        result = stream.restore(parts,destination,index,plan["manifest"])
        require(result == receipt["stream"] and ladder_index.index(destination,index) == index,
                "restored inventory changed")
        usage["output_allocated_bytes"] = route_meter.allocated(parts,destination)
        end = monotonic_ns()
    return dict(group_readback_ns=mid-start,segment_restore_ns=end-mid,
                unpack_and_verify_ns=end-start,staging=usage)


def reserve(directory, phase, *, host=None, **sizes):
    if host is None:
        # No extra CPU sampling delay on the evidence export path.
        require(os.stat(directory).st_dev == os.stat(os.environ["RUNNER_TEMP"]).st_dev,
                "unmeasured temporary storage")
        fs = os.statvfs(directory)
        host = dict(free_bytes=fs.f_bavail*fs.f_frsize)
    result = budget.transfer_fit(host, phase, **sizes)
    print("TEST transfer "+json.dumps(result,sort_keys=True),flush=True)
    require(not result["missing_bytes"],
            f"{phase} needs {result['missing_bytes']} more bytes after reserve")
    return result


def prior_receipt(temp, record, previous, phase):
    """Check the pinned catalog before download and again before unpacking."""
    meta = prior.read(temp/"prior-index/route.json",record["route_pin"])
    plan = meta["plan"]
    require(record["previous"] == previous and plan["inventory"] == previous["inventory_pin"]
            and groups.group_pin(plan) == meta["pin"] and plan["groups"]
            and [(g["bytes"],g["sha256"]) for g in plan["groups"]] ==
            [(o["bytes"],o["sha256"]) for o in record["objects"]]
            and meta["stream"]["stream_bytes"] == record["unpacked_public_bytes"],
            "wrong retained groups or predecessor footprint")
    wire = sum(budget.units(g["bytes"]) for g in plan["groups"])
    require(phase in ("fetch","restore") and wire == record["timing"]["archive_bytes"],
            "wrong predecessor route size")
    reserve(temp,phase,wire=wire,raw=meta["stream"]["stream_bytes"])
    return meta


def sample_route(original, record):
    """Read-only predecessor calibration in a temporary directory on the actual VM."""
    inv = record["previous"]["inventory_pin"]
    cfg = budget.validate(record,record["previous"])
    size = sum(p.stat().st_size for p in original.rglob("*") if p.is_file())
    require(size == record["unpacked_public_bytes"],"wrong predecessor footprint")
    h = ladder.measure(original)
    reserve(original,"calibrate",host=h,**budget.current_stream(size,cfg))
    require(h["busy_fraction"]*100 <= exact.POLICY["capacity"]["max_busy_percent"],
            "competing CPU during transfer calibration")
    with TemporaryDirectory(dir=original.parent) as tmp:
        d = Path(tmp)
        with route_meter.sample(d,"calibration") as usage:
            receipts = package(original,d/"parts",d/"groups",inv,cfg,phase="calibration_package")
            timing = restore(d/"groups",d/"restored-parts",d/"copy",receipts,inv,phase="calibration_restore")
        return dict(bytes=size,pack_s=receipts["packaging_ns"]/1e9,
                    restore_s=timing["unpack_and_verify_ns"]/1e9,group_index=receipts["pin"],
                    grouped_bytes=sum(o["bytes"] for o in receipts["plan"]["groups"]),
                    staging=dict(combined=usage,package=receipts["staging"],restore=timing["staging"]))


def host_plan(req, original, projection, host_dir):
    record = registered(req)
    m = projection["measurements"]
    require(m["seconds"] == record["timing"]["profiled_elapsed_s"]
            and m["metrics"]["peak_workspace_growth_bytes"] == record["peak_profiled_workspace_bytes"],
            "unmatched predecessor trace")
    start = clock("produce")
    if req["target"] >= 256:
        require(record["reader"]["expanded_bytes"] == m["selected_bytes"] + m["subset_bytes"]
                + m["metrics"]["shared_pool_bytes"], "unmatched decompression or cold replay size")
    if req["target"] == 256:
        from replay_meter import validate_comparison
        validate_comparison(record["reader_comparison"],
                            original/"stage-250/native/reconciliation.json")
    sample = sample_route(original,record)
    route = budget.estimate(record,req["previous"],sample)
    h = ladder.measure(host_dir)
    h.update(budget.producer(h,projection,route,start))
    h["route_record_sha256"] = ladder_index.digest(RECORD)
    return h


def reader_floor(admitted=None):
    # Job-local state only. Never borrow headroom from the producer VM or
    # derive the original reserve from the smaller post-download sample.
    identity = {k: os.environ[k] for k in ("GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT",
                                          "READER_START","PLAN","ROUTE_PIN","INDEX")}
    if admitted is not None:
        value("GITHUB_ENV","TEST_READER_RESERVE",json.dumps(dict(job=identity,reserve=admitted)))
        return
    state = json.loads(os.environ.get("TEST_READER_RESERVE","{}"))
    require(state.get("job") == identity, "missing or mismatched reader admission")
    return {k: budget.units(state["reserve"][k]) for k in ("os_floor","os_reserve_kib")}


def check_reader(plan, root, restored, *, producer_run=None):
    h = ladder.measure(root)
    p = plan["projection"]
    route = plan["host"]["route"]
    started = int(os.environ["READER_START"])
    require(plan["host"]["run"] == (h["run"] if producer_run is None else producer_run) and plan["host"]["route_record_sha256"] == ladder_index.digest(RECORD)
            and route == budget.estimate(registered(plan["request"]),plan["request"]["previous"],
                                         route["calibration"]), "unregistered replay budget")
    meta = prior.read(Path(os.environ["RUNNER_TEMP"])/"stage-index/route.json",os.environ["ROUTE_PIN"])
    require(meta["plan"]["inventory"] == os.environ["INDEX"] and groups.group_pin(meta["plan"]) == meta["pin"],
            "unbound actual group footprint")
    actual = 2*sum(budget.units(g["bytes"]) for g in meta["plan"]["groups"]) + budget.units(meta["stream"]["stream_bytes"])
    check = budget.verifier(h,route,started,p["staging_replay_bytes"],p["peak_pss_kib"],restored,
                            actual=actual,reference_cores=plan["host"]["effective_cores"],
                            initial=reader_floor() if restored else None)
    print("reader_check="+json.dumps(check,sort_keys=True))
    require(not check["hold"], "inadequate fresh verifier resources")
    if not restored:
        reader_floor(check["reserve"])


def execute(mode, req):
    if mode == "fallback":
        # A packing refusal may indicate a non-public file. Never upload
        # the raw tree until every path and byte matches the sealed index.
        stream.inventory(Path("scale-public"),os.environ["INDEX"])
        return
    prev = req["previous"]
    record = registered(req)
    temp = Path(os.environ["RUNNER_TEMP"])
    if mode == "before-prior":
        prior_receipt(temp,record,prev,"fetch")
    elif mode == "prior":
        root = temp/"prior"
        meta = prior_receipt(temp,record,prev,"restore")
        with TemporaryDirectory(dir=temp) as tmp:
            print(restore(temp/"prior-groups",Path(tmp)/"parts",root,meta,prev["inventory_pin"],phase="prior_restore"))
    elif mode == "pack":
        root = Path("scale-public")
        plan = prior.read(root/"host.json",os.environ["PLAN_SHA256"])
        cfg = plan["host"]["route"]["geometry"]
        require(plan["request"] == req and cfg == budget.validate(record,prev), "wrong package plan")
        size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
        reserve(root,"package",os_floor=plan["storage"]["os_floor"],**budget.current_stream(size,cfg))
        meta = package(root,temp/"stage-parts",Path("bundles"),os.environ["INDEX"],cfg)
        stream.write(Path("route.json"),stream.encoded(meta))
        pin = ladder_index.digest(Path("route.json"))
        print("route_pin="+pin)
        print("packaging_ns="+str(meta["packaging_ns"]))
        print("grouped_bytes="+str(sum(g["bytes"] for g in meta["plan"]["groups"])))
        value("GITHUB_OUTPUT","pin",pin)
        value("GITHUB_OUTPUT","count",len(meta["plan"]["groups"]))
    elif mode == "reader":
        root = temp/"admission"
        plan = prior.read(root/"host.json",os.environ["PLAN"])
        require(plan["request"] == req and plan["source"] == os.environ["GITHUB_SHA"],"wrong replay request")
        exact.validate(plan,req["target"],plan["source"],plan["tree"])
        os.environ["READER_START"] = str(clock("replay"))
        check_reader(plan,root,False)
        value("GITHUB_ENV","READER_START",os.environ["READER_START"])
    elif mode == "restore":
        meta = prior.read(temp/"stage-index/route.json",os.environ["ROUTE_PIN"])
        # The clean VM has already paid for the downloads. Recheck before
        # creating either the unpacked parts or the independent public tree.
        reserve(Path.cwd(),"restore",wire=sum(g["bytes"] for g in meta["plan"]["groups"]),
                raw=meta["stream"]["stream_bytes"],os_floor=reader_floor()["os_floor"])
        print("route_restore="+json.dumps(restore(temp/"groups",temp/"parts",Path("downloaded"),
                                                meta,os.environ["INDEX"]),sort_keys=True))
    else:
        raise ValueError("unknown route action")


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__, "isolated route only")
    import exact_controller
    req = None if sys.argv[1] == "fallback" else exact_controller.request()
    if sys.argv[1] == "render":
        # Output for review only. Never creates a commit, branch, job or lease.
        cfg = budget.validate(prior.read(RECORD),req["previous"])
        sys.stdout.write(workflow(WORKFLOW.read_text(),cfg["slots"]))
    else:
        stamp(sys.argv[1]+"-begin")
        execute(sys.argv[1],req)
        stamp(sys.argv[1]+"-end")
