"""Read-only Ubuntu screening and accounting inside an existing private TEST scope."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import time

GIB = 1 << 30
LIMITS = dict(initial_free=50*GIB, stop_free=12*GIB, stop_growth=32*GIB,
              memory=8*GIB, cpus=4, tx=128*GIB, writes=256*GIB,
              max_background_busy_pct=5, max_io_pressure_pct=2)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def kv(path):
    return {k: int(v) for k, v in (line.split() for line in path.read_text().splitlines())}


def volume(root):
    st = os.statvfs(root)
    return st.f_bavail * st.f_frsize


def device(root):
    info = root.stat().st_dev
    p = (Path('/sys/dev/block') / f'{os.major(info)}:{os.minor(info)}').resolve(strict=True)
    if (p / 'partition').exists():
        p = p.parent
    return p


def screen(root):
    root = root.absolute()
    facts = dict(ubuntu=platform.freedesktop_os_release()['ID'] == 'ubuntu',
                 x86_64=platform.machine() == 'x86_64', free=volume(root),
                 dedicated_directory=root == root.resolve() and root.is_dir() and
                 root != Path('/') and os.access(root, os.W_OK),
                 cgroup2=Path('/sys/fs/cgroup/cgroup.controllers').is_file(),
                 loopback_only=False)
    try:
        facts['loopback_only'] = {name for _, name in socket.if_nameindex()} == {'lo'}
    except OSError:
        pass
    try:
        block = device(root)
        facts['nonrotating'] = int((block/'queue/rotational').read_text()) == 0
        facts['block_bytes'] = int((block/'size').read_text()) * 512
        facts['direct'] = not any((block/'slaves').iterdir()) and not block.is_relative_to('/sys/devices/virtual')
    except (OSError, ValueError):
        facts['direct'] = False
    reasons = [k for k in ('ubuntu', 'x86_64', 'dedicated_directory', 'cgroup2',
                           'nonrotating', 'direct', 'loopback_only') if not facts.get(k)]
    if facts['free'] < LIMITS['initial_free']:
        reasons.append('initial_free')
    if 7_000_000_000_000 <= facts.get('block_bytes', 0) <= 9_000_000_000_000:
        reasons.append('possible_archive_disk')
    return dict(facts=facts, limits=LIMITS, holds=reasons, dispatch=False)


def group():
    entry, = [l[3:] for l in Path('/proc/self/cgroup').read_text().splitlines() if l.startswith('0::')]
    path = (Path('/sys/fs/cgroup') / entry.lstrip('/')).resolve(strict=True)
    check(path.is_relative_to('/sys/fs/cgroup') and path != Path('/sys/fs/cgroup'),
          'use a fresh, dedicated cgroup v2 scope')
    return path


def cpu_sample(cpus):
    return {key: [int(v) for v in raw[:8]] for key, *raw in
            map(str.split, Path('/proc/stat').read_text().splitlines())
            if key in {f'cpu{c}' for c in cpus}}


def busy(a, b):
    check(a and a.keys() == b.keys(), 'CPU set changed')
    delta = [sum(b[k][i]-a[k][i] for k in a) for i in range(8)]
    check(sum(delta) > 0, 'no ticks')
    return round((1 - delta[3]/sum(delta))*100, 3)


def pressure():
    row = Path('/proc/pressure/io').read_text().splitlines()[0]
    return int(row.split('total=')[1])


def check_scope():
    cg = group()
    cpus = sorted(os.sched_getaffinity(0))
    quota, period = (cg/'cpu.max').read_text().split()
    check(len(cpus) == LIMITS['cpus'] and int(quota) == len(cpus)*int(period), 'CPU budget')
    check(int((cg/'memory.max').read_text()) == LIMITS['memory']
          and (cg/'memory.swap.max').read_text().strip() == '0', 'RAM/swap budget')
    check({int(v) for v in (cg/'cgroup.procs').read_text().split()} == {os.getpid()}
          and not any(p.is_dir() for p in cg.iterdir()), 'scope already occupied')
    check(os.geteuid() != 0, 'use unprivileged TEST account')
    check({name for _, name in socket.if_nameindex()} == {'lo'}, 'loopback-only namespace')
    check('lo' in network_counters(), 'namespace counters unavailable')
    return cg, cpus


def quiet(cpus, seconds=30):
    a, t, p = cpu_sample(cpus), time.monotonic_ns(), pressure()
    time.sleep(seconds)
    noise = busy(a, cpu_sample(cpus))
    io = round((pressure()-p)*100000/(time.monotonic_ns()-t), 3)
    check(noise <= LIMITS['max_background_busy_pct'] and io <= LIMITS['max_io_pressure_pct'],
          f'postpone, background busy {noise}% or I/O pressure {io}%')
    return dict(cpu_pct=noise, io_pct=io, seconds=seconds)


def network_counters():
    interfaces = {}
    for line in Path('/proc/self/net/dev').read_text().splitlines()[2:]:
        name, fields = line.split(':', 1)
        interfaces[name.strip()] = int(fields.split()[8])
    check(set(interfaces) == {'lo'}, 'require private loopback')
    return interfaces


def snapshot(cg, root):
    # lo is TX once, never TX+RX. Private scope includes all children, including exited processes.
    io = [dict(field.split('=') for field in row.split()[1:])
          for row in (cg/'io.stat').read_text().splitlines()]
    cpu = kv(cg/'cpu.stat')
    return dict(ns=time.monotonic_ns(), cpu_us=cpu['usage_usec'],
                host_busy=cpu_sample(os.sched_getaffinity(0)), io_pressure_us=pressure(),
                throttled_us=cpu.get('throttled_usec'), memory_peak=int((cg/'memory.peak').read_text()),
                memory_current=int((cg/'memory.current').read_text()),
                oom_kill=kv(cg/'memory.events')['oom_kill'], free=volume(root),
                tx=network_counters()['lo'],
                writes=sum(int(r['wbytes']) for r in io), io_devices=len(io))


def limits(start, now):
    for field in ('cpu_us', 'ns', 'tx', 'writes'):
        check(now[field] >= start[field], 'counter reset '+field)
    check(now['free'] > LIMITS['stop_free'], 'reserve')
    check(start['free'] - now['free'] < LIMITS['stop_growth'], 'volume growth')
    check(now['memory_peak'] < LIMITS['memory'] and now['oom_kill'] == 0, 'memory')
    for field in ('tx', 'writes'):
        check(now[field]-start[field] < LIMITS[field], field)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--scope', action='store_true', help='also verify isolated scope and sample contention')
    args = p.parse_args()
    out = screen(args.directory)
    if args.scope and not out['holds']:
        try:
            cg, cores = check_scope()
            out.update(cores=cores, quiet=quiet(cores), accounting=snapshot(cg, args.directory))
        except (OSError, ValueError) as error:
            out['holds'].append(str(error))
    print(json.dumps(out, sort_keys=True, indent=2))
    return 2 if out['holds'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
