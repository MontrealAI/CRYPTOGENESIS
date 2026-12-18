"""Offline TEST browser profile. No Genesis, server, signing or launch authority."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

LOCK = '64f02dc9f0a99659e573c75e8f942f178a908f3a001843b79d41198188f85bab'
RUNTIME = '121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45'
INDEX = Path(__file__).with_name('app.json')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cid(data):
    digest = bytes.fromhex('01551220') + hashlib.sha256(data).digest()
    return 'b' + base64.b32encode(digest).decode().lower().rstrip('=')


def record(data):
    return dict(bytes=len(data), sha256=sha(data),
                chunks=[cid(data[i:i+524288]) for i in range(0, len(data), 524288)])


def index(files):
    payload = json.dumps(dict(schema='join-native-app-1', files=files),
                         separators=(',', ':')).encode()
    return dict(root=cid(payload), files=files)


def trusted():
    data = INDEX.read_bytes()
    require(sha(data) == LOCK, 'inventory digest')
    obj = json.loads(data)
    require(index(obj['files']) == obj, 'inventory CID')
    return obj


def read(root, name):
    path = root
    require(not path.is_symlink(), 'linked root')
    for part in Path(name).parts:
        path = path / part
        require(not path.is_symlink(), 'linked file or directory')
    require(path.is_file(), name)
    return path.read_bytes()


def verify(web):
    obj = trusted()
    entries = set()
    for p in web.rglob('*'):
        require(not p.is_symlink() and (p.is_dir() or p.is_file()), 'unexpected entry')
        if p.is_file():
            entries.add(p.relative_to(web).as_posix())
    require(entries == set(obj['files']), 'incomplete or extra files')
    for name, expected in obj['files'].items():
        require(record(read(web, name)) == expected, name)
    return obj['root']


def stage(kit, ui, output):
    obj = trusted()
    raw = read(kit, 'runtime.json')
    require(sha(raw) == RUNTIME, 'runtime digest')
    selected = {k[4:]: v for k, v in json.loads(raw)['files'].items() if k.startswith('web/')}
    require(len(selected) == 17 and len(obj['files']) == 29, 'profile')
    for name, digest in selected.items():
        require(obj['files'][name]['sha256'] == digest, name)
    verified = {}
    for name, expected in obj['files'].items():
        data = read(kit, 'web/'+name) if name in selected else read(ui, name)
        require(record(data) == expected, name)
        verified[name] = data
    output.mkdir(mode=0o700)
    for name, data in verified.items():
        path = output/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return verify(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('web', type=Path)
    parser.add_argument('--stage', nargs=2, type=Path, metavar=('KIT', 'UI'))
    args = parser.parse_args()
    print(stage(*args.stage, args.web) if args.stage else verify(args.web))
