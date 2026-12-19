"""Assemble a private, data-only Debian overlay. Never install or activate it."""
from pathlib import Path
import os
import subprocess
import sys

from build_recovery import HERE, build, sha

PIN='bf2173746e520b91ce53022bd6d200d2e875176b53b4c0cc1a4ce5888b0430f1'
NAME='sovereign-test-recovery-lab'
DATA=Path('usr/share')/NAME

def package(client,work):
    work.mkdir(mode=0o700)
    target=work/'stage'
    (target/'DEBIAN').mkdir(parents=True)
    (target/'DEBIAN/control').write_text(f"""Package: {NAME}
Version: 0.1.0~test1
Architecture: all
Maintainer: Private TEST lab <lab@example.invalid>
Description: Valueless TEST wallet and local archive adapter for disposable review
 Data only. Requires the matching private controller and gateway laboratory.
 No service, activation, operator data or automatic enrollment.
""")
    root=target/DATA
    root.parent.mkdir(parents=True)
    if build(client,root)!=PIN:
        raise ValueError('Client inventory')
    (root/'indexed.py').write_bytes((HERE/'indexed.py').read_bytes())
    for path in [target,*target.rglob('*')]:
        path.chmod(0o755 if path.is_dir() else 0o644)
        os.utime(path,(1700000000,1700000000))
    deb=work/(NAME+'.deb')
    subprocess.run(['dpkg-deb','--build','--root-owner-group','-Zgzip','-z6',target,deb],
                   check=True,env=dict(os.environ,SOURCE_DATE_EPOCH='1700000000'))
    subprocess.run(['dpkg-deb','-x',deb,work/'unpacked'],check=True)
    unpacked=work/'unpacked'/DATA
    if (unpacked/'indexed.py').read_bytes()!=(HERE/'indexed.py').read_bytes():
        raise ValueError('Archive adapter')
    print('UNSIGNED LAB DEB',sha(deb.read_bytes()),flush=True)
    return unpacked

if __name__=='__main__':
    package(*map(Path,sys.argv[1:]))
