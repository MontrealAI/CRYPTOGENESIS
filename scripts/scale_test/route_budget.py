"""Deadline and storage admission for a single measured TEST evidence route."""
from datetime import datetime
from hashlib import sha256
import json
from math import ceil, isfinite
from pathlib import Path
import re

if __package__:
    from . import exact_ladder as exact
else:
    import exact_ladder as exact

require = exact.require
HERE = Path(__file__).resolve().parent
CONTROL = "8f17cf8c7408a142bc2bb3dbb6e27accbd40d4e4a2f8691721f22e1fd1590264"
JOB_SECONDS = 359 * 60
# Platform artifact count, reserving the plan, group index and adverse fallback.
SLOTS = 500 - 3


def control():
    raw = (HERE/"group-control.json").read_bytes()
    require(sha256(raw).hexdigest() == CONTROL, "grouped route control changed")
    return json.loads(raw)


def job_start(jobs, run, sha, name):
    job, = [j for j in jobs if j["name"] == name]
    require(name in ("produce","replay") and job["run_id"] == run and job["run_attempt"] == 1
            and job["head_sha"] == sha and job["status"] == "in_progress"
            and "ubuntu-24.04" in job["labels"] and job["started_at"].endswith("Z"),
            "wrong measured job clock")
    return int(datetime.fromisoformat(job["started_at"]).timestamp())


def units(value):
    require(type(value) is int and value > 0, "missing size or count")
    return value


def transfer_fit(host, phase, wire, raw, *, parts=0, os_floor=0):
    """Peak additional space on the filesystem holding this TEST transfer.

    A group already downloaded is charged in statvfs. During calibration the
    source is present too. The split and reconstructed part sets coexist.
    """
    wire, raw = units(wire), units(raw)
    if phase == "fetch":
        # All downloads, all unpacked parts and a full restored public tree.
        copies = dict(download=wire, parts=wire, restored=raw)
    elif phase == "restore":
        copies = dict(parts=wire, restored=raw)
    elif phase == "calibrate":
        copies = dict(parts=units(parts), groups=wire, unpacked_parts=parts, restored=raw)
    elif phase == "package":
        copies = dict(parts=units(parts), groups=wire)
    else:
        raise ValueError("unknown transfer phase")
    policy = exact.POLICY["capacity"]
    need = sum(copies.values())
    # Cover directory allocations, partially used blocks and transfer scratch.
    with_margin = (need * (100 + policy["projection_margin_percent"]) + 99) // 100
    free = host["free_bytes"]
    floor = max(os_floor,(free * policy["storage_headroom_percent"] + 99) // 100)
    return dict(phase=phase, copies=copies, with_margin=with_margin, os_floor=floor,
                free_bytes=free, missing_bytes=max(0, with_margin+floor-free))


def current_stream(size, cfg):
    """Conservative bytes for the actual input, independent of the next height."""
    part = units(cfg["part_bytes"])
    require(part >= 1024, "invalid segment size")
    count = (units(size)+part-1)//part
    pages = (count+part//65-1)//(part//65)
    # SHA lines for parts, plus the root manifest and ZIP headers.
    parts = size+65*count+1024
    wire = parts+512*(count+pages+1)+128*units(cfg["slots"])
    return dict(raw=size,parts=parts,wire=wire)


def observed(seconds):
    require(type(seconds) in (int,float) and isfinite(seconds) and seconds > 0,
            "missing measured route interval")
    return seconds


def layout(previous_bytes, n, object_bytes):
    # One target per measured service object. Reserve ZIP headers and catalog.
    target = 250 if n == 100 else exact.successor(n)
    end = exact.geometry(target)["terminal"]
    old = 519 if n == 100 else exact.geometry(n)["terminal"]
    factor = end * target / (old*n)
    margin = 1 + exact.POLICY["capacity"]["projection_margin_percent"]/100
    public = ceil(units(previous_bytes)*factor*margin)
    part = units(object_bytes)//16
    require(part >= 1024, "insufficient object room for a streaming catalog")
    parts = ceil(public/part)
    pages = ceil(parts/(part//65))
    # At least 15 full parts per group after ZIP and manifest allowances.
    # Charge each catalog and root as a full part even if tiny.
    slots = ceil((parts+pages+1)/15)
    require(slots <= SLOTS, f"need {slots} groups, only {SLOTS} slots on this route")
    return dict(payload_bytes=object_bytes, part_bytes=part, slots=slots,
                public_bytes=public, archive_bytes=public+65*parts+512*(parts+pages+1)+128*slots+1024,
                factor=factor, margin=margin)


def validate(record, previous):
    require(record["previous"] == previous and record["control"] == CONTROL, "wrong measured predecessor")
    t = record["timing"]
    for field in ("producer_log_sha256","replay_log_sha256"):
        require(re.fullmatch("[0-9a-f]{64}",record[field]),"missing source log pin")
    if previous["n"] == 100:
        require(record == exact.recovery_basis(),"unregistered recovery measurements")
        # Separate duplicate campaigns. Use one measured ZIP as transfer denominator.
        return layout(record["unpacked_public_bytes"]+record["expanded_samples_bytes"]+
                      record["shared_pool_bytes"],100,t["archive_bytes"])
    groups = record["objects"]
    require(len({units(a["id"]) for a in groups}) == len(groups) > 0 and
            all(re.fullmatch("[0-9a-f]{64}",a["sha256"]) for a in groups)
            and sum(units(a["bytes"]) for a in groups) == t["archive_bytes"], "missing route object")
    if previous["n"] == 250 and previous["run"] == exact.FIRST["run"]:
        require(groups == [dict(id=t["artifact_id"],bytes=t["archive_bytes"],sha256=t["archive_sha256"])]
                and record["route_pin"] is None, "wrong 250 ZIP")
    else:
        require(re.fullmatch("[0-9a-f]{64}",record["route_pin"]), "missing group receipt")
    return layout(record["unpacked_public_bytes"],previous["n"],max(o["bytes"] for o in groups))


def reader_projection(reader, factor):
    """The total bridge time includes all four nested phases. Only scale once."""
    require(type(reader["kernel_oom_kills"]) is int and reader["kernel_oom_kills"] == 0
            and units(reader["samples"]) >= 2, "incomplete or adverse clean reader")
    peak = max(units(reader["sampled_tree_pss_kib"]),
               units(reader["self_hwm_kib"]) + units(reader["largest_child_rss_kib"]))
    growth = reader["sampled_workspace_growth_bytes"]
    require(type(growth) is int and growth >= 0, "wrong measured replay growth")
    return dict(cpu_s=ceil(units(reader["cpu_us"]) * factor / 1e6),
                memory_kib=ceil(peak * factor),
                scratch_bytes=ceil(max(growth, units(reader["expanded_bytes"])) * factor),
                reference_cores=observed(reader["reference_cores"]))


def estimate(record, previous, sample=None):
    cfg = validate(record,previous)
    t = record["timing"]
    c = control()
    m, f = cfg["margin"], cfg["factor"]
    wire = cfg["archive_bytes"]
    raw = cfg["public_bytes"]
    slots = cfg["slots"]
    # Treat previous combined action time as a conservative transfer observation.
    # Add actual group action overhead. Local grouping is measured independently.
    def scale(key, ratio):
        return ceil(observed(t[key])*ratio)
    def local(key, fallback):
        if sample is not None:
            return ceil(observed(sample[key])*raw/units(sample["bytes"]))
        return ceil(observed(fallback)*1e-9*raw/c["stream"]["stream_bytes"])
    pack = local("pack_s",c["package"]["packaging_ns"])
    unpack = local("restore_s",c["unpack_and_verify_ns"])
    grouped = record["route_pin"] is not None
    if grouped and "pack_step_s" in t:
        # The a3 inner timer omitted the final complete part readback.
        # Use its full monotonic interval as well as the fresh calibration.
        pack = max(pack,scale("pack_step_s",f*m))
        unpack = max(unpack,scale("restore_step_s",f*m))
    upload_key = "upload_action_s" if grouped else "zip_and_upload_action_s"
    download_key = "download_action_s" if grouped else "download_and_unpack_action_s"
    upload = scale(upload_key,wire/t["archive_bytes"]) + ceil(slots*max(c["upload_steps_ns"])*1e-9)
    download = scale(download_key,wire/t["archive_bytes"]) + ceil(slots*c["download_step_ns"]*1e-9)
    seal = scale("inventory_seal_s",raw/record["unpacked_public_bytes"])
    tail = scale("command_outside_profile_s",f*m)
    # Extra object on the producer transports small route metadata.
    p = dict(after_profile_s=tail,seal_s=seal,pack_s=pack,upload_s=upload,
             cleanup_s=ceil(m*(observed(t["producer_tail_s"])+max(c["upload_steps_ns"])*1e-9)))
    v = dict(setup_s=scale("verifier_setup_s",m),download_s=download,restore_s=unpack,
             verify_s=scale("replay_and_verify_s",f*m),finish_s=scale("verifier_result_and_cleanup_s",m))
    extra = {}
    if "reader" in record:
        reader = reader_projection(record["reader"], f*m)
        v["verify_s"] = max(v["verify_s"], ceil(reader["cpu_s"]/reader["reference_cores"]))
        extra["reader"] = reader
    route = dict(control=CONTROL,geometry=cfg,producer=p,verifier=v,**extra,
                producer_reserve_s=sum(p.values()), verifier_job_s=sum(v.values()),
                verifier_download_space=2*wire+raw, calibration=sample)
    if grouped:
        # Pack on the producer. On the clean VM the groups remain while
        # restoring, and both restored sets remain during native replay.
        obs = record.get("staging",{})
        def peak(phase):
            # Both output trees grow monotonically until this observation.
            # Only the bridge removes temporary files during the phase.
            field = "peak_sampled_growth_bytes" if phase == "bridge" else "output_allocated_bytes"
            prior = obs.get(phase,{}).get(field,0)
            fresh = (sample or {}).get("staging",{}).get(phase,{}).get(field,0)
            return ceil(max(prior,fresh)*f*m)
        route["package_space"] = max(2*wire,peak("package"))
        route["verifier_download_space"] = wire+max(wire+raw,peak("restore"))
        route["verifier_scratch"] = peak("bridge")
    return route


def producer(host, projection, route, started):
    now = host["sampled_at"]
    require(0 < started <= now, "wrong job epoch")
    remaining = started+JOB_SECONDS-now
    stop = started+JOB_SECONDS-route["producer_reserve_s"]
    # The new producer must also have an achievable clean-reader budget.
    full = projection["staging_replay_bytes"]
    needs = route["verifier_download_space"]
    holds = {}
    if needs > full and "package_space" not in route:
        # Preserve the historical envelope. Metered successors charge the
        # actual producer copies and admit replay separately on its own VM.
        holds["missing_group_staging_bytes"] = needs-full
    if route["verifier_job_s"] > JOB_SECONDS:
        holds["missing_replay_seconds"] = route["verifier_job_s"]-JOB_SECONDS
    return dict(job_started_at=started, job_seconds_left=remaining, route=route,
                stop_at=stop, route_deficits=holds)


def reader_reserve(host, initial=None):
    """Keep the fresh reader's OS allowance across downloads and reconstruction."""
    rule = exact.POLICY["capacity"]
    disk = (host["free_bytes"] * rule["storage_headroom_percent"] + 99) // 100
    ram = (host["available_kib"] * rule["ram_headroom_percent"] + 99) // 100
    if initial is not None:
        disk = max(disk, units(initial["os_floor"]))
        ram = max(ram, units(initial["os_reserve_kib"]))
    return dict(os_floor=disk, os_reserve_kib=ram)


def verifier(host, route, started, space, pss, restored=False, *, actual=None, reference_cores=None,
             initial=None):
    # Use the fresh VM clock independently. After reconstruction charge only
    # scratch and replay, never the already materialized bytes a second time.
    rule = exact.POLICY["capacity"]
    reserve = reader_reserve(host, initial)
    free = host["free_bytes"] - reserve["os_floor"]
    ram = host["available_kib"] - reserve["os_reserve_kib"]
    v = route["verifier"]
    cpu = observed(host["effective_cores"])
    reader = route.get("reader")
    if reader:
        reference_cores = reader["reference_cores"]
        pss = reader["memory_kib"]
    cpu_ratio = max(1,observed(reference_cores or cpu)/cpu)
    needed = max(ceil(v["verify_s"]*cpu_ratio),
                 ceil(reader["cpu_s"]/cpu) if reader else 0) + v["finish_s"]
    nominal = route["verifier_download_space"]
    actual = nominal if actual is None else units(actual)
    # Keep the full scratch component reserved independently of retained copies.
    baseline = nominal
    if "package_space" in route:
        cfg = route["geometry"]
        baseline = 2*cfg["archive_bytes"]+cfg["public_bytes"]
    scratch = reader["scratch_bytes"] if reader else max(0,space-baseline)
    space = max(scratch,route.get("verifier_scratch",0))
    if reader and actual > nominal:
        # Unexpected larger inputs must also fit while expanded.
        space = (space*actual+nominal-1)//nominal
    if not restored:
        space += max(actual,nominal) if "verifier_scratch" in route else actual
        needed += ceil((v["download_s"]+v["restore_s"])*max(1,actual/nominal))
    require(0 < started <= host["sampled_at"],"wrong clean job epoch")
    remaining = started + JOB_SECONDS - host["sampled_at"]
    deficits = dict(time_s=max(0,needed-remaining), bytes=max(0,space-free),
                    ram_kib=max(0,pss-ram), busy=max(0,host["busy_fraction"]*100-rule["max_busy_percent"]))
    return dict(host=host,remaining_s=remaining,needed_s=needed,space=space,pss_kib=pss,
                deficits=deficits,hold=any(deficits.values()),restored=restored,reserve=reserve)
