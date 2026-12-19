"""Engineering-only native replay of actual receiver bytes. No signing or serving."""
import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

HERE = Path(__file__).resolve().parent
MESH = 'research/genesis_test/join/native/multiuser/live/continuous/mesh'
U1 = '5aee91e795d719f66178cd9da0c78ea2841b71a1f7dabd8feac0abdb9745c13a'
HISTORY = '2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab'
PINS = '14865b4b2cede1c78ebdd92f25f1989deca40c42a5896620a3723477ecc9ae3d'
TARGET = '3b8f4ab458f76516400dfbf232a85a971d5b4d9f1c897da5bfcabcacf2995969'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def exact(path, size, digest):
    need(not path.is_symlink() and path.is_file(), 'Regular file required')
    with path.open('rb') as f:
        data = f.read(size + 1)
    need(len(data) == size and sha(data) == digest, 'Unexpected input')
    return data


def raw(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def prepare(path, work):
    # Reconstruct only this pinned public graph in disposable staging. The
    # native reader, never this reconstruction, decides admission into Helia.
    data = exact(path, 3400840, HISTORY)
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    decoded = decoder.decompress(data, max_length=8 << 20)
    need(decoder.eof and not decoder.unused_data, 'Unbounded history')
    doc = json.loads(decoded)
    need(raw(doc) == decoded and len(doc['rows']) == 11, 'Noncanonical history')
    source = work / 'staging'
    source.mkdir()
    for name, digest in [('pins', PINS), ('target', TARGET)]:
        b = raw(doc[name])
        need(sha(b) == digest, 'Anchor mismatch')
        (work / (name + '.json')).write_bytes(b)

    def put(obj):
        b = raw(obj)
        key = 'b' + base64.b32encode(bytes.fromhex('01551220' + sha(b))).decode().lower().rstrip('=')
        with (source / key).open('xb') as f:
            f.write(b)
        return key

    profile = put(doc['profile'])
    previous = None
    for height, row in enumerate(doc['rows'], 1):
        refs = {k: put(row[k]) for k in ('checkpoints', 'receipts', 'seals')}
        if height == 1:
            first = put(dict(schema='join-native-history-1', profile=profile,
                             **{k: [v] for k, v in refs.items()}))
            need(first == doc['pins']['cid'], 'Incorrect first manifest')
        previous = put(dict(schema='node-native-chunk-1', height=height, previous=previous,
                            profile=profile, **refs))
    need(previous == doc['target']['root'] and len(list(source.iterdir())) == 46,
         'Incomplete graph')
    return source


def unpack(kit, app):
    # Verify the bytes actually consumed and omit the unrelated u1 sample.
    with zipfile.ZipFile(io.BytesIO(exact(kit, 117651968, U1))) as z:
        for name in z.namelist():
            if name.startswith(('node_modules/', 'reader/')) or name in {
                'native.py', 'reader.py', 'follow.py', 'archive.mjs', 'operator.mjs',
                'storage.mjs', 'package.json'
            }:
                z.extract(name, app)
    shutil.copyfile(HERE / 'check.mjs', app / 'check.mjs')
    base = app / 'reader'
    mesh = base / MESH
    paths = [app, mesh, mesh.parent, mesh.parents[1], mesh.parents[2], mesh.parents[3]/'web', base]
    python = Path(sys.executable).parent / 'python'
    need(python.samefile(sys.executable), 'Use dedicated runtime')
    return dict(PATH=str(python.parent) + os.pathsep + os.environ['PATH'],
                HOME=str(app.parent), BEACON_MESH=str(mesh), PYTHONDONTWRITEBYTECODE='1',
                PYTHONNOUSERSITE='1', PYTHONPATH=os.pathsep.join(map(str, paths)),
                TMPDIR=str(app.parent), LANG='C.UTF-8')


def check_receiver(app, env, work, history, *, rebuild=False):
    staging = prepare(history, work)
    root = json.loads((work / 'target.json').read_bytes())['root']
    subprocess.run([sys.executable, '-P', '-B', HERE / 'witness.py', staging, root],
                   env=env, cwd=app, check=True, timeout=60)
    (work / 'store').mkdir()
    result = {}
    for phase in ('ingest', 'cold'):
        output = subprocess.check_output(
            ['node', app / 'check.mjs', work, PINS, TARGET, phase],
            env=env, cwd=app, timeout=180)
        result[phase] = json.loads(output)
        if phase == 'ingest':
            shutil.rmtree(staging)
            if rebuild:
                # Only disposable input files in the new trial directory are ever removed.
                history.unlink()
                history.with_suffix('').unlink()
    export = json.loads((work / 'cold.json').read_bytes())
    for key in ('target', 'pins'):
        export[key] = json.loads((work / (key + '.json')).read_bytes())
    encoded = lzma.compress(raw(export))
    need(sha(encoded) == HISTORY, 'Reopened Helia export differs from original')
    if rebuild:
        with history.open('xb') as out:
            out.write(encoded)
        with history.with_suffix('').open('xb') as out:
            out.write(raw(export))
    print(json.dumps(dict(receiver=history.parent.name, rebuilt_server=rebuild, sha256=HISTORY, field_verified=False,
                          rejected_witness_changes=['ml-dsa-65', 'slh-dsa-sha2-128f'],
                          **result)), flush=True)


def main(kit, *inputs):
    need(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.getuid() != 0,
         'Use an unprivileged engineering account and python -I -B')
    need(inputs, 'Expected u1.zip and at least one received history.json.xz')
    os.umask(0o077)
    with TemporaryDirectory() as isolated:
        root = Path(isolated).resolve()
        app = root / 'app'
        app.mkdir()
        env = unpack(kit, app)
        for path in inputs:
            with TemporaryDirectory(dir=root) as work:
                check_receiver(app, env, Path(work), path)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
