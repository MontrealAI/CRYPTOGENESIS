"""Stage a signer-free relay addition in a fresh directory. Never install or start it."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def copy(source,path):
    if source.is_symlink() or not source.is_file():
        raise ValueError('Regular inputs required')
    path.parent.mkdir(parents=True,exist_ok=True)
    with source.open('rb') as reader, path.open('xb') as out:
        shutil.copyfileobj(reader,out)


def build(source,dest):
    dest.mkdir(mode=0o700)
    for name in ('commission/single_host/private_service.py','commission/single_host/edge.py',
                 'commission/admission.py','mesh/passage/adapter/linked_front.py',
                 'mesh/passage/app/projection.py'):
        copy(ROOT/name,dest/name)
    for base,record,pin,output in (
        ('fronts','FRONTS.json','7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1','fronts'),
        ('builds/candidate','PASSAGE.json','d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348','candidate')):
        directory=dest/output
        copy(source/base/record,directory/record)
        manifest=(directory/record).read_bytes()
        if sha256(manifest).hexdigest()!=pin:
            raise ValueError('Unexpected software inventory')
        for name,expected in json.loads(manifest)['files'].items():
            if output=='fronts' and name not in ('front.py','relay.py'):
                continue
            member=Path('web')/name if output=='candidate' else Path(name)
            copy(source/base/member,directory/member)
            if sha256((directory/member).read_bytes()).hexdigest()!=expected:
                raise ValueError('Installed software mismatch')
    text=''.join(sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(dest))+'\n'
                 for p in sorted(dest.rglob('*')) if p.is_file())
    (dest/'INVENTORY').write_text(text)
    print('Inventory SHA-256',sha256(text.encode()).hexdigest())


if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=3 or os.geteuid()==0:
        raise SystemExit('Use an ordinary account with BUILD NEW_STAGE')
    build(*map(Path,sys.argv[1:]))
