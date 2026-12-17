"""Reproducible local-only TEST viewer. Use the published mesh1 and lockfile."""
from hashlib import sha256
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
MESH=HERE.parent/'genesis_test/join/native/multiuser/live/continuous/mesh'
PIN='997de417378a08b5ab05085020ccef6288bdbb8454e1e580de8ccb3deafe59e4'
DEPS='21a03fce060a0f031436ff859dfccec8f091443b9d362ee45f07fe3e50ca57f2'

def digest(data):
    return sha256(data).hexdigest()

def inventory(files):
    return ''.join(digest(data)+'  '+name+'\n' for name,data in files.items()).encode()

def build(mesh1,dest):
    if not __debug__ or digest(mesh1.read_bytes())!=PIN:
        raise ValueError('Published mesh1 required')
    r=MESH/'passage/retention'
    files={}
    for p in sorted((r/'node_modules').rglob('*')):
        if p.is_symlink() or not p.is_file() or p.name=='.package-lock.json':
            continue
        files[p.relative_to(r).as_posix()]=p.read_bytes()
    assert len(files)==8531 and digest(inventory(files))==DEPS,'Locked Helia dependencies required'
    with ZipFile(mesh1) as z:
        words='qualification/sovereign_key_recovery/english.txt'
        files['reader/'+words]=z.read(words)
        for name in (HERE/'reader-files.txt').read_text().splitlines():
            assert name.endswith('.py') and '..' not in name and not name.startswith('/')
            files['reader/'+name]=z.read(name)
    for name in ['archive.mjs','operator.mjs','package.json','package-lock.json','check_socket.py','verify_receipt.py']:
        files[name]=(r/name).read_bytes()
    for name in ['index.html','panel.py','panel.js','storage.mjs','native.py','prepare_fixture.py']:
        files[name]=(MESH/'passage/mirror'/name).read_bytes()
    for name in ['beacon/follow.py','stream/reader.py','beacon/evidence/h11.json.xz',
                 '../commission/archive_trial/mirror2.json','../commission/archive_trial/objects.json']:
        files[Path(name).name]=(MESH/name).read_bytes()
    for name in ['__main__.py','offline.js','offline.mjs','START-HERE.md']:
        files[name]=(HERE/name).read_bytes()
    files['CONTENTS.sha256']=inventory(dict(sorted(files.items())))
    with ZipFile(dest,'x') as out:
        for name,data in sorted(files.items()):
            info=ZipInfo(name)
            info.create_system=3
            info.external_attr=0o100644 << 16
            out.writestr(info,data)
    print(digest(dest.read_bytes()),dest.name)

if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
