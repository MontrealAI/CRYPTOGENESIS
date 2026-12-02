"""Run one Linux research pass with a networked source observer and a separate offline worker."""

from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.continuum import show_cycle
from cryptogenesis.source_monitor import MonitorBusy, lock, private_state


ROOT = Path(__file__).resolve().parents[1]
WALL_SECONDS = 300
MAX_STEPS = 32
CHILD = r"""
import json
import os
from pathlib import Path
import sys

mode, host_net, host_pidns, entry, *args = sys.argv[1:]
network = str(Path("/proc/self/ns/net").readlink())
interfaces = sorted(line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:])
def readonly(path):
    return bool(os.statvfs(path).f_flag & os.ST_RDONLY)
checks = {
    "staged_source_read_only": readonly(Path(entry).parent),
    "host_home_absent": not Path("/home").exists() and not Path("/root").exists(),
    "private_pid_namespace": str(Path("/proc/self/ns/pid").readlink()) != host_pidns,
}
if mode == "observer":
    checks["uses_designated_egress_namespace"] = network == host_net
    checks["research_state_absent"] = not Path("/worker").exists()
else:
    checks["separate_network_namespace"] = network != host_net
    checks["only_loopback_interface"] = interfaces == ["lo"]
    checks["observer_state_read_only"] = readonly("/observer")
if not all(checks.values()):
    raise ValueError("isolated research process does not match the mounted authority")
pid = os.fork()
if pid == 0:
    os.execv(sys.executable, [sys.executable, "-ISB", entry, *args])
_, status, usage = os.wait4(pid, 0)
code = os.waitstatus_to_exitcode(status)
print("FRONTIER_PASS_METER " + json.dumps({"checks": checks, "exit": code,
    "payload_cpu_ns": round((usage.ru_utime + usage.ru_stime) * 1000000000),
    "peak_payload_rss_kib": usage.ru_maxrss}), file=sys.stderr)
sys.exit(code if code >= 0 else 128 - code)
"""


def stage(private, role):
    service = "continuum" if role == "worker" else "source-monitor"
    variable = "CONTINUUM_STAGE_ROOT" if role == "worker" else "SOURCE_MONITOR_STAGE_ROOT"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), variable: str(private)}
    subprocess.run(["/bin/sh", str(ROOT / "deploy" / f"install-{service}.sh")], env=env,
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True)
    app = private / Path.home().relative_to("/") / ".local/share" / ("cryptogenesis-" + service) / "app"
    return app


def source_identity(app):
    digest = hashlib.sha256()
    for item in sorted(app.rglob("*")):
        if item.is_file():
            digest.update(item.relative_to(app).as_posix().encode() + b"\0" + hashlib.sha256(item.read_bytes()).digest())
    return digest.hexdigest()


def isolated(role, app, state, port):
    worker = role == "worker"
    prefix = ["unshare", "--user", "--map-root-user", "--net"] if worker else []
    service = "continuum" if worker else "source-monitor"
    app_dir = "/opt/cryptogenesis-" + service
    cmd = ["prlimit", "--cpu=150:150", "--as=536870912:536870912", "--nofile=128:128", "--core=0:0", "--",
           *prefix, "bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session", "--clearenv",
           "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8", "--setenv", "HOME", "/nonexistent",
           "--cap-drop", "ALL", "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc"]
    system_paths = ["/usr/bin", "/usr/lib", "/usr/sbin", "/bin", "/lib", "/lib64", "/etc/ld.so.cache"]
    if worker:
        cmd.extend(["--setenv", "OPENSSL_CONF", "/dev/null"])
        # ctypes.util.find_library invokes this absolute path to discover libsodium.
        system_paths.append("/sbin/ldconfig")
    else:
        system_paths.extend(["/etc/hosts", "/etc/nsswitch.conf", "/etc/resolv.conf", "/etc/ssl/certs"])
    for path in system_paths:
        if Path(path).exists():
            cmd.extend(["--ro-bind", path, path])
    cmd.extend(["--ro-bind", str(app), app_dir, "--chdir", "/"])
    if worker:
        cmd.extend(["--ro-bind", str(state / "observer"), "/observer", "--bind", str(state / "worker"), "/worker"])
        entry = app_dir + "/run-continuum.py"
        args = ["--state", "/worker", "--observer-state", "/observer", "--fixtures", app_dir + "/fixtures"]
    else:
        cmd.extend(["--bind", str(state / "observer"), "/observer"])
        entry = app_dir + "/run-monitor.py"
        args = ["--state", "/observer"]
        if port is not None:
            args += ["--loopback-proxy-port", str(port)]
    cmd += ["/usr/bin/python3", "-ISB", "-c", CHILD, role, str(Path("/proc/self/ns/net").readlink()),
            str(Path("/proc/self/ns/pid").readlink()), entry, *args]
    started = perf_counter_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={"PATH": "/usr/bin:/bin"}, start_new_session=True) as process:
        try:
            out, err = process.communicate(timeout=WALL_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise ValueError(f"{role} exceeded its wall-time budget") from None
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    meter_lines = [line.removeprefix(b"FRONTIER_PASS_METER ") for line in err.splitlines()
                   if line.startswith(b"FRONTIER_PASS_METER ")]
    if len(meter_lines) != 1 or len(out) > 64 * 1024 or len(err) > 64 * 1024:
        raise ValueError(f"{role} did not return a bounded, measured sandbox result (exit {process.returncode})")
    meter = json.loads(meter_lines[0])
    if process.returncode != 0 and not (role == "observer" and process.returncode == 1 and out.strip()):
        detail = err.split(b"FRONTIER_PASS_METER ", 1)[0].decode("utf-8", errors="replace").strip()[:500]
        raise ValueError(f"{role} failed (exit {process.returncode}): {detail}")
    report = json.loads(out)
    if process.returncode and report.get("status") != "all-sources-unavailable":
        raise ValueError("observer failed without an unavailable-publications receipt")
    meter.update(elapsed_ns=perf_counter_ns() - started,
                 launcher_visible_cpu_ns=round((after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime) * 10**9))
    return {"result": report, "measurement": meter}


def run(state, port=None, worker_only=False):
    if port is not None and (worker_only or type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("expected an observer-only loopback CONNECT port in 1..65535")
    pass_wall = perf_counter_ns()
    pass_cpu = resource.getrusage(resource.RUSAGE_SELF)
    state = private_state(state)
    if ROOT.is_relative_to(state.resolve()):
        raise ValueError("the journal must not contain the reviewed checkout")
    with lock(state), TemporaryDirectory(prefix="cryptogenesis-frontier-pass-") as tmp:
        observer = private_state(state / "observer")
        private_state(state / "worker")
        if worker_only and not (observer / "cursor.json").is_file():
            raise ValueError("worker-only recovery needs a previously observed journal")
        root = Path(tmp)
        result = {"schema": "cryptogenesis.ephemeral-frontier-pass.v1", "observer": None, "worker": [],
                  "scope": "Application CPU and launcher CPU are separately scoped, with possible overlap.",
                  "approval_authority": False, "source_directories_sha256": {}}
        if not worker_only:
            app = stage(root, "observer")
            result["source_directories_sha256"]["observer"] = source_identity(app)
            result["observer"] = isolated("observer", app, state, port)
            if result["observer"]["result"]["status"] == "already-running":
                raise MonitorBusy("another process holds the observer journal")
        app = stage(root, "worker")
        result["source_directories_sha256"]["worker"] = source_identity(app)
        for _ in range(MAX_STEPS):
            step = isolated("worker", app, state, None)
            if step["result"]["status"] == "already-running":
                raise MonitorBusy("another process holds the offline journal")
            cycle_id = step["result"]["new_cycle"]
            if cycle_id:
                cycle = show_cycle(state / "worker", cycle_id)
                step["missions"] = {name: task["status"] for name, task in cycle["missions"].items()}
                step["changed_sources"] = cycle["changed_sources"]
            result["worker"].append(step)
            if step["result"]["backlog"] is False:
                break
        result["backlog"] = result["worker"][-1]["result"]["backlog"]
        end = resource.getrusage(resource.RUSAGE_SELF)
        result["pass_elapsed_ns"] = perf_counter_ns() - pass_wall
        result["orchestrator_cpu_ns"] = round((end.ru_utime + end.ru_stime - pass_cpu.ru_utime - pass_cpu.ru_stime) * 10**9)
        result["launcher_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True, help="private persistent parent of observer/ and worker/")
    parser.add_argument("--loopback-proxy-port", type=int, help="explicit authorized HTTPS CONNECT endpoint at 127.0.0.1")
    parser.add_argument("--worker-only", action="store_true", help="consume a restored journal without an HTTPS poll")
    args = parser.parse_args(argv)
    try:
        report = run(args.state, args.loopback_proxy_port, args.worker_only)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"frontier pass: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(report["observer"] is not None and report["observer"]["result"]["status"] == "all-sources-unavailable")


if __name__ == "__main__":
    raise SystemExit(main())
