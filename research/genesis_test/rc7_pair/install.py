"""Paired, non-starting TEST install from a separately verified RC7 archive."""
import ctypes.util
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import ssl
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
NODE = 'SOVEREIGN-OMEGA-NODE-v3.3.3-TEST-r11-stop1-linux-x86_64.zip'
WHEEL = 'cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl'
PINS = {
    NODE: 'd6432ca8eb558ba99dd910c7dc4d3b2c037524f83926cc4781fdcc5b72bab3a1',
    WHEEL: '7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b',
    'wallet.html': '4edcc0f121d40acd8b9cbc2f8041bcc7922c8409e98788aa695c1dd7965ee69a',
    'relay.html': '67bcf9ea5996e86163b0bc45146606e5ffe0522a60e48562c17bd17519ca00a8',
    'check_desktop.py': 'ebef514c95ccb5ae29b6f2c70165285eb48756592da770438d6b3d6539a4e31b',
}
SOURCE = '629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136'
TREE = '2437253fabcc9ff1dba876868f59692d82943d43'
PINS.update(SOURCE=sha256((SOURCE+'\n').encode()).hexdigest(),
            TREE=sha256((TREE+'\n').encode()).hexdigest())
FILES = sorted([*PINS, 'install.py', 'START.md', 'WALLET-LICENCE.md'])


def need(condition, label):
    if not condition:
        raise ValueError('HOLD · ' + label)


def verify(folder):
    entries = list(folder.iterdir())
    need(sorted(p.name for p in entries) == sorted(FILES + ['SHA256SUMS']), 'inventory')
    need(all(p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1
             for p in entries), 'regular files')
    manifest = ''
    for name in FILES:
        pin = sha256((folder/name).read_bytes()).hexdigest()
        need(name not in PINS or pin == PINS[name], name)
        manifest += pin + '  ' + name + '\n'
    need((folder/'SHA256SUMS').read_bytes() == manifest.encode(), 'manifest')


def install(dest):
    need(sys.platform == 'linux' and platform.machine() == 'x86_64' and os.geteuid() != 0,
         'ordinary Linux x86-64 account')
    need(sys.version_info[:2] == (3, 12) and ssl.OPENSSL_VERSION_INFO >= (3, 5)
         and ctypes.util.find_library('sodium'), 'CPython 3.12, OpenSSL 3.5+ and libsodium')
    need(dest.is_absolute() and dest.resolve() == dest and not dest.is_relative_to(ROOT)
         and dest.parent.is_dir() and not os.path.lexists(dest), 'new absolute destination')
    need(os.pathsep not in str(dest) and not any((p/'cryptogenesis/wallet_app.py').is_file()
         for p in dest.parents), 'use a destination outside a checkout, without a colon')
    dest.mkdir(mode=0o700)
    # Keep both environments at their final paths. Moving a venv breaks its entry points.
    pending = dest/'INCOMPLETE'
    pending.write_text('HOLD\n')
    interpreter = Path(sys.executable).resolve(strict=True)
    env = dict(PATH='/usr/local/bin:/usr/bin:/bin',
               HOME=str(dest), OMEGA_HOME=str(dest/'sample'), LANG='C.UTF-8',
               PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX='1', PIP_DISABLE_PIP_VERSION_CHECK='1')

    def run(*args, cwd=dest):
        return subprocess.check_output(args, cwd=cwd, env=env, text=True)

    node = dest/'node'
    node.mkdir(mode=0o700)
    with ZipFile(ROOT/NODE) as archive:
        for item in archive.infolist():
            path = node/item.filename
            need(path.resolve().is_relative_to(node) and item.external_attr >> 16 == 0o100600,
                 'NODE files')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as output:
                output.write(archive.read(item))
    # The archived launcher calls python3. A temporary symlink would leave
    # the venv pointing at a deleted interpreter once this directory closes.
    saved = env['PATH']
    with TemporaryDirectory(dir=dest) as tools:
        wrapper = Path(tools)/'python3'
        wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(str(interpreter)) + ' "$@"\n')
        wrapper.chmod(0o700)
        env['PATH'] = tools + os.pathsep + saved
        raw = run('/bin/bash', 'node', 'install', cwd=node)
    env['PATH'] = saved
    _, marker, record = raw.partition('ARCHIVED TEST / TEST ARCHIVÉ · one host · signer-free replay\n')
    need(marker, 'archived TEST only')
    snapshot = json.loads(record)
    need(snapshot['height'] == 6 and snapshot['archive'] is True and snapshot['included'] == 3
         and snapshot['peer_required'] is False and snapshot['signing'] is False
         and snapshot['checkpoint'] == '32429b4413df58f365a35901d8ade4eb6a0ed96a7f478cc0aee798e00c38ef14',
         'NODE replay')
    # Prove the observer works after installer cleanup, before reporting success.
    repeated = run('/bin/bash', 'node', 'verify', cwd=node)
    _, marker, replay = repeated.partition('ARCHIVED TEST / TEST ARCHIVÉ · one host · signer-free replay\n')
    need(marker and json.loads(replay) == snapshot, 'independent NODE restart')
    venv = dest/'wallet'
    py = venv/'bin/python'
    run(interpreter, '-I', '-m', 'venv', venv)
    run(py, '-I', '-m', 'pip', '--isolated', 'install', '--disable-pip-version-check',
        '--no-index', '--no-deps', '--no-compile', ROOT/WHEEL)
    result = json.loads(run(py, '-IB', ROOT/'check_desktop.py', ROOT/WHEEL))
    need(result['version'] == '8.8.8rc7' and result['wheel_sha256'] == PINS[WHEEL]
         and result['verified_members'] == 995 and result['record_rows'] == 996
         and result['cold_restart'] and result['held'] == 5 and result['stale_timestamp_refused']
         and result['local_submissions'] == 1 and result['authority'] == 'NONE'
         and not result['live'] and not result['finality'], 'wallet recovery')
    need('sovereign-wallet' in run(venv/'bin/sovereign-wallet', '--help'), 'launcher')
    report = dict(software=(ROOT/'SOURCE').read_text().strip(), live=False, authority='NONE',
                  node_checkpoint=snapshot['checkpoint'], archived_height=6, wallet=result)
    (dest/'installation.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    pending.unlink()
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize
         and len(sys.argv) in (1, 2), 'python3 -IB install.py [NEW_ABSOLUTE_PATH]')
    os.umask(0o077)
    verify(ROOT)
    print('TEST · verified offline / vérifié hors ligne', flush=True)
    if len(sys.argv) == 2:
        install(Path(sys.argv[1]))
        print('TEST only · no service started / TEST seulement · aucun service démarré')
