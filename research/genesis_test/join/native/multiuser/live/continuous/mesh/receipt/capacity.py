"""Read-only, redacted Debian trial sizing. No network or signer file access."""
import argparse
import json
import os
from pathlib import Path
import platform
import time

GIB = 1024**3
# Exact MemAvailable thresholds in the corresponding private harnesses (KiB).
MINIMUM = {'two_front_claims':4194304,'sequential_gap':3473408,'integration1':5767168}


def available(memory, groups):
    free=memory
    for maximum, current in groups:
        if maximum!='max':
            free=min(free, max(0,int(maximum)-current)//1024)
    return free


def snapshot(mount):
    values={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key,amount,*_=line.split()
        if key in ('MemAvailable:','MemTotal:'):
            values[key[:-1]]=int(amount)
    disk=os.statvfs(mount)
    quotas=[]
    cpu=len(os.sched_getaffinity(0))
    base=Path('/sys/fs/cgroup')
    rel=next((line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
              if line.startswith('0::')),None)
    visible=False
    if rel is not None and '..' not in Path(rel).parts:
        group=base/rel.lstrip('/')
        visible=(base/'cgroup.controllers').is_file() and group.is_dir()
        if visible:
            while True:
                if (group/'memory.max').exists():
                    quotas.append(((group/'memory.max').read_text().strip(),int((group/'memory.current').read_text())))
                if (group/'cpu.max').exists():
                    cap,period=(group/'cpu.max').read_text().split()
                    if cap!='max':
                        cpu=min(cpu,int(cap)/int(period))
                if group==base:
                    break
                group=group.parent
    info=platform.freedesktop_os_release()
    return dict(debian13_amd64=info['ID']=='debian' and info['VERSION_ID']=='13'
                and platform.machine()=='x86_64',cpu_ceiling=cpu,visible_cgroup_v2=visible,
                kernel_ram_kib=values['MemTotal'],available_kib=available(values['MemAvailable'],quotas),
                filesystem_bytes=disk.f_blocks*disk.f_frsize,free_bytes=disk.f_bavail*disk.f_frsize)


def report(first,last,minimum,elapsed):
    growth=first['free_bytes']-last['free_bytes']
    return dict(scope='Capacity sample only. Placement unconfirmed.',initial=first,final=last,
                elapsed_seconds=round(elapsed,3),lowest_observed_kib=minimum,
                trial_shortfall_kib={k:max(0,v-minimum) for k,v in MINIMUM.items()},
                initial_free_shortfall_bytes=max(0,8*GIB-first['free_bytes']),
                net_filesystem_growth_bytes=growth,
                filesystem_growth_bytes_per_hour=round(growth*3600/elapsed) if elapsed>=60 else None,
                verify_externally=['4 dedicated vCPUs and 8 GiB assigned RAM',
                    '12 GiB or larger encrypted persistent disk and unattended recovery',
                    'enforced zero incremental cost, physical independence and exclusive custody'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('volume',type=Path,help='Existing directory on target filesystem')
    p.add_argument('--seconds',type=int,default=0)
    args=p.parse_args()
    if args.seconds<0 or not args.volume.is_dir():
        p.error('Expected nonnegative duration and a directory')
    start=time.monotonic()
    first=last=snapshot(args.volume)
    minimum=first['available_kib']
    while (remaining:=start+args.seconds-time.monotonic())>0:
        time.sleep(min(1,remaining))
        last=snapshot(args.volume)
        minimum=min(minimum,last['available_kib'])
    print(json.dumps(report(first,last,minimum,time.monotonic()-start),indent=2))
