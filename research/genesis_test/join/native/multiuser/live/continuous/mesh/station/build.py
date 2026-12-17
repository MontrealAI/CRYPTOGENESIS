"""Build the signer-free extension on top of the pinned field1 inventory."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from install import FIELD

HERE = Path(__file__).resolve().parent
PREFIX = 'research/genesis_test/join/native/multiuser/live/continuous/mesh/'


def digest(data):
    return sha256(data).hexdigest()


def build(source, output):
    if digest(source.read_bytes()) != FIELD:
        raise ValueError('Wrong field1 ZIP')
    with ZipFile(source) as z:
        members = {p: z.read(p) for p in z.namelist()}
    additions = {PREFIX+'station/'+p: (HERE/p).read_bytes() for p in
                 ('station.mjs', 'cli.mjs', 'lookup.py', 'tests.mjs')}
    for p in ('station.sh', 'START-HERE.md', 'install.py', 'observer.service'):
        additions[p] = (HERE/p).read_bytes()
    additions['STATION.version'] = b'station1\n'
    lock = json.loads(members[PREFIX+'node_modules/.package-lock.json'])
    inventory = dict(base_sha256=FIELD, status='unsigned private TEST', release='station1',
                     external=['Linux amd64', 'util-linux flock', 'Node 24.24.0', 'Python 3.12.16',
                               'OpenSSL 3.5.10', 'wasmtime 51.0.0', 'aiohttp 3.14.5', 'playwright 1.62.0'],
                     javascript=lock['packages'], bundled_sources='SHA256SUMS + FIELD.sha256 + STATION.sha256')
    additions['inventory.json'] = (json.dumps(inventory, sort_keys=True, indent=2)+'\n').encode()
    additions['STATION.sha256'] = ''.join(digest(b)+'  '+p+'\n' for p,b in sorted(additions.items())).encode()
    if members.keys() & additions.keys():
        raise ValueError('Base collision')
    with ZipFile(output, 'x') as z:
        for name, data in sorted({**members, **additions}.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=6)
    print(digest(output.read_bytes()), output.name)


if __name__ == '__main__':
    build(*map(Path, sys.argv[1:]))
