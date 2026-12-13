"""TEST-only measurement. No changes to the installed application or replay verdict."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from threading import Event, Thread
from time import monotonic_ns, process_time_ns

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exact_history
from exact_ladder import POLICY, require
from ladder_index import digest
from process_tree import descendants


def counter(path, key):
    with Path(path).open() as f:
        return next(int(row.split()[1]) for row in f if row.split()[:1] == [key])


def cpu_us():
    # Include all waited descendants, including the clean cryptographic replay.
    uses = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return round(sum(u.ru_utime + u.ru_stime for u in uses) * 1e6)


def tree_pss():
    rows = {}
    for proc in Path('/proc').iterdir():
        if proc.name.isdecimal():
            try:
                rows[int(proc.name)] = proc, (proc/'stat').read_text().rsplit(')', 1)[1].split()
            except (OSError, IndexError):
                continue
    used = 0
    for pid in descendants(os.getpid(), rows):
        try:
            used += counter(rows[pid][0]/'smaps_rollup', 'Pss:')
        except (OSError, StopIteration):
            if pid == os.getpid():
                raise
            # An exited child may be absent. Report sampled peaks separately.
    return used


def free():
    fs = os.statvfs('.')
    return fs.f_bavail * fs.f_frsize


class ReplayMeter:
    """Measure the installed bridge once. Nested timings are already included."""
    def __init__(self):
        self.done = Event()
        self.initial = free()
        self.oom = counter('/proc/vmstat', 'oom_kill')
        self.start = cpu_us()
        self.peak = self.growth = self.samples = 0
        self.thread = Thread(target=self.observe, daemon=True)
        self.failed = False
        self.sample()
        self.thread.start()

    def sample(self):
        self.peak = max(self.peak, tree_pss())
        self.growth = max(self.growth, self.initial - free())
        self.samples += 1

    def observe(self):
        try:
            while not self.done.wait(0.25):
                self.sample()
        except Exception:
            self.failed = True

    def finish(self):
        self.done.set()
        self.thread.join()
        require(not self.failed, 'incomplete clean replay resource observations')
        self.sample()
        return dict(cpu_us=cpu_us()-self.start, samples=self.samples,
                    sampled_tree_pss_kib=self.peak, sampled_workspace_growth_bytes=self.growth,
                    self_hwm_kib=counter('/proc/self/status', 'VmHWM:'),
                    largest_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                    kernel_oom_kills=counter('/proc/vmstat', 'oom_kill')-self.oom)


def measure_history(path, pin, terminal, mode):
    """Identical input and canonical output for both readers. No new producer."""
    from hashlib import sha256
    require(mode in ('streamed', 'materialized') and digest(path) == pin, 'wrong history input')
    # Bound this disposable comparison by the measured spare memory on its host.
    available = counter('/proc/meminfo', 'MemAvailable:') * 1024
    cg = Path('/sys/fs/cgroup')
    if (cg/'memory.max').is_file():
        maximum = (cg/'memory.max').read_text().strip()
        if maximum != 'max':
            available = min(available, int(maximum) - int((cg/'memory.current').read_text()))
    spare = available * (100 - POLICY['capacity']['ram_headroom_percent']) // 100
    require(spare > 0, 'no spare memory for comparison')
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (min(spare, soft) if soft != resource.RLIM_INFINITY else spare, hard))
    start, cpu = monotonic_ns(), process_time_ns()
    data = (exact_history.read(path, terminal['height']) if mode == 'streamed'
            else json.loads(path.read_bytes()))
    rows = data.pop('transitions')
    expected = dict(terminal)
    expected["block_id"] = expected.pop("tip")
    require(data['terminal'] == expected and len(rows) == terminal['height'], 'wrong terminal')
    canonical = sha256(exact_history.encode(data))
    for i, row in enumerate(rows, 1):
        require(row['height'] == i, 'missing transition')
        canonical.update(b'\n' + exact_history.encode(row))
    result = dict(mode=mode, content=canonical.hexdigest(), rows=len(rows),
                  cpu_ns=process_time_ns()-cpu, elapsed_ns=monotonic_ns()-start,
                  peak_rss_kib=counter('/proc/self/status','VmHWM:'))
    require(digest(path) == pin, 'history changed during comparison')
    return result


def compare(path, pin, terminal):
    """Run after independent verification, on the restored a3 history only."""
    rows = [json.loads(subprocess.check_output(
        [sys.executable, '-IB', __file__, path, pin, json.dumps(terminal), mode]))
        for mode in ('materialized', 'streamed')]
    require(rows[0]['content'] == rows[1]['content'], 'different decoded histories')
    return dict(scope='read and hash TEST reconciliation only', input_sha256=pin,
                input_bytes=path.stat().st_size, readers=rows)


def validate_comparison(comparison, path):
    rows = comparison["readers"]
    require(comparison["input_sha256"] == digest(path) and comparison["input_bytes"] == path.stat().st_size
            and [row["mode"] for row in rows] == ["materialized", "streamed"]
            and rows[0]["content"] == rows[1]["content"]
            and all(row["rows"] == 819 and all(type(row[key]) is int and row[key] > 0
                    for key in ("peak_rss_kib", "cpu_ns", "elapsed_ns")) for row in rows),
            "wrong 250 history comparison")


if __name__ == '__main__':
    require(sys.flags.isolated and __debug__, 'isolated measurement required')
    print(json.dumps(measure_history(Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3]), sys.argv[4])))
