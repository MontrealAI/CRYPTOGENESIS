"""One-machine TEST controller. The authorized operator verifies the reservation out of band."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paired192_inputs as inputs
from paired192_inputs import s, b, S, IDLE, ORDER, require, paired

PIN = "1323dca12ae226961bdacab07354579c4f4a49383793efa5dfd805a20fef2616"
SYS = Path("/sys/devices/system/cpu")


def cpu_set(spec):
    out = set()
    for term in spec.strip().split(","):
        ends = [int(x) for x in term.split("-")]
        out.update(range(ends[0], ends[-1] + 1))
    return sorted(out)


def binding(disk, cpu):
    root = SYS / f"cpu{cpu}"
    siblings = cpu_set((root / "topology/thread_siblings_list").read_text())
    group = next(t[3:] for t in Path("/proc/self/cgroup").read_text().splitlines() if t.startswith("0::"))
    path = Path("/sys/fs/cgroup") / group.lstrip("/")
    require(cpu in siblings and cpu in os.sched_getaffinity(0), "CPU unavailable")
    return dict(boot=b.pin(Path("/proc/sys/kernel/random/boot_id").read_text()),
                disk=disk.stat().st_dev, cpu=cpu, siblings=siblings, python=sys.version,
                model=b.pin(next(t for t in Path("/proc/cpuinfo").read_text().splitlines()
                                 if t.startswith("model name"))),
                cgroup=b.pin(str(path)), quota=(path / "cpu.max").read_text().strip()), path


def sample(host, cgroup, sensor):
    counters = {r[0]:r[1:9] for t in Path("/proc/stat").read_text().splitlines()
                if (r := t.split()) and r[0].startswith("cpu")}
    ticks = [list(map(int, counters[f"cpu{i}"])) for i in host["siblings"]]
    group = dict(row.split() for row in (cgroup / "cpu.stat").read_text().splitlines())
    cpu = host["cpu"]
    therm = SYS / f"cpu{cpu}/thermal_throttle/core_throttle_count"
    return dict(t=time.monotonic_ns(), load=os.getloadavg(), busy_ticks=ticks,
                temperature_mC=int(sensor.read_text()), nr_throttled=int(group["nr_throttled"]),
                throttled_us=int(group["throttled_usec"]),
                core_throttles=int(therm.read_text()) if therm.exists() else None)


def validate(res, now):
    require(res["schedule"] == PIN and res["offline_TEST_only"] is True and
            res["dedicated"] is True and res["quiet_siblings"] is True and
            res["incremental_CAD"] == 0 and type(res["incremental_CAD"]) is int and
            type(res["cpu"]) is int and type(res["monitor"]) is int and
            res["cpu"] != res["monitor"], "wrong reservation scope")
    require(type(res["start"]) is int and type(res["end"]) is int and
            res["start"] <= now and res["end"] - now >= inputs.sizing()["prior_plus_idle_us"]/1e6,
            "reservation does not cover the planning envelope")


def io_bytes():
    return int(dict(x.split() for x in Path("/proc/self/io").read_text().splitlines())["write_bytes:"])


def execute(wheel, root, disk, rep, arm, cpu):
    """One fresh process, with no key or journal import/export facility."""
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    provider = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    b.verify_install(wheel, provider)
    with paired(cpu):
        plan = s.declaration(rep, arm)
        s.write(root / "plan.json", plan)
        measure = s.measure
        side = dict(start=time.monotonic_ns(), initial_writes=io_bytes(), windows=[])
        def observed(peers, index, registry, paid, p, cell):
            if cell == 0:
                identities = [(role, peer.records[role]["operator"]) for peer in peers for role in peer.roles]
                require(identities == inputs.roster(), "actual TEST identity mismatch")
                side["roster"] = b.pin(identities)
                public_keys = [b.pin(k) for peer in peers for r in peer.roles
                               for k in peer.policies[r]["keys"].values()]
                require(len(set(public_keys)) == len(public_keys) == 384, "signing population changed")
                side.update(individual=public_keys, fresh=b.pin(public_keys))
                before, cpu0 = time.monotonic_ns(), b.cpu()
                time.sleep(IDLE / S)
                side.update(idle_cpu=b.cpu()-cpu0, idle_wall=time.monotonic_ns()-before)
            clock, writes = time.monotonic_ns(), io_bytes()
            result = measure(peers, index, registry, paid, p, cell)
            side["windows"].append(dict(start=clock, end=time.monotonic_ns(), writes=io_bytes()-writes))
            return result
        with (patch.object(s, "measure", observed),
              TemporaryDirectory(dir="/dev/shm") as private,
              TemporaryDirectory(dir=disk) as public):
            s.execute(Path(private), Path(public), root, provider, plan)
        side.update(end=time.monotonic_ns(), final_writes=io_bytes(), affinity=sorted(os.sched_getaffinity(0)))
        s.write(root.parent / (root.name + ".json"), side)


def launch(args):
    receipt = args.reservation.read_bytes()
    require(inputs.crosscheck.pin(receipt) == args.pin, "reservation differs from authenticated copy")
    res = json.loads(receipt)
    validate(res, time.time())
    require(b.pin(inputs.schedule()) == PIN and os.getenv("MALLOC_ARENA_MAX") == "2",
            "schedule or environment drift")
    b.verify_install(args.wheel, Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    cpu, monitor = res["cpu"], res["monitor"]
    host, group = binding(args.disk, cpu)
    require(res["binding"] == b.pin(host) and monitor in os.sched_getaffinity(0)
            and monitor not in host["siblings"], "reservation not bound to machine")
    require(shutil.disk_usage(args.disk).free > 2 << 30 and
            shutil.disk_usage("/dev/shm").free > 512 << 20, "insufficient scratch")
    sample(host, group, args.sensor)
    args.out.mkdir(mode=0o700)
    sensor_hash = b.pin(str(args.sensor.resolve()))
    original = os.sched_getaffinity(0)
    files = []
    program, adapter = b.digest(__file__), b.digest(inputs.__file__)
    with (args.disk / "paired192.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for rep, arm in ORDER:
            require((program, adapter) == (b.digest(__file__), b.digest(inputs.__file__)), "controller drift")
            validate_host, current = binding(args.disk, cpu)
            require((validate_host, current) == (host, group), "hardware or quota change")
            require(time.time() < res["end"], "reservation expired")
            require(shutil.disk_usage(args.disk).free > 2 << 30 and
                    shutil.disk_usage("/dev/shm").free > 512 << 20, "scratch consumed")
            require(b.pin(str(args.sensor.resolve())) == sensor_hash, "temperature source changed")
            name = f"{inputs.REPEATS[rep]}-{arm+2}"
            folder = args.out / name
            folder.mkdir()
            sampled = args.out / (name + ".jsonl")
            start = time.time_ns()
            with sampled.open("xb") as raw:
                os.sched_setaffinity(0, {monitor})
                try:
                    raw.write(b.encode(sample(host, group, args.sensor)) + b"\n")
                    raw.flush()
                    # re-exec prevents inheriting another arm's application state
                    worker = subprocess.Popen([sys.executable, "-IB", __file__, "_worker",
                         str(args.wheel), str(folder), str(args.disk), str(rep), str(arm), str(cpu), str(lock.fileno())],
                         pass_fds=(lock.fileno(),),
                         start_new_session=True)
                    try:
                        while worker.poll() is None:
                            require(time.time() < res["end"]-2, "reservation exhausted")
                            try:
                                worker.wait(timeout=1)
                            except subprocess.TimeoutExpired:
                                pass
                            raw.write(b.encode(sample(host, group, args.sensor)) + b"\n")
                            raw.flush()
                        require(worker.returncode == 0, "incomplete history retained")
                    finally:
                        if worker.poll() is None:
                            os.killpg(worker.pid, 15)
                            worker.wait()
                finally:
                    os.sched_setaffinity(0, original)
            require(binding(args.disk, cpu)[0] == host and time.time() <= res["end"], "host drift or overrun")
            files.append(dict(name=name, start=start, end=time.time_ns(), host=host,
                              sampling=b.digest(sampled), side=b.digest(args.out / (name+".json")),
                              evidence=b.digest(folder / "receipt.json")))
            s.write(args.out / (name + ".completed"), files[-1])
    require((program, adapter) == (b.digest(__file__), b.digest(inputs.__file__)), "controller drift")
    manifest = dict(sensor=sensor_hash, schedule=PIN, allocation=args.pin, runs=files, monitor=monitor,
                    start=res["start"], end=res["end"], program=b.digest(__file__),
                    inputs=b.digest(inputs.__file__))
    s.write(args.out / "manifest.json", manifest)
    print("Measurements complete. Review telemetry before comparing.", b.pin(manifest))


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    info = actions.add_parser("inspect")
    info.add_argument("disk", type=Path)
    info.add_argument("cpu", type=int)
    cli_run = actions.add_parser("run")
    for name in ("wheel", "disk", "out", "sensor", "reservation"):
        cli_run.add_argument(name, type=Path)
    cli_run.add_argument("pin")
    args = cli.parse_args()
    if args.action == "inspect":
        try:
            host, _ = binding(args.disk, args.cpu)
        except (ValueError, OSError, StopIteration) as exc:
            cli.exit(2, f"HOLD: cannot bind selected CPU, filesystem and throttling counters ({exc})\n")
        print(b.pin(host))
    else:
        launch(args)


if __name__ == "__main__":
    if sys.argv[1:2] == ["_worker"]:
        # Only the locked parent supplies the live descriptor to its own child.
        lock = os.fstat(int(sys.argv[8]))
        target = (Path(sys.argv[4]) / "paired192.lock").stat()
        require((lock.st_dev, lock.st_ino) == (target.st_dev, target.st_ino), "missing controller")
        os.umask(0o077)
        execute(*map(Path, sys.argv[2:5]), *map(int, sys.argv[5:8]))
    else:
        main()
