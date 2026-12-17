"""Deterministic private TEST package. No chain producer, allocator or validator fixture."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

STREAM = 'ca5390adaa3c0e9f5498d1e3a6221bdec48282919d3385fa72223b2f7af6189c'
BASE = 'eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d'
HERE = Path(__file__).resolve().parent
FILES = ('START-HERE.md','run.sh','follow.py','project.py','prefix.py','observer.service',
         'check_projection.py','qualify.py','controls.py','peer/README.md','peer/observer.mjs',
         'peer/provider.mjs','peer/pipe.mjs','peer/swarm.mjs','peer/loop.mjs','peer/checks.mjs')


def digest(data):
    return sha256(data).hexdigest()


def build(source, dest):
    if digest(source.read_bytes())!=STREAM:
        raise ValueError('Wrong stream2 input')
    with ZipFile(source) as z:
        members = {'stream/'+k:z.read(k) for k in z.namelist()}
    if digest(members['stream/station1.zip'])!=BASE:
        raise ValueError('Wrong station1')
    with ZipFile(io.BytesIO(members['stream/station1.zip'])) as z:
        base_inventory = z.read('inventory.json')
    members.update({k:(HERE/k).read_bytes() for k in FILES})
    members['inventory.json'] = (json.dumps(dict(
        distribution='beacon1', status='unsigned private TEST', signing_seat=False,
        stream2=STREAM, station1=BASE, station1_inventory=digest(base_inventory),
        dependencies=json.loads(base_inventory), additional_runtime=['Python sqlite3','Node node:sqlite'],
        optional_tests=['qualify.py','check_projection.py','controls.py','peer/loop.mjs','peer/checks.mjs']
    ),sort_keys=True,indent=2)+'\n').encode()
    members['BEACON.sha256'] = ''.join(digest(v)+'  '+k+'\n' for k,v in sorted(members.items())).encode()
    with ZipFile(dest,'x') as out:
        for k,data in sorted(members.items()):
            obj = ZipInfo(k)
            obj.create_system = 3
            obj.external_attr = 0o100644 << 16
            out.writestr(obj,data,compress_type=ZIP_STORED if k.endswith('.zip') else ZIP_DEFLATED,
                         compresslevel=6)
    print(digest(dest.read_bytes()),dest.name)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
