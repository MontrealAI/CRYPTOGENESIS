"""Extract the just-built TEST archive, check exact files, start the inert service,
exercise the framing adapter, and retain only public digests. No service activation.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = 'SOVEREIGN-Validator-TEST'
RUNTIME = 'b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984'
BROWSER = '279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01'
PORT = 'd74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658'
ENTRY = 'cd051da665979c78d3082a6af13cbdd4b6a0b4965adfb3b015931e9a18cc863e'
SOURCE = 'f1451c5747db481977bc0b1bf2aac89130108ad7'


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(p, algorithm='sha256'):
    with p.open('rb') as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def unpack(archive, directory):
    seen = set()
    total = 0
    with tarfile.open(archive, 'r:gz') as t:
        for item in t:
            p = Path(item.name)
            check(item.isfile() and p.parts[:1] == (ROOT,) and '..' not in p.parts
                  and p.as_posix() == item.name and p not in seen, 'unexpected archive member')
            check(item.mode == (0o755 if item.name == ROOT+'/python/bin/python3.12' else 0o644)
                  and item.uid == item.gid == item.mtime == 0, 'archive metadata')
            seen.add(p)
            total += item.size
            check(len(seen) <= 5000 and total <= 200 * 1024**2, 'archive limits')
            t.extract(item, path=directory, filter='data')


def qualify(archive):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        unpack(archive, folder)
        root = folder/ROOT
        candidate = root/'candidate'
        manifest = root/'MANIFEST.json'
        check(digest(manifest) == digest(Path(ROOT)/'MANIFEST.json'), 'manifest changed')
        pin = digest(manifest)
        m = json.loads(manifest.read_bytes())
        check(m['builder_kind'] == 'git-tree' and m['builder'] == os.environ['RECIPE_TREE'] and m['source'] == SOURCE, 'source')
        check(m['runtime'] == RUNTIME and m['verifier'] == BROWSER and m['entry'] == ENTRY
              and m['files']['candidate/web/port.py'] == PORT, 'adapter version')
        check(m['initial_seats'] == 4 and m['capacity'] == 'valueless-bounded-validator-expansion-v2',
              'unexpected capacity')
        check(m['notice_set'] == 'locked-software-notices/1' and m['dependencies'] == digest(root/'DEPENDENCIES.json'),
              'dependency inventory')
        # Compare source to the extracted files with the runner's interpreter before running them.
        for name, expected in m['files'].items():
            check(digest(root/name) == expected, 'archive payload')
        env = {'PATH': '/usr/bin:/bin'}
        binary = root/'python/bin/python3.12'
        verify = [binary, '-ISB', root/'verify.py', pin]
        sandbox = folder/'disconnected'
        sandbox.mkdir(mode=0o700)
        args = dict(env=env, cwd=sandbox, stdin=subprocess.DEVNULL, timeout=100)
        result = json.loads(subprocess.check_output(verify, **args))
        check(result['activation'] is False and result['authority'] is False
              and result['modules'] == 770 and result['runtime'] == RUNTIME, 'startup')
        subprocess.run([binary, '-ISB', HERE/'tests/adapter.py', candidate/'service.py', RUNTIME],
                       check=True, **args)
        subprocess.run(['node', '--check', candidate/'web/worker.js'], check=True, timeout=30)
        check(not list(sandbox.iterdir()), 'unexpected private state')
        for name in ('web/worker.js', 'lib/libcrypto.so.3', 'service.py'):
            path = candidate/name
            with path.open('ab') as f:
                size = f.tell()
                f.write(b'\x00')
            bad = subprocess.run(verify, **args, capture_output=True)
            check(bad.returncode != 0 and b'Unexpected inventory' in bad.stderr, 'mutation accepted')
            with path.open('r+b') as f:
                f.truncate(size)
            check(digest(path) == m['files']['candidate/'+name], 'test restoration')
        return dict(schema='validator-assembly-check/1', source=SOURCE, builder=m['builder'],
                    manifest_sha256=pin, runtime=RUNTIME, worker=BROWSER, entry=ENTRY, port=PORT,
                    inventory_sha256=m['dependencies'], input_sha256=digest(Path('inputs/qualification.json')),
                    archive_sha256=digest(archive), archive_sha512=digest(archive, 'sha512'),
                    archive_bytes=archive.stat().st_size, startup=result,
                    source_revision=os.environ['GITHUB_SHA'], notice_set=m['notice_set'],
                    activation=False, operational_qualification=False)


if __name__ == '__main__':
    evidence = qualify(Path(sys.argv[1]))
    line = json.dumps(evidence, sort_keys=True, separators=(',', ':'))
    Path(sys.argv[2]).write_text(line + '\n')
    print(line)
