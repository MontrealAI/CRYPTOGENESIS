#!/usr/bin/env python3
"""Stage an externally authenticated transport TEST envelope. Never start a role."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

COMMIT = 'f80153057e776aede0999198a7fea2d96698aedd'
S = 'fab9007a065cac09231828dd49135007aed6fa52a309cd470fd2afe1ee68146c'
B = 'c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4'
T = '1a582dfda9f9c4d21ac2f69a37bddbc35893bf712bec7cfa3452d59685d14191'
I = '9e04b11f3892eac2abea4559653f173f81472d4210d30f84ec6b96630793fc94'
SOURCE = 'Four-NODE-TEST-Source.zip'
RUNTIME = 'Four-NODE-TEST.tar.gz'
DOCUMENTS = ('MANIFEST.json', 'REDISTRIBUTION-DECISION.json', 'REDISTRIBUTION-NOTICES.txt',
             'B2-LICENSE-INVENTORY.json', 'VERIFY-TEST.md')
NAMES = {SOURCE, RUNTIME, 'prepare_four_node_runtime.py', *DOCUMENTS}

def need(ok, why):
    if not ok:
        raise SystemExit('HOLD: ' + why)

def h(data):
    return hashlib.sha256(data).hexdigest()

def stage(data, expected, destination):
    need(re.fullmatch(r'[0-9a-f]{64}', expected) and h(data) == expected,
         'use externally verified publisher digest')
    need(not os.path.lexists(destination), 'destination already exists')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(len(z.namelist()) == len(NAMES) and set(z.namelist()) == NAMES, 'unexpected outer members')
        m = json.loads(z.read('MANIFEST.json'))
        members = m['members']
        need(set(members) == NAMES - {'MANIFEST.json'} and m['source_archive_sha256'] == S and
             m['base_runtime_sha256'] == B and m['transport_sha256'] == T and
             m['transport_commit'] == COMMIT and m['publisher_ref'] == 'refs/heads/test/four-node-operational-publisher',
             'unexpected source or publisher pin')
        need(members[RUNTIME] == T and members[SOURCE] == S, 'unexpected transport subject')
        runtime = z.read(RUNTIME)
        for n, d in members.items():
            need(h(runtime if n == RUNTIME else z.read(n)) == d, 'outer member digest differs: ' + n)
        decision = json.loads(z.read('REDISTRIBUTION-DECISION.json'))
        need(decision['approved'] is True and decision['scope'] == 'c1-test-runtime-redistribution' and
             decision['source_sha256'] == S and decision['transport_sha256'] == T and
             decision['runtime_input_sha256'] == B and
             decision['notice_sha256'] == members['REDISTRIBUTION-NOTICES.txt'] and
             decision['inventory_sha256'] == members['B2-LICENSE-INVENTORY.json'], 'redistribution mismatch')
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            with tarfile.open(fileobj=io.BytesIO(runtime), mode='r:gz') as t:
                t.extractall(tmp, filter='data')
            base = Path(tmp) / 'Four-NODE-TEST'
            need(h((base / 'FILES.sha256').read_bytes()) == I, 'unexpected role inventory')
            subprocess.run(['/usr/bin/sha256sum', '--quiet', '--check', 'FILES.sha256'], cwd=base, check=True)
            need((base / 'host.mjs').is_file() and os.access(base / 'node', os.X_OK), 'launcher unavailable')
            for name in DOCUMENTS:
                with (base / name).open('xb') as f:
                    f.write(z.read(name))
            destination.mkdir(mode=0o700)
            try:
                for file in base.iterdir():
                    file.rename(destination / file.name)
            except BaseException:
                shutil.rmtree(destination)
                raise

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verified-sha256', required=True)
    p.add_argument('archive', type=Path)
    p.add_argument('destination', type=Path)
    a = p.parse_args()
    os_release = platform.freedesktop_os_release()
    need(os.getuid() != 0 and platform.machine() == 'x86_64' and os_release.get('ID') == 'ubuntu' and
         os_release.get('VERSION_ID') == '24.04', 'require non-root Ubuntu 24.04 x86-64')
    os.umask(0o077)
    stage(a.archive.read_bytes(), a.verified_sha256, a.destination)
    print('STAGED ONLY. No NODE, route, consensus, signer, AWS or public service started.')
