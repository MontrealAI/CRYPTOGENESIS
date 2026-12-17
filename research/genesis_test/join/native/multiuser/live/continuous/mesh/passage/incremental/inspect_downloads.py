"""Read-only nested byte checks for the fixed linked1 inputs, without installing services."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile

ASSEMBLY = '368e6225e2d1b5fbe39e0b7f3f2096c0d0fff0e10d97ca4f23de24afdb98141c'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def verify_file(path,expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
            raise ValueError('Unexpected download')


def check(assembly,node,debian):
    if not __debug__:
        raise RuntimeError('Checks required')
    record=assembly.read_bytes()
    assert digest(record)==ASSEMBLY
    spec=json.loads(record)
    verify_file(node,spec['node']['sha256'])
    verify_file(debian,spec['release_inputs']['Private-Linux-amd64.tar.gz'])
    names={'private/repo/research/genesis_test/join/native/multiuser/live/restart/'+n+'.py'
           for n in ('exchange','intake','service')}
    inputs={}
    with tarfile.open(debian,mode='r|gz') as t:
        for item in t:
            if item.name in names:
                assert item.isfile() and item.size<65536 and item.name not in inputs
                inputs[item.name]=digest(t.extractfile(item).read())
    assert set(inputs)==names
    published={Path(k).name:v for k,v in inputs.items()}
    assert published=={'exchange.py':spec['publisher_sha256'],
                       'service.py':'53dd94e62f7321e091fa08a7c29f3ce9f015b004faa2fd419ebabdf505d7e2f1',
                       'intake.py':'40faed9169ee67daf047cef10bbbb11904c2cc69b01b8b8298810030f392f51c'}
    with ZipFile(node) as z:
        index=z.read('BEACON.sha256')
        assert digest(index)==spec['node']['sha256_inventory']
        members={path:sha for sha,path in (row.split('  ',1) for row in index.decode().splitlines())}
        assert len(z.namelist())==len(members)+1 and set(z.namelist())==set(members)|{'BEACON.sha256'}
        assert all(digest(z.read(k))==v for k,v in members.items())
        inv=json.loads(z.read('inventory.json'))
        assert inv['signing_seat'] is False and inv['station1']==members['stream/station1.zip']
        assert inv['station1']==spec['node']['station1_sha256'] and inv['stream2']==spec['node']['stream2_sha256']
        overlap={k[12:]:v for k,v in spec['source_sha256'].items() if k.startswith('mesh/beacon/')
                 and k!='mesh/beacon/candidate.json'}
        assert len(overlap)==8 and all(members[k]==v for k,v in overlap.items())
    return dict(assembly_sha256=ASSEMBLY,published_debian=published,node_entries=len(members)+1,
                shared_node_files=len(overlap),signing_seat=False,release_authority=False,
                distribution_signature=False,public_writes=False)


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
