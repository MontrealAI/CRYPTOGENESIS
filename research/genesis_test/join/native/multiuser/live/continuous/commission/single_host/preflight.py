"""Read-only Ubuntu host or Debian guest inventory. No network or signer state reads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

MANIFEST = '440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c'
GIB = 1 << 30


def check_assets(folder):
    index = folder/'SHA256SUMS'
    if index.is_symlink() or not index.is_file() or index.stat().st_size != 343:
        raise ValueError('Missing release index')
    data = index.read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST:
        raise ValueError('Release index changed')
    for line in data.decode().splitlines():
        wanted, name = line.split()
        path = folder/name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing asset '+name)
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest() != wanted:
                raise ValueError('Wrong asset '+name)


def command(*args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=5)
        return p.stdout.strip() if not p.returncode else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def assess(target, volume):
    release = platform.freedesktop_os_release()
    guest = target=='guest'
    info = {k:int(v.split()[0]) for k,v in (row.split(':',1) for row in
            Path('/proc/meminfo').read_text().splitlines()) if k in ('MemTotal','MemAvailable')}
    total, _, free = shutil.disk_usage(volume)
    capacity = dict(cpus=len(os.sched_getaffinity(0)), memory_MiB=info['MemTotal']//1024,
                    available_MiB=info['MemAvailable']//1024, disk_GiB=total//GIB, free_GiB=free//GIB)
    tests = dict(os=(release['ID'],release['VERSION_ID'])==(
        ('debian','13') if guest else ('ubuntu','24.04')),
        amd64=platform.machine()=='x86_64',
        clock=command('timedatectl','show','-p','NTPSynchronized','--value')=='yes',
        systemd=Path('/run/systemd/system').is_dir(),
        four_cpu_start=capacity['cpus']>=4,
        free_space=free>=8*GIB if guest else free>=12*GIB)
    if guest:
        # A guest allocated 8192 MiB reports a smaller usable MemTotal.
        tests.update(memory_screen=capacity['memory_MiB']>=7500,
                     python=command('/usr/bin/python3','-c','import sys; print(sys.version_info.minor)')=='13',
                     openssl=(command('openssl','version') or '').startswith('OpenSSL 3.5.'),
                     required_tools=all(shutil.which(x) for x in
                         ('certutil','sha256sum','tar','gzip','unzip','runuser','systemctl','flock')))
        for package in ['python3-cryptography','dbus','libnss3-tools','libexpat1','libstdc++6','fonts-dejavu-core',
                        'coreutils','util-linux','tar','gzip','passwd','unzip']:
            tests[package]=command('dpkg-query','-W','-f=${db:Status-Status}',package)=='installed'
        tests['empty_guest']=all(not os.path.lexists(p) for p in
            ('/opt/join-test','/opt/private','/var/lib/join-test','/var/lib/join-room',
             '/etc/systemd/system/join-room.service','/etc/systemd/system/join-room-signer.service'))
    else:
        tests.update(guest_headroom=capacity['available_MiB']>=8192)
    return dict(target=target, resources=capacity, screening=tests,
                manual=['exclusive operator','encrypted persistent capacity','VM and guest boot',
                        'clock after boot','sleep and power policy','backup and hard cost caps'],
                commissioned=False, public_access=False)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',choices=('host','guest','assets'))
    p.add_argument('volume',type=Path,help='existing volume directory or folder with the five downloads')
    args=p.parse_args()
    if not args.volume.is_dir():
        p.error('Select an existing directory on the intended volume.')
    if args.target=='assets':
        check_assets(args.volume)
        print('Five release files verified. No installation.')
    else:
        result = assess(args.target,args.volume)
        print(json.dumps(result,indent=2))
        sys.exit(0 if all(result['screening'].values()) else 2)
