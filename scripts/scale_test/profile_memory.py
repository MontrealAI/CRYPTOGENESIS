from hashlib import file_digest
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

destination = Path(sys.argv[1]).resolve()
engine, module, result, *args = sys.argv[2:]
arguments = [result if item == "{output}" else item for item in args] if "{output}" in args else [result, *args]
destination.mkdir(exist_ok=True)
clk = os.sysconf("SC_CLK_TCK")

def network():
    for line in Path("/proc/net/dev").read_text().splitlines():
        name, sep, fields = line.partition(":")
        if sep and name.strip() == "lo":
            counters = fields.split()
            return {"rx_bytes": int(counters[0]), "rx_packets": int(counters[1])}

def free_disk():
    space = os.statvfs(destination)
    return space.f_bavail * space.f_frsize


def integer_fields(path, keys):
    try:
        values = {}
        for line in path.read_text().splitlines():
            key, value, *_units = line.split()
            if key in keys:
                values[key] = int(value)
        return values
    except (OSError, ValueError):
        return {}


def memory_group(pid):
    mount = Path("/sys/fs/cgroup")
    try:
        lines = Path(f"/proc/{pid}/cgroup").read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        number, controllers, name = line.split(":", 2)
        if number == "0" and not controllers:
            path = mount / name.lstrip("/")
            if (path / "memory.current").is_file():
                return path
    return None


def memory_pressure(group):
    host_fields = {"MemAvailable:", "Shmem:", "Cached:", "SReclaimable:", "SwapFree:"}
    host = integer_fields(Path("/proc/meminfo"), host_fields)
    result = {"host_kib": {key.rstrip(":"): value for key, value in host.items()}, "cgroup_v2": None}
    if group is None:
        return result
    data = {}
    for name in ("memory.current", "memory.max", "memory.swap.current", "memory.peak"):
        try:
            value = (group / name).read_text().strip()
            data[name] = value if value == "max" else int(value)
        except (OSError, ValueError):
            data[name] = None
    data["memory.stat"] = integer_fields(group / "memory.stat", {"anon", "file", "shmem", "kernel", "slab", "sock"})
    data["memory.events"] = integer_fields(group / "memory.events", {"low", "high", "max", "oom", "oom_kill"})
    result["cgroup_v2"] = data
    return result


def tree(pid):
    observed = {}
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            status = (proc / "stat").read_text().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        observed[int(proc.name)] = (proc, status)
    pending = [pid]
    while pending:
        item = pending.pop()
        if item not in observed:
            continue
        pending.extend(child for child, (_, stat) in observed.items() if int(stat[1]) == item)
        proc, fields = observed[item]
        memory_keys = {"Pss:", "Pss_Anon:", "Pss_File:", "Pss_Shmem:", "Private_Dirty:", "SwapPss:"}
        memory = integer_fields(proc / "smaps_rollup", memory_keys)
        try:
            counters = dict(line.split(": ", 1) for line in (proc / "io").read_text().splitlines())
            disk = {key: int(counters[key]) for key in ("read_bytes", "write_bytes")}
        except (OSError, KeyError, ValueError):
            disk = None
        yield {"disk_io": disk, "pid": item, "start_ticks": int(fields[19]),
               "cpu_seconds_to_date": (int(fields[11]) + int(fields[12])) / clk,
               "pss_kib": memory.get("Pss:"), "thread_count": int(fields[17]),
               "memory_rollup_kib": {key.rstrip(":"): value for key, value in memory.items()}}

start = time.monotonic()
before = network()
disk_at_start = free_disk()
disk_floor = int(os.environ.get("SOV_TEST_DISK_FREE_FLOOR_BYTES", "0"))
disk_floor_hit = False
ladder = "SCALE_PSS" in os.environ and module == "qualification.committee_rotation_campaign"
stop = None
next_status = start
with (destination / "stdout.json").open("x") as output, (destination / "stderr.log").open("w") as errors, (
        destination / "profile-samples.jsonl").open("w", buffering=1) as samples:
    entry = ([str(Path(__file__).with_name("federation_stage.py").resolve()), "worker"]
             if module == "federation-stage" else ["-m", module])
    if ladder:
        entry = [str(Path(__file__).with_name("subset_evidence.py").resolve())]
    log_fd = os.dup(sys.stdout.fileno()) if ladder and "EXACT_N" in os.environ else None
    try:
        publish = {} if log_fd is None else dict(pass_fds=(log_fd,), env=dict(os.environ, EXACT_LOG_FD=str(log_fd)))
        proc = subprocess.Popen([engine, "-I", *entry, *arguments], stdout=output, stderr=errors,
                                start_new_session=ladder, **publish)
    finally:
        if log_fd is not None:
            os.close(log_fd)
    group = memory_group(proc.pid)
    baseline_events = None
    while proc.poll() is None:
        sample = {"observed_at_ms": time.time_ns() // 1_000_000, "elapsed_s": round(time.monotonic() - start, 3), "processes": list(tree(proc.pid)),
                  "loopback": network(), "workspace_free_bytes": free_disk(),
                  "memory_pressure": memory_pressure(group)}
        json.dump(sample, samples, sort_keys=True)
        samples.write("\n")
        if ladder:
            pss = sum(p["pss_kib"] or 0 for p in sample["processes"])
            if pss > int(os.environ["SCALE_PSS"]):
                stop = "shared worker tree PSS exceeded available allocation"
            if sample["memory_pressure"]["host_kib"].get("MemAvailable", 0) < int(os.environ["SCALE_OS_KIB"]):
                stop = "system RAM reserve reached"
            if "EXACT_N" in os.environ:
                cg = sample["memory_pressure"]["cgroup_v2"] or {}
                if cg.get("memory.max") not in (None,"max") and cg.get("memory.current") is not None:
                    if cg["memory.max"]-cg["memory.current"] < int(os.environ["SCALE_OS_KIB"])*1024:
                        stop = "measured cgroup RAM reserve reached"
                events = cg.get("memory.events") or {}
                if baseline_events is None:
                    baseline_events = events
                if any(events.get(k,0) > baseline_events.get(k,0) for k in ("oom","oom_kill")):
                    stop = "cgroup OOM event"
            if time.time() >= int(os.environ["SCALE_STOP_AT"]):
                stop = "hosted job limit, reserve remaining minutes for adverse evidence"
            if sample["workspace_free_bytes"] < disk_floor:
                disk_floor_hit = True
                stop = "storage reserve reached"
            if time.monotonic() >= next_status:
                with (destination / "progress.jsonl").open("a") as out:
                    print(json.dumps(dict(elapsed_s=sample["elapsed_s"], pss_kib=pss,
                                          processes=len(sample["processes"]),
                                          free_bytes=sample["workspace_free_bytes"],
                                          seals=len(list((destination/"native/seals").glob("*"))))), file=out)
                # A file count is a progress observation only. No certification or
                # duty credit until independent reconstruction. Never print private state.
                if "EXACT_N" in os.environ:
                    print("TEST sampled public seal files",len(list((destination/"native/seals").glob("*"))),
                          "elapsed_s",round(sample["elapsed_s"]),flush=True)
                next_status += 60
            if stop:
                # Interrupt only this disposable TEST driver. Allow its managed workers
                # and public evidence callbacks to close first.
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=180)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                break
        if disk_floor and sample["workspace_free_bytes"] < disk_floor:
            disk_floor_hit = True
            errors.write("Stopped the local TEST campaign at the declared workspace disk reserve.\n")
            errors.flush()
            proc.terminate()
            proc.wait(timeout=10)
            break
        time.sleep(0.5)

children = resource.getrusage(resource.RUSAGE_CHILDREN)
after = network()
process_io = {}
disk_low_water = disk_at_start
for row in map(json.loads, (destination / "profile-samples.jsonl").open()):
    disk_low_water = min(disk_low_water, row["workspace_free_bytes"])
    for observed in row["processes"]:
        if observed["disk_io"] is not None:
            process_io[(observed["pid"], observed["start_ticks"])] = observed["disk_io"]
disk_io_lower_bound = None if not process_io else {
    key: sum(row[key] for row in process_io.values()) for key in ("read_bytes", "write_bytes")}
summary = {"sampled_disk_io_bytes_lower_bound": disk_io_lower_bound,"return_code": proc.returncode, "elapsed_s": round(time.monotonic() - start, 3),
           "child_cpu_seconds": round(children.ru_utime + children.ru_stime, 3),
           "context_switches": children.ru_nvcsw + children.ru_nivcsw,
           "loopback_delta": {key: after[key] - before[key] for key in before},
           "workspace_free_bytes_start": disk_at_start, "workspace_free_bytes_minimum_sampled": disk_low_water,
           "workspace_disk_floor_hit": disk_floor_hit,
           "peak_sampled_workspace_growth_bytes": disk_at_start - disk_low_water,
           "peak_sampled_process_pss_kib": max((sum(p["pss_kib"] or 0 for p in sample["processes"])
                for sample in map(json.loads, (destination / "profile-samples.jsonl").open())), default=0)}
if ladder:
    summary["safety_stop"] = stop
    print(json.dumps(summary))
if module == "qualification.committee_rotation_campaign":
    with (destination / "stdout.json").open("rb") as stream:
        summary["campaign_stdout_sha256"] = file_digest(stream, "sha256").hexdigest()
(destination / "profile-summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
sys.exit(1 if stop else proc.returncode)
