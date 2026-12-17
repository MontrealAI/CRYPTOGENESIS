"""Build and exercise a separate signer-free TEST observer. No installer hooks."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
NAME='sovereign-test-proof-observer'
DATA=Path('usr/share')/NAME

def checked(path,pin):
    b=path.read_bytes()
    if hashlib.sha256(b).hexdigest()!=pin:
        raise ValueError(path)
    return b.decode()

def stage(work):
    work.mkdir(mode=0o700)
    base=work/'package'
    root=base/DATA
    root.mkdir(parents=True)
    src=checked(HERE.parents[1]/'mesh/passage/adapter/linked_front.py',
                '05226fb348cbc8d6b28942c5ddda42daecd1bff7d07e7c06775e5bb458773b32')
    # Import only the CID and bounded regular-file primitives, never the relay.
    (root/'objects.py').write_text('import base64,json,os,re,stat\nfrom hashlib import sha256\nfrom pathlib import Path\n'+
                                   src[src.index('CID = re.compile'):src.index('class Index:')])
    service=checked(HERE/'read_only.py','2725d674c249967480e0d14504cc57723880c955dda92857abdc58e3abab286f')
    (root/'read_only.py').write_text(service.replace('from edge import linked_front as link','import objects as link'))
    (base/'DEBIAN').mkdir()
    (base/'DEBIAN/control').write_text(f"""Package: {NAME}
Version: 0.1.0~test1
Architecture: all
Depends: python3 (>= 3.12), python3-aiohttp
Maintainer: Private TEST lab <lab@example.invalid>
Description: Disabled historical TEST proof delivery module
 Loopback TLS only. No credentials, service activation or network settings.
""")
    for path in [base,*base.rglob('*')]:
        path.chmod(0o755 if path.is_dir() else 0o644)
        os.utime(path,(1700000000,1700000000))
    deb=work/(NAME+'.deb')
    subprocess.run(['dpkg-deb','--build','--root-owner-group','-Zgzip',base,deb],
                   check=True,env=dict(os.environ,SOURCE_DATE_EPOCH='1700000000'))
    dest=work/'unpacked'
    subprocess.run(['dpkg-deb','-x',deb,dest],check=True)
    extracted=dest/DATA
    if {p.name for p in extracted.iterdir()}!={'read_only.py','objects.py'}:
        raise ValueError('Unexpected runtime')
    tests=work/'tests'
    tests.mkdir()
    fixture='sustain/evidence/height13.json.xz'
    (work/fixture).parent.mkdir(parents=True)
    shutil.copyfile(HERE.parent/fixture,work/fixture)
    for name in ('test_read_only.py','test_restart.py'):
        script=(HERE/name).read_text().replace('from edge import linked_front as link',
            f'sys.path.insert(0,{str(extracted)!r})\nimport objects as link')
        (tests/name).write_text(script)
        subprocess.run([sys.executable,'-I','-B',tests/name],check=True)
    print('DISABLED OBSERVER',hashlib.sha256(deb.read_bytes()).hexdigest())

if __name__=='__main__':
    if not __debug__ or os.geteuid()==0:
        raise SystemExit('Unprivileged private TEST lab only')
    stage(Path(sys.argv[1]).resolve())
