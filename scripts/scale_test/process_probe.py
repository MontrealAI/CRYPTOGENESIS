"""Run a serial, local read-only TEST launcher experiment. No keys or chain."""
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
from subprocess import PIPE, Popen
from tempfile import TemporaryDirectory
from time import monotonic_ns
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification import component_worker_pool as workers
from qualification import committee_rotation_campaign as campaign
import process_checks


def sleeping(arguments, log, cursor):
    # Only the worker workload is replaced. serve(), waitpid, responses
    # and signal handling stay in the installed launcher.
    if arguments or cursor is not None:
        os._exit(2)
    while True:
        signal.pause()


def usage(pid):
    base = Path("/proc") / str(pid)
    data = (base / "schedstat").read_text().split()
    switches = sum(int(line.split()[1]) for line in (base / "status").read_text().splitlines()
                   if "ctxt_switches:" in line)
    return int(data[0]), switches


def mark(server):
    return [sum(pair) for pair in zip(usage(os.getpid()), usage(server.pid))]


def arm(peers, server, mode, count):
    context = process_checks.installed(campaign) if mode == "pipelined" else nullcontext()
    with context:
        def scan():
            if peers.wait(lambda: True, "local pipe scan") is not True:
                raise ValueError("skipped predicate")
        scan()
        a = mark(server)
        latencies = []
        for _ in range(count):
            t = monotonic_ns()
            scan()
            latencies.append(monotonic_ns() - t)
        b = mark(server)
        return dict(mode=mode, scans=count, elapsed_ns=sum(latencies),
                    p99_ns=sorted(latencies)[(99*count-1)//100], controller_launcher_cpu_ns=b[0]-a[0],
                    context_switches=b[1]-a[1])


def run(n, count, private):
    pool = campaign.OperatorPool.__new__(campaign.OperatorPool)
    pool.server = Popen([sys.executable, "-IB", str(Path(__file__).resolve()), "sleepers"],
                        stdin=PIPE, stdout=PIPE, text=True)
    peers = campaign.Peers.__new__(campaign.Peers)
    peers.private, peers.peers = private, {}
    try:
        for i in range(n):
            role = f"idle-{i}"
            log = private / (role+".log")
            log.touch()
            peers.peers[role] = campaign.SharedOperator(pool, [], log)
        if len({op.pid for op in peers.peers.values()}) != n:
            raise ValueError("distinct child count")
        rows = [arm(peers, pool.server, mode, count)
                for mode in ("serial", "pipelined", "pipelined", "serial")]
        # Fail a middle process, require refusal before predicate evaluation
        # and confirm the next request still gets its own reply.
        i = n//2
        victim = peers.peers[f"idle-{i}"]
        victim.kill()
        if victim.wait(timeout=5) != -signal.SIGKILL:
            raise ValueError("missing child exit")
        with process_checks.installed(campaign):
            try:
                peers.wait(lambda: True, "negative probe")
            except campaign.LedgerError as exc:
                if not str(exc).startswith(f"idle-{i} exited with -9 at negative probe:"):
                    raise
            else:
                raise ValueError("dead child accepted")
        if peers.peers["idle-0"].poll() is not None or victim.poll()!=-signal.SIGKILL:
            raise ValueError("lost response alignment")
        return dict(scope="local TEST launcher only", qualifying=False, children=n,
                    cpus=len(os.sched_getaffinity(0)), version=sys.version.split()[0],
                    pipe_bound=os.fpathconf(pool.server.stdin.fileno(),"PC_PIPE_BUF"),
                    code={Path(m.__file__).name: sha256(Path(m.__file__).read_bytes()).hexdigest()
                          for m in (workers, campaign, process_checks, sys.modules[__name__])},
                    arms=rows, dead_child_refused=True, alignment=True)
    finally:
        pool.close()
        if pool.server.returncode:
            raise ValueError("failed launcher cleanup")


if __name__=="__main__":
    if not sys.flags.isolated or not __debug__:
        raise ValueError("isolated Python required")
    if sys.argv[1:]==["sleepers"]:
        workers.child = sleeping
        workers.serve()
    else:
        children, scans = map(int, sys.argv[1:])
        if children < 2 or scans < 1:
            raise ValueError("at least two children and one pass")
        with TemporaryDirectory() as scratch:
            print(json.dumps(run(children, scans, Path(scratch)), indent=2, sort_keys=True))
