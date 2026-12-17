"""Pre-start admission for the private multi-browser TEST. No signer file access."""
from pathlib import Path
import json
import sys

MIB = 1 << 20
# Same minimum as overlap/trial.sh, now also applied to each visible cgroup limit.
MINIMUM = 5632 * MIB


def count(s):
    if not s.isascii() or not s.isdecimal():
        raise ValueError('Bad counter')
    return int(s)


def counters(group):
    return {k:count(v) for k,v in (line.split() for line in
            (group/'memory.events').read_text().splitlines())}


def screen(proc=Path('/proc'), root=Path('/sys/fs/cgroup')):
    available, = [line.split()[1:] for line in (proc/'meminfo').read_text().splitlines()
                  if line.startswith('MemAvailable:')]
    if len(available)!=2 or available[1]!='kB':
        raise ValueError('Bad available memory')
    physical = count(available[0])*1024
    path, = [row[4:] for row in (proc/'self/cgroup').read_text().splitlines()
             if row.startswith('0::/')]
    relative = Path(path)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Unresolved cgroup')
    group = root / relative
    headroom = physical
    depth = 0
    while True:
        if group == root and depth and not (group/'memory.current').exists():
            break  # unified hierarchy root has no max on a non-container host
        used = count((group/'memory.current').read_text().strip())
        events = counters(group)
        if any(events[k] for k in ('oom','oom_kill')):
            raise ValueError('Prior cgroup OOM requires review')
        for name in ('memory.max', 'memory.high'):
            value = (group/name).read_text().strip()
            if value != 'max':
                headroom = min(headroom, max(0,count(value)-used))
        depth += 1
        if group == root:
            break
        group = group.parent
    return dict(host_available_MiB=physical//MIB, effective_MiB=headroom//MIB,
                groups=depth, minimum_MiB=MINIMUM//MIB, start=headroom>=MINIMUM,
                deployed=False)


def main():
    try:
        report = screen()
    except (OSError,ValueError,KeyError):
        report = dict(start=False, deployed=False, reason='Memory counters missing, invalid or previous OOM')
    print(json.dumps(report))
    return 0 if report['start'] else 2


if __name__ == '__main__':
    sys.exit(main())
