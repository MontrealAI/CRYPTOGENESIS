"""Optional Linux cgroup v2 telemetry for the private TEST signer unit."""
import json
import os
from pathlib import Path
import time


def own_group():
    # Never substitute a machine-wide counter for a missing service group.
    for line in Path('/proc/self/cgroup').read_text().splitlines():
        if line.startswith('0::/'):
            path = Path(line[4:])
            if path.is_absolute() or '..' in path.parts or path.name != 'join-room-signer.service':
                break
            return Path('/sys/fs/cgroup') / path
    raise ValueError('Dedicated signer cgroup unavailable')


class MemoryWatch:
    def __init__(self, group, threshold=None):
        self.group = group
        self.threshold = threshold
        self.last = None
        self.next_log = 0

    def sample(self, phase, height):
        try:
            current = int((self.group / 'memory.current').read_text())
            events = dict(row.split() for row in (self.group / 'memory.events').read_text().splitlines())
            stats = dict(row.split() for row in (self.group / 'memory.stat').read_text().splitlines())
            record = dict(current=current, anon=int(stats['anon']), file=int(stats['file']),
                          shmem=int(stats['shmem']), oom=int(events['oom']), oom_kill=int(events['oom_kill']))
            if min(record.values()) < 0:
                raise ValueError('Invalid counter')
        except (OSError, KeyError, ValueError):
            if self.threshold is not None:
                raise ValueError('Cannot verify signer memory headroom') from None
            record = dict(available=False)
        high = self.threshold is not None and current >= self.threshold
        now = time.monotonic()
        if high or self.last != (phase, height) or now >= self.next_log:
            print('Signer memory', json.dumps(dict(phase=phase,height=height,high=high,**record)),flush=True)
            self.last = (phase, height)
            self.next_log = now + 30
        return high


def configured():
    value = os.environ.get('JOIN_TEST_DRAIN_BYTES')
    if value is None and os.environ.get('JOIN_TEST_MEMORY_WATCH') != '1':
        return None
    if value is not None and (not value.isdecimal() or int(value) <= 0):
        raise ValueError('Require a positive byte threshold')
    try:
        group = own_group()
    except (OSError, ValueError):
        if value is not None:
            raise
        print('Signer cgroup counters unavailable',flush=True)
        return None
    return MemoryWatch(group, None if value is None else int(value))
