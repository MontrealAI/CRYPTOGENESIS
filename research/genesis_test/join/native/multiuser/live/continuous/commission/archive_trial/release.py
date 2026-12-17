"""Detached, independently pinned TEST review and distribution. No signing interface."""
import argparse
import base64
import ctypes
import hashlib
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import time
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BUILD = '67aa7cbc560296a2cec2f493cd76817d92bcaa7d'
SPEC = dict(
    scope='MontrealAI/CRYPTOGENESIS/TEST/archive-trial/1',
    source=BUILD,
    package='SOVEREIGN-NODE-TEST-mirror2-UNSIGNED.zip',
    bytes=87999392,
    sha256='10b6cb0f5ea6da9858d3609f9959c2766398ee1cce10ced03e57f0f752074c1f',
    review_sha256='b36fba902aafc907951c03a66776c1199effe98a8c37a2e1dcba4f9471244bd8',
    inventory={
        'MIRROR.sha256': '1125a58a4647d33e85e6853ee4baf4604d93adbf37600c349bba29ad905b93d3',
        'inventory.json': '25028256f6302152a0675bab81d8edb30e3e2fb71a0874ec232111e31c69db37',
        'package-lock.json': 'edf91d3cddc11e811db52a39c0248e9d1bb2095b535f3ad018c6b8b6a5f6dab1',
        'beacon/inventory.json': '6d1d773cde96a0ba04c174236000048c78c93f95ac2b73337992c01ce232a49c',
        'beacon/stream/station1.zip': 'eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d',
    },
    pins_sha256='43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c',
    target_sha256='dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89',
    link='bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu',
    receipt='bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri',
    tx='2e4e536e16de5c2f5e9844fa6ad8606e6b55cd9cef687edd0084d808304e7680',
    public_writes=False, validators=False, default_enabled=False, field_accepted=False,
)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        s = os.fstat(fd)
        check(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= limit, 'File or size')
        data = f.read(limit+1)
        check(len(data) == s.st_size, 'Changed file')
        return data


def statement():
    return (json.dumps(SPEC, sort_keys=True, indent=2)+'\n').encode()


def authentication(key, sig, message):
    # Public key in the same base64url encoding as commission/distribution.
    public = base64.urlsafe_b64decode(key + '=')
    check(len(public) == 32 and base64.urlsafe_b64encode(public)[:-1].decode() == key
          and len(sig) == 64, 'Ed25519 format')
    lib = ctypes.CDLL('libsodium.so.23')
    verify = lib.crypto_sign_ed25519_verify_detached
    verify.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulonglong, ctypes.c_char_p]
    verify.restype = ctypes.c_int
    check(lib.sodium_init() >= 0 and verify(sig, message, len(message), public) == 0,
          'Unauthenticated TEST distribution / Distribution TEST non authentifiée')


def inspect(archive):
    # Use exactly the bytes checked, even if the download path changes.
    data = read(archive, SPEC['bytes'])
    check(len(data) == SPEC['bytes'] and sha(data) == SPEC['sha256'], 'Wrong ZIP')
    with ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        check(len(names) == len(set(names)) == 8576, 'Incomplete package')
        for path, expected in SPEC['inventory'].items():
            check(sha(z.read(path)) == expected, 'Inventory mismatch')
        inventory = json.loads(z.read('inventory.json'))
        check(inventory['default_enabled'] is inventory['signer'] is False and
              inventory['js']['helia'] == '7.2.1', 'Unexpected role')
    return data


def approved(archive, signer, signature):
    # Reviewer acceptance and the authorized public key come from outside the download.
    authentication(signer, read(signature, 64), statement())
    return inspect(archive)


def runtime():
    check(sys.version_info[:3] == (3, 12, 16) and __debug__, 'Python 3.12.16')
    check(platform.machine() == 'x86_64' and platform.freedesktop_os_release().get('ID') == 'debian'
          and platform.freedesktop_os_release().get('VERSION_ID') == '13', 'Debian 13 amd64')
    check(subprocess.check_output(['node', '--version']).strip() == b'v24.24.0', 'Node 24.24.0')
    check(subprocess.check_output(['openssl', 'version']).split()[1] == b'3.5.10', 'OpenSSL 3.5.10')
    for package, expected in [('wasmtime','51.0.0'), ('aiohttp','3.14.5'), ('playwright','1.62.0')]:
        check(version(package) == expected, package+' '+expected)


def readback(app):
    # Authenticate the installation index *before* executing anything in the tree.
    check(app.is_dir() and not app.is_symlink(), 'Installation directory')
    index = read(app/'MIRROR.sha256', 2 << 20)
    check(sha(index) == SPEC['inventory']['MIRROR.sha256'], 'Installation manifest')
    rows = [line.split('  ', 1) for line in index.decode().splitlines()]
    table = {name: digest for digest, name in rows}
    check(len(rows) == len(table) == 8575, 'Inventory size')
    for name in ('verify.py', 'run.sh'):
        check(sha(read(app/name, 65536)) == table[name], 'Installation checker changed')
    subprocess.run([sys.executable, '-I', '-B', 'verify.py'], cwd=app, check=True)
    native = app/'native'
    check({f.name for f in native.iterdir()} == {'station1', 'current', 'stream2'},
          'Incomplete native installation')
    return len(rows)+1


def install(data, destination):
    check(len(data) == SPEC['bytes'] and sha(data) == SPEC['sha256'], 'Unrecognized download')
    destination.mkdir(mode=0o700)
    app = destination/'app'
    state = destination/'state'
    app.mkdir(mode=0o700)
    state.mkdir(mode=0o700)
    with ZipFile(io.BytesIO(data)) as z:
        z.extractall(app)
    subprocess.run(['sh', 'run.sh', 'install'], cwd=app, check=True)
    return readback(app)


def main():
    os.umask(0o077)
    for name in ('NODE_OPTIONS', 'NODE_PATH', 'PYTHONPATH', 'PYTHONHOME'):
        os.environ.pop(name, None)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('statement')
    sub.add_parser('inspect').add_argument('zip', type=Path)
    setup = sub.add_parser('setup')
    setup.add_argument('zip', type=Path)
    setup.add_argument('signature', type=Path)
    setup.add_argument('public_key')
    setup.add_argument('destination', type=Path)
    args = p.parse_args()
    if args.action == 'statement':
        sys.stdout.buffer.write(statement())
        return
    if args.action == 'inspect':
        inspect(args.zip)
        print('ZIP matches · signature not checked / Archive conforme · signature non vérifiée')
        return
    start = time.monotonic()
    runtime()
    data = approved(args.zip, args.public_key, args.signature)
    root = args.destination.absolute()
    count = install(data, root)
    print(json.dumps(dict(install_ms=round((time.monotonic()-start)*1000), files=count,
                          package_sha256=SPEC['sha256'], sharing=False, writes=False)), flush=True)
    print('Private dashboard · Tableau de bord privé · state/dashboard.url', flush=True)
    os.execvp('sh', ['sh', str(root/'app/run.sh'), 'panel', str(root/'state'), 'off'])


if __name__ == '__main__':
    main()
