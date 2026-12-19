"""Read-only host inventory. No network, credential access, or installation."""
import json
import os
import platform
from pathlib import Path
import shutil
import sys


def inventory():
    osinfo = platform.freedesktop_os_release()
    memory = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name, value = line.split(':', 1)
        if name in ('MemTotal', 'MemAvailable', 'SwapTotal'):
            memory[name] = int(value.split()[0]) * 1024
    disk = shutil.disk_usage(Path.home())
    return dict(os=osinfo['ID'], version=osinfo['VERSION_ID'], machine=platform.machine(),
                cpus=len(os.sched_getaffinity(0)), memory_bytes=memory,
                home_total_bytes=disk.total, home_free_bytes=disk.free,
                python=platform.python_version(), unprivileged=os.geteuid() != 0)


if __name__ == '__main__':
    data = inventory()
    target = (data['os'],data['version'],data['machine'],data['cpus'],data['unprivileged'])
    ok = target == ('ubuntu','24.04','x86_64',2,True)
    print(json.dumps(data, sort_keys=True))
    print('HOLD • No service started / Aucun service démarré')
    sys.exit(0 if ok else 1)
