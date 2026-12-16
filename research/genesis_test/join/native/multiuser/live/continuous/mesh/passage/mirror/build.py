"""Offline deterministic TEST NODE assembly from the frozen Beacon and locked Helia trees."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED

ROOT=Path(__file__).resolve().parent
BEACON='8e862ea67804f44df086e7b6ad62d0e9d4843a29c77bf5e430b696fe0456d539'
DEPS='21a03fce060a0f031436ff859dfccec8f091443b9d362ee45f07fe3e50ca57f2'
SOURCE={
    'archive.mjs':'49b69cd8d1a0b5d15b01fb24466514c31986b3dd76cdd7fc00f1d60082ab8078',
    'operator.mjs':'4b2bf1045d3189302ce739974432d9d9ae2913d6b96d5f3b11741225d524807b',
    'package-lock.json':'edf91d3cddc11e811db52a39c0248e9d1bb2095b535f3ad018c6b8b6a5f6dab1',
    'package.json':'434319671ac2186f7bd887e5b28e7af8edb0e291d2ab2b06d0810797ffe11cd4',
}
FILES='START-HERE.md resources.mjs survival.mjs check_survival.mjs storage.mjs mirror.mjs native.py panel.py panel.js index.html verify.py run.sh proof-mirror.service check.mjs'.split()

def digest(b):
    return sha256(b).hexdigest()

def require(ok):
    if not ok:
        raise ValueError('Wrong pinned input / Entrée différente')

def build(beacon,retention,output):
    require(digest(beacon.read_bytes())==BEACON)
    files={k:(ROOT/k).read_bytes() for k in FILES}
    with ZipFile(beacon) as z:
        files.update({'beacon/'+k:z.read(k) for k in z.namelist()})
    for k,pin in SOURCE.items():
        files[k]=(retention/k).read_bytes()
        require(digest(files[k])==pin)
    deps={}
    for p in sorted((retention/'node_modules').rglob('*')):
        if p.is_symlink() or not p.is_file() or p.name=='.package-lock.json':
            continue
        key=p.relative_to(retention).as_posix()
        data=p.read_bytes()
        deps[key]=digest(data)
        files[key]=data
    manifest=''.join(v+'  '+k+'\n' for k,v in deps.items()).encode()
    require(digest(manifest)==DEPS and len(deps)==8531)
    package(files,output)


def package(files,output):
    inventory=dict(role='proof-mirror-2',test_only=True,default_enabled=False,
        signer=False,wallet=False,release_signature=False,beacon=BEACON,ipfs=DEPS,
        js=json.loads(files['package.json'])['dependencies'],sources=SOURCE,
        node='24.24.0',python='3.12.16',platform='Debian 13 amd64')
    files['inventory.json']=(json.dumps(inventory,indent=2,sort_keys=True)+'\n').encode()
    files['MIRROR.sha256']=''.join(digest(v)+'  '+k+'\n' for k,v in sorted(files.items())).encode()
    with ZipFile(output,'x') as out:
        for name,b in sorted(files.items()):
            info=ZipInfo(name)
            info.create_system=3
            info.external_attr=0o100644<<16
            out.writestr(info,b,compress_type=ZIP_STORED if name.endswith('.zip') else ZIP_DEFLATED,compresslevel=6)
    print(digest(output.read_bytes()),output.name)
    print('MIRROR.sha256',digest(files['MIRROR.sha256']),len(files),output.stat().st_size)

if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
