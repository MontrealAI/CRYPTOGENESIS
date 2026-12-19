"""Export only the fixed historical TEST reader and nine proofs as raw IPFS blocks."""
import base64
import json
import os
from hashlib import sha256
from pathlib import Path
import sys
from types import MappingProxyType

sys.path.insert(0, str(Path(__file__).resolve().parent))
from one_origin import Reader, digest, inventory, ro, window

PINS = {'/': '5e0997779f17124f0c4611276f9633ab178812cb22a858b51e10baf3c1cbd012',
        '/app.bin': 'c2c9f94162dd2726e4c414ccb3bba440243455d83d46b6ff7a3051f74a4c2b93'}
ROOT = 'bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri'


def cid(data):
    raw = b'\x01\x55\x12\x20' + sha256(data).digest()
    return 'b' + base64.b32encode(raw).decode().lower().rstrip('=')


def require(value):
    if not value:
        raise ValueError('Unrecognized historical TEST inventory')


def export(pocket, folder):
    app, proofs = inventory(pocket)
    require({k: digest(v) for k, v in app.items()} == PINS)
    blocks = {}
    def add(data):
        key = cid(data)
        blocks[key] = data
        return key
    parts = {path: [add(data[i:i+ro.MAX]) for i in range(0, len(data), ro.MAX)]
             for path, data in app.items()}
    keys = sorted(add(data) for data in proofs.values())
    require(tuple(keys) == window.approved())
    index = json.dumps({'app': parts, 'proofs': keys, 'version': 1},
                       sort_keys=True, separators=(',', ':')).encode()
    require(add(index) == ROOT and len(blocks) == 21)
    folder.mkdir(mode=0o700)
    for name, data in blocks.items():
        with (folder/name).open('xb') as f:
            f.write(data)
    return sum(map(len, blocks.values()))


def restore(folder):
    def block(key):
        path = folder/key
        require(not path.is_symlink() and path.is_file())
        with path.open('rb') as f:
            data = f.read(ro.MAX+1)
        require(0 < len(data) <= ro.MAX and cid(data) == key)
        return data
    index = json.loads(block(ROOT))
    require(index['version'] == 1 and tuple(index['proofs']) == window.approved())
    app = {path: b''.join(map(block, ids)) for path, ids in index['app'].items()}
    require({k: digest(v) for k, v in app.items()} == PINS)
    proofs = {'/ipfs/'+k+'?format=raw': block(k) for k in index['proofs']}
    return MappingProxyType(app), MappingProxyType(proofs)


class PreservedReader(Reader):
    """Reuse the original host and external meter. Never arm or create state."""
    load_inventory = staticmethod(restore)


if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated:
        sys.exit('Run unprivileged with python -IB')
    os.umask(0o077)
    size = export(Path(sys.argv[1]), Path(sys.argv[2]))
    restore(Path(sys.argv[2]))
    print(ROOT, size)
