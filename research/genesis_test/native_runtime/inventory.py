"""Deterministic CPU/ABI inventory of this headless Linux TEST distribution.

The program and all addon inputs are independently pinned by assemble.py.
No downloaded ELF object is executed to read its link dependencies.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

PINS = 'c51e78778e1ed70e9e9dee2af93e39eae498b1b220eb0cbaf7add8869c39c1f8'
ASSET = '540c6895268822c90e4e285ce22badfce6846c3b36cf8aef62be97cd081a6b0b'
APACHE = 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'
LIBC = {'libc.so.6', 'libdl.so.2', 'libm.so.6', 'libpthread.so.0', 'librt.so.1',
        'libutil.so.1', 'ld-linux-x86-64.so.2'}
HOST = LIBC | {'libz.so.1', 'libzstd.so.1'}
COMPUTE_SITE = 'python/lib/python3.12/site-packages/'
COMPUTE_ELF = COMPUTE_SITE+'wasmtime/linux-x86_64/_libwasmtime.so'
COMPUTE_LICENSE = COMPUTE_SITE+'wasmtime-51.0.0.dist-info/licenses/LICENSE'
NATIVE = {'libcrypto.so.3', 'libssl.so.3', 'libsodium.so.23'}
OMIT = {'_dbm', '_crypt', '_curses', '_curses_panel', '_tkinter', 'readline'}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def include(path):
    """Select the isolated CLI and stdlib. No pip, site packages, GUI or dev binaries."""
    if path.as_posix() == 'python/bin/python3.12':
        return True
    if path.parts[:3] != ('python', 'lib', 'python3.12'):
        return False
    if any(p in {'site-packages', '__pycache__', 'ensurepip', 'idlelib', 'tkinter', 'turtledemo',
                 'venv', 'curses', 'test', 'tests'} or p.startswith('config-') or p in {'dbm', 'shelve.py'} for p in path.parts):
        return False
    if path.suffix == '.so':
        return path.parent.name == 'lib-dynload' and path.name.split('.')[0] not in OMIT
    return path.suffix in {'.py', '.txt', '.pickle'}


def elf(path, *, companion=False):
    with path.open('rb') as f:
        header = f.read(20)
    if header[:4] != b'\x7fELF':
        return None
    check(header[4:6] == bytes([2, 1]) and header[18:20] == bytes([62, 0]), 'not ELF64 x86_64')
    output = subprocess.check_output(
        ['/usr/bin/readelf', '-W', '-d', '-V', str(path)], text=True, env={'LC_ALL': 'C'})
    needed = sorted(re.findall(r'\(NEEDED\).*?\[(.*?)\]', output))
    check(set(needed) <= HOST | {'libcrypto.so.3'} | ({'libgcc_s.so.1'} if companion else set()), 'unreviewed ELF dependency ' + str(path))
    versions = sorted(set(re.findall(r'\bGLIBC_([0-9.]+)', output)))
    check(all(tuple(map(int, v.split('.'))) <= (2, 38) for v in versions), 'glibc ABI above 2.38')
    return {'needed': needed, 'glibc_symbols': versions}


def inventory(root, inputs):
    check(sha(inputs) == PINS, 'exact hosted input qualification changed')
    pins = json.loads(inputs.read_bytes())
    py = pins['python']
    check(py['archive_sha256'] == ASSET and py['asset_id'] == 852848282, 'unexpected asset')
    check(sha(root/'python/bin/python3.12') == py['executable_sha256'], 'wrong executable')
    for path, digest in py['notice_hashes'].items():
        if 'site-packages' not in Path(path).parts:
            check(sha(root/path) == digest, 'missing CPython notice')
    for name, package in pins['debian'].items():
        check(sha(root/('LICENSE-'+name)) == package['copyright_sha256'], 'wrong Debian notice')
        for member, digest in package['members'].items():
            check(sha(root/'candidate/lib'/member.removesuffix('.3.0')) == digest, 'wrong library')
    apache = Path('/usr/share/common-licenses/Apache-2.0')
    check(sha(apache) == APACHE, 'unexpected Apache license')
    (root/'LICENSE-Apache-2.0').write_bytes(apache.read_bytes())
    check({p.name for p in (root/'candidate/lib').iterdir()} == NATIVE, 'library set')
    objects = {}
    for p in sorted(root.rglob('*')):
        check(not p.is_symlink(), 'unexpected link')
        if p.is_file():
            member = p.relative_to(root).as_posix()
            entry = elf(p, companion=member == COMPUTE_ELF)
            check(entry is None or not member.startswith(COMPUTE_SITE) or member == COMPUTE_ELF, 'unexpected Compute ELF')
            if entry is not None:
                objects[p.relative_to(root).as_posix()] = entry
    check({'python/bin/python3.12'} | {'candidate/lib/'+n for n in NATIVE} <= objects.keys(),
          'incomplete ELF inventory')
    host = sorted({n for obj in objects.values() for n in obj['needed']} - NATIVE)
    check(set(host) <= HOST | ({'libgcc_s.so.1'} if COMPUTE_ELF in objects else set()), 'unexpected host dependency')
    py_dir = root/'candidate/web/py'
    browser = json.loads((py_dir/'pyodide-lock.json').read_bytes())
    addons = {}
    for name in ('openssl', 'sqlite3', 'ssl', 'hashlib', 'lzma'):
        metadata = browser['packages'][name]
        check(sha(py_dir/metadata['file_name']) == metadata['sha256'], 'browser addon pin')
        addons[name] = metadata
    check(all(set(meta['depends']) <= addons.keys() for meta in addons.values()), 'browser dependency')
    npm = json.loads((root/'candidate/package-lock.json').read_bytes())['packages']
    dependencies = {k: {n: v[n] for n in ('version', 'integrity', 'license')}
                    for k, v in npm.items() if k and not v.get('optional')}
    return dict(schema='community-test-dependencies/1', python_asset=py['asset_id'],
                archive_sha256=ASSET, inputs_sha256=PINS, executable_sha256=py['executable_sha256'],
                python=sys.version, debian=pins['debian'], elf=objects, host_sonames=host,
                host_abi='Linux x86-64 glibc >=2.38, zlib, zstd', browser=browser['info'],
                browser_addons=addons, npm=dependencies,
                activation=False)
