"""Offline Community TEST source staging. No keys, network, enrollment or signing."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

PIN = '121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45'
ORIGINAL = 'f1451c5747db481977bc0b1bf2aac89130108ad7'
ADAPTER = 'bf264e1505c202a2741acf8bb4a1357f3a539ecf'
OLD = b'61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'
DIRS = ('qualification', 'cryptogenesis', 'sovereign_compute')
SKIP = {'qualification/sovereign_key_recovery/desktop_trial/' + s + '.py'
        for s in ('botan_interop', 'graphical')}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def modules(root):
    return [p.relative_to(root).as_posix() for d in DIRS
            for p in sorted((root / d).rglob('*.py'), key=lambda p: p.as_posix())
            if p.relative_to(root).as_posix() not in SKIP]


def checked(root, name, expected):
    path = root / name
    require(path.resolve() == path and path.is_file(), name)
    data = path.read_bytes()
    require(digest(data) == expected, name)
    return data


def build(original, integrated, out):
    lock = checked(integrated, 'research/genesis_test/persistent_review/candidate/runtime.json', PIN)
    pins = json.loads(lock)['files']
    paths = modules(original)
    require(len(paths) == 770 and set(paths) == {
        n.removeprefix('baseline/') for n in pins if n.startswith('baseline/')
    }, 'unrecognized source inventory')
    require(paths == modules(integrated), 'adapter path drift')
    selected = json.loads(checked(integrated,
        'research/genesis_test/persistent_review/candidate/selection.json', pins['selection.json']))
    changes = []
    out.mkdir(mode=0o700)
    archive = out / 'core.zip'
    with zipfile.ZipFile(archive, 'x') as z:
        for name in paths:
            data = checked(original, name, pins['baseline/' + name])
            if data != (integrated / name).read_bytes():
                changes.append(name)
            z.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    require(len(changes) == 14 and set(changes) == set(selected), 'review changed paths')
    core = pins['web/core.zip']
    checked(out, 'core.zip', core)
    with zipfile.ZipFile(archive) as z:
        require(z.namelist() == paths, 'archive order')
        for name in paths:
            require(digest(z.read(name)) == pins['baseline/' + name], name)
    site = integrated / 'research/genesis_test/join/native/web'
    for name in ('worker.js', 'runtime.js', 'field.py', 'port.py', 'journal.js'):
        data = (site / name).read_bytes()
        if name == 'worker.js':
            require(data.count(OLD) == 1, 'unexpected worker')
            data = data.replace(OLD, core.encode('ascii'))
        require(digest(data) == pins['web/' + name], name)
        (out / name).write_bytes(data)
    info = dict(scope='UNSIGNED TEST source components only / Sources TEST non signées',
                original=ORIGINAL, adapters=ADAPTER, modules=len(paths), original_overrides=changes,
                reference_inventory=PIN, genesis=None, activation=False, public_opening=False)
    (out / 'scope.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n')
    lines = [digest(p.read_bytes()) + '  ' + p.name + '\n' for p in sorted(out.iterdir())]
    (out / 'SHA256SUMS').write_text(''.join(lines))
    print('Original modules', len(paths), 'overrides', len(changes))
    print(''.join(lines), end='')
    print('SHA256SUMS', digest((out / 'SHA256SUMS').read_bytes()))


if __name__ == '__main__':
    build(*(Path(s).resolve() for s in sys.argv[1:]))
