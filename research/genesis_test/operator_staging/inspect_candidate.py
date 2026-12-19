"""Offline #269 staged-file inspection only. Does not execute the candidate."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

PIN = '121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45'
CORE = '4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(root):
    require(root.is_dir() and not root.is_symlink(), 'directory')
    entries = set()
    for p in root.rglob('*'):
        require(not p.is_symlink() and (p.is_file() or p.is_dir()), 'unexpected file type')
        if p.is_file():
            entries.add(p.relative_to(root).as_posix())
    raw = (root/'runtime.json').read_bytes()
    require(sha(raw) == PIN, 'runtime pin')
    lock = json.loads(raw)
    files = lock['files']
    require(entries == set(files) | {'runtime.json'}, 'inventory')
    require(lock['python'] == sys.version and
            sha(Path('/proc/self/exe').read_bytes()) == lock['executable'], 'interpreter')
    for name, digest in files.items():
        require(sha((root/name).read_bytes()) == digest, name)
    modules = {k.removeprefix('baseline/'): v for k,v in files.items() if k.startswith('baseline/')}
    require(len(modules) == 770 and files['web/core.zip'] == CORE, 'profile')
    with zipfile.ZipFile(root/'web/core.zip') as z:
        require(sorted(z.namelist()) == sorted(modules), 'browser inventory')
        for name, digest in modules.items():
            require(sha(z.read(name)) == digest, 'browser module '+name)
    return dict(scope='staged files only', runtime=PIN, browser_core=CORE,
                source='f1451c5747db481977bc0b1bf2aac89130108ad7',
                modules=len(modules), files=len(files), interpreter=lock['executable'],
                worker=files['web/worker.js'], service=files['service.py'],
                genesis_authorized=False, signing_authorized=False)


if __name__ == '__main__':
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'use -ISB')
    print(json.dumps(inspect(Path(sys.argv[1])), sort_keys=True))
