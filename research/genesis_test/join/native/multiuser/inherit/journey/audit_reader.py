"""Offline readback of the exact static publication. Trust pins from a separate revision."""
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from reconcile import reconstruct, replay

here = Path(__file__).resolve().parent


def check(root, evidence):
    lines = (root / 'SHA256SUMS').read_text().splitlines()
    files = sorted(p for p in root.rglob('*') if p.is_file() and p != root/'SHA256SUMS')
    expected = [hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(root).as_posix() for p in files]
    if lines != expected or any(p.is_symlink() for p in files):
        raise ValueError('Unrecognized inventory or file changed')
    blocked = {'phone.js', 'role.js', 'session.json', 'operators.js', 'recovery.js', 'chain.json',
               'journal.js', 'lab.html', 'lab.js', 'sealed.json', 'build.json', 'run.json'}
    if {p.name for p in files} & blocked:
        raise ValueError('Unexpected private application file')
    catalog = json.loads((root/'catalog.js').read_text().removeprefix('const chain='))
    if catalog['pins'] != json.loads((evidence/'anchor.json').read_bytes()):
        raise ValueError('Wrong release anchor')
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        for key in ('run.json', 'anchor.json'):
            (path/key).symlink_to((evidence/key).resolve())
        (path/'blocks').symlink_to((root/'ipfs').resolve(),target_is_directory=True)
        run, doc, count = reconstruct(path)
        if count != len(list((root/'ipfs').iterdir())) or count != 4*catalog['height']+1:
            raise ValueError('Inventory mismatch')
        end, _, rows = replay(doc, True, recover=True)
        wanted = []
        for i, (row, record) in enumerate(zip(rows, run['blocks'], strict=True)):
            tx, = doc['seals'][i]['native_block']['body']['transactions']
            body = tx['body']
            if row['ids'] != record['ids'] or row['certificate'] != sorted(record['voters']):
                raise ValueError('Uncertified record')
            if body['kind']=='transfer' or body['payload'].get('action','').startswith('job_'):
                wanted.append(dict(h=i+1,cid=record['cid'],id=row['ids'][0]))
        if catalog['receipts'] != wanted:
            raise ValueError('Receipt selector mismatch')
        return dict(height=end.height, tip=end.tip, state=end.state_commitment(), blocks=count,
                    files=len(files), bytes=sum(p.stat().st_size for p in files), receipts=wanted,
                    manifest_sha256=hashlib.sha256((root/'SHA256SUMS').read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for this lab')
    print(json.dumps(check(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else here/'evidence'),indent=2))
