"""Build deterministic local TEST wheels. Stock archives and installed deployments stay untouched."""
import ast
from base64 import urlsafe_b64encode
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

from review_binding import digest, checked, need, encode, EDITION

KITS = {
    'NODE': 'faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2',
    'WALLET': '2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c'
}
WHEEL = '785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa'
FOUNDER = 'f2fd2a4881f1531c1193be5b68c563e4b5e9927f6a3c576c99617e2e8c4dd242'
REGISTER = '29606968e067150fc54b461b183a980df3c88e8e642bf58881b9e1b589b19bf1'
ENGINE = ('model.py', 'exercise.py', 'rules.js', 'decision.cjs',
          'opening.py', 'opening_test.py', 'holds.py', 'receipt.py', 'capacity.cjs', 'continuity.py',
          'reviewers.py', 'reviewer_trial.py', 'shortfall_trial.py', 'audit.py')
OLD = 'cryptogenesis_omega_constitutional_test-8.8.8rc9.dist-info/'
NAME = 'sovereign_omega_isolated_test'
VERSION = '8.8.8rc9+r318.test1'
DIST = NAME + '-' + VERSION + '.dist-info/'
FILENAME = NAME + '-' + VERSION + '-py3-none-any.whl'


def kit(folder, role):
    prefix = 'SOVEREIGN-' + role + '-RC9-531461ada348-TEST'
    path = folder / (prefix + '.zip')
    report = dict(kit=role, zip_sha256=KITS[role], base_wheel_sha256=WHEEL)
    with ZipFile(BytesIO(checked(path, KITS[role]))) as z:
        names = z.namelist()
        sums = {prefix+'/'+n: pin for pin, n in
                (line.split('  ', 1) for line in z.read(prefix+'/SHA256SUMS').decode().splitlines())}
        need(len(names) == len(sums)+1 and set(names) == set(sums) | {prefix+'/SHA256SUMS'}
             and all(digest(z.read(n)) == v for n, v in sums.items()), 'kit inventory')
        report['kit_checksums'] = len(sums)
        for field in ('SOURCE', 'TREE'):
            report[field] = z.read(prefix+'/'+field).decode().strip()
        if role == 'NODE':
            path = prefix+'/research/genesis_test/constitutional_testnet/constitution-parity-register.json'
            import json
            legacy = json.loads(z.read(path))
            report['base_register'] = {k: legacy[k] for k in ('clause_count','schedule_count','accepted_full_clauses')}
        name, = [n for n in names if n.endswith('.whl')]
        body = z.read(name)
        need(digest(body) == WHEEL, 'wheel digest')
        return Path(name).name, body, report


def guard(body):
    """Retain the prior research restriction for unsupported TEST replacement orders only."""
    need(digest(body) == FOUNDER, 'unrecognized legacy module')
    old = b'            reserve_mandates.decide(state, authority, genesis[FIELD], payload, height)'
    need(body.count(old) == 1, 'legacy handler drift')
    return body.replace(old, b'''            if decision == reserve_mandates.SET and 'constitutional_test' in genesis:
                raise LedgerError("INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE")
''' + old)


def check_edition(model):
    """Reject mixed-edition installations before importing the engine."""
    declared = [node.value.value for node in ast.parse(model).body
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and any(isinstance(t, ast.Name) and t.id == 'EDITION' for t in node.targets)]
    need(declared == [EDITION], 'wrong model edition')


def wheel(data, engine, registration):
    need(digest(data) == WHEEL and digest(encode(registration)) == REGISTER, 'unrecognized input')
    with ZipFile(BytesIO(data)) as z:
        files = {name:z.read(name) for name in z.namelist() if not name.startswith(OLD)}
        for name in z.namelist():
            if name.startswith(OLD+'licenses/'):
                files[DIST+name[len(OLD):]] = z.read(name)
    need(set(p.split('/')[0] for p in files) == {'cryptogenesis','sovereign_compute','qualification',DIST[:-1]},
         'unexpected distribution')
    f = 'cryptogenesis/founder_authority.py'
    files[f] = guard(files[f])
    files['omega318/__init__.py'] = b'"""Isolated, disposable TEST only."""\n'
    engine_digests = {}
    for n in ENGINE:
        files['omega318/'+n] = b = (engine/n).read_bytes()
        engine_digests[n] = digest(b)
    check_edition(files['omega318/model.py'])
    files['omega318/review-binding.json'] = encode(registration)
    files[DIST+'METADATA'] = (
        f'Metadata-Version: 2.4\nName: {NAME.replace("_","-")}\nVersion: {VERSION}\n'
        'Summary: Isolated TEST derivative for private receipt verification only\n'
        'Requires-Python: >=3.12\nLicense-File: docs/WALLET-LICENCE.md\n'
        'License-File: cryptogenesis/wallet_web/jsqr-LICENSE.txt\n\n').encode()
    files[DIST+'WHEEL'] = b'Wheel-Version: 1.0\nGenerator: isolated-review\nRoot-Is-Purelib: true\nTag: py3-none-any\n'
    files[DIST+'top_level.txt'] = b'cryptogenesis\nqualification\nsovereign_compute\nomega318\n'
    # No console entry points. No deployment or network operation is launched.
    result = BytesIO()
    hashes = []
    with ZipFile(result, 'w') as z:
        for n, b in sorted(files.items()):
            d = urlsafe_b64encode(bytes.fromhex(digest(b))).decode().rstrip('=')
            need(',' not in n and '\n' not in n, 'RECORD name')
            hashes.append(f'{n},sha256={d},{len(b)}\n')
            z.writestr(ZipInfo(n), b)
        hashes.append(DIST+'RECORD,,\n')
        z.writestr(ZipInfo(DIST+'RECORD'), ''.join(hashes).encode())
    artifact = result.getvalue()
    return artifact, dict(filename=FILENAME, derivative_sha256=digest(artifact), binding=REGISTER,
                          legacy_guard=digest(files[f]), engine=engine_digests)


def install(directory, name, artifact):
    path = directory/name
    path.write_bytes(artifact)
    target = directory/'site'
    need(not target.exists(), 'use a new disposable installation')
    subprocess.run([sys.executable, '-IBm', 'pip', '--isolated', 'install', '--disable-pip-version-check',
                    '--no-cache-dir', '--no-compile', '--no-deps', '--no-index', '--no-input',
                    '--target', str(target), '-q', str(path)], check=True)
    with ZipFile(BytesIO(artifact)) as z:
        # pip rewrites dist-info metadata and RECORD. Check all distributed runtime files.
        runtime = {n for n in z.namelist() if not n.split('/')[0].endswith('.dist-info')}
        for n in runtime:
            need((target/n).read_bytes() == z.read(n), 'installed byte mismatch: '+n)
        present = {p.relative_to(target).as_posix() for p in target.rglob('*')
                   if p.is_file() and not p.relative_to(target).parts[0].endswith('.dist-info')}
        need(runtime == present - {p for p in present if p.startswith('bin/') and name != FILENAME},
             'extra installed runtime file')
        return target, len(runtime)
