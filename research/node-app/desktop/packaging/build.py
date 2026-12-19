"""Package a closed TEST desktop assembly. Run as an unprivileged build user."""
import argparse
import ctypes
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
APP = 'sovereign-node-test-mirror'
VERSION = '0.2.0~test3'
DEB = f'{APP}_{VERSION}_amd64_UNSIGNED.deb'
EPOCH = 946684800


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def output(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n', encoding='utf8')


def copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)


def scan(source):
    for item in sorted(source.rglob('*')):
        need(not item.is_symlink(), 'Unexpected link '+str(item))
        if item.is_file():
            yield item
        else:
            need(item.is_dir(), 'Unexpected special file')


def assembly(root, app):
    need({p.name for p in root.iterdir()} == {'engine', 'ui', 'staging', 'pins.json',
         'target.json', 'launch.py'}, 'Build only from a fresh desktop assembly')
    for p in scan(root):
        rel = p.relative_to(root)
        need('__pycache__' not in rel.parts and p.suffix.lower() not in
             {'.pyc','.pyo','.pem','.key','.p12','.sqlite','.log','.journal','.bak'}, 'Unexpected '+str(rel))
        copy(p, app/rel)
    need((app/'engine/node_modules/helia/package.json').is_file(), 'Missing Helia')
    need((app/'ui/index.html').is_file(), 'Missing UI')


def interpreter(base, components):
    need(sys.version_info[:3] == (3,12,16) and platform.machine() == 'x86_64', 'Wrong Python or CPU')
    py = Path(sys.base_prefix)
    libs = py/'lib/python3.12'
    copy((py/'bin/python3.12').resolve(), base/'bin/python')
    for name in ('libpython3.12.so.1.0','libncursesw.so.6'):
        if (py/'lib'/name).is_file():
            copy(py/'lib'/name,base/'lib'/name)
    # Keep the managed standard library without developer and installation tools.
    excluded = {'test','tests','tkinter','ensurepip','turtledemo','idlelib','venv','__pycache__'}
    for folder, dirs, names in os.walk(libs):
        dirs[:] = sorted(set(dirs)-excluded-{'site-packages'})
        for name in sorted(names):
            if name.endswith(('.pyc','.pyo')) or name.startswith(('_tkinter.', '_curses.','_curses_panel.')):
                continue
            src = Path(folder)/name
            need(not src.is_symlink(), 'Unexpected standard library link')
            copy(src,base/src.relative_to(py))
    components.add(('python','3.12.16'))
    for line in (HERE/'requirements.txt').read_text().splitlines():
        name, version = line.split('==')
        dist = distribution(name)
        need(dist.version == version, 'Unexpected '+name+' '+dist.version+', expected '+version)
        components.add((name,version))
        for f in dist.files:
            if '..' in f.parts or '__pycache__' in f.parts or f.is_absolute():
                continue
            # Python imports the API. No browser driver, downloaded browser or second Node executable.
            if f.parts[:2] == ('playwright','driver') or f.name in {'INSTALLER','RECORD','direct_url.json',
                                                                  'REQUESTED','uv_cache.json'}:
                continue
            if f.suffix in {'.pyc','.pyo'}:
                continue
            p = Path(dist.locate_file(f))
            need(p.is_file() and not p.is_symlink(), 'Missing or unsafe wheel input '+str(f))
            copy(p,base/'lib/python3.12/site-packages'/f)


def runtime(base, components):
    interpreter(base,components)
    copy(Path(shutil.which('node')).resolve(),base/'bin/node')
    copy(Path('/usr/bin/openssl'),base/'bin/openssl')
    for name in ('libcrypto.so.3','libssl.so.3','libsodium.so.23'):
        copy(Path('/usr/lib/x86_64-linux-gnu')/name,base/'lib'/name)
    sodium = ctypes.CDLL(str(base/'lib/libsodium.so.23'))
    sodium.sodium_version_string.restype = ctypes.c_char_p
    components.add(('libsodium',sodium.sodium_version_string().decode('ascii')))
    components.add(('openssl','3.5.10'))
    for pkg in ('openssl','libsodium23','libssl3t64'):
        copyright_file = Path('/usr/share/doc')/pkg/'copyright'
        if copyright_file.is_file():
            copy(copyright_file,base/'licenses'/pkg/'copyright')
    for binary in (base/'bin').iterdir():
        binary.chmod(0o755)
    env = dict(PATH=f'{base}/bin:/usr/bin:/bin', LANG='C.UTF-8', LD_LIBRARY_PATH=str(base/'lib'),
               CRYPTOGENESIS_LIBSODIUM=str(base/'lib/libsodium.so.23'), OPENSSL_CONF='/dev/null')
    need(subprocess.check_output(['node','-v'],env=env,text=True).strip()=='v24.24.0','Node version')
    components.add(('node','24.24.0'))
    need(subprocess.check_output(['openssl','version'],env=env,text=True).startswith('OpenSSL 3.5.10 '),
         'OpenSSL version')
    subprocess.run(['python','-I','-B','-c',"""
import ctypes, pathlib, sys, os, aiohttp, cryptography, playwright.async_api, wasmtime, sqlite3
if pathlib.Path(sys.prefix) != pathlib.Path(sys.executable).parents[1]:
    raise SystemExit('Non-relocatable Python')
if ctypes.CDLL(os.environ['CRYPTOGENESIS_LIBSODIUM']).sodium_init() < 0:
    raise SystemExit('libsodium unavailable')
"""],env=env,check=True)


def javascript(app, components):
    for package in (app/'engine/node_modules').rglob('package.json'):
        parent = package.parent
        if parent.parent.name != 'node_modules' and not (
            parent.parent.name.startswith('@') and parent.parent.parent.name == 'node_modules'):
            continue
        meta = json.loads(package.read_bytes())
        components.add((meta['name'],meta['version']))
    need(('helia','7.2.1') in components,'Helia version')


def build(source, dest):
    need(os.getuid()!=0 and sys.flags.isolated and sys.dont_write_bytecode, 'Use python -I -B without sudo')
    source = source.resolve(strict=True)
    dest = dest.resolve()
    need(not dest.is_relative_to(source), 'Keep output separate')
    dest.mkdir(mode=0o700,parents=True)
    components = set()
    with TemporaryDirectory(dir=dest) as temp:
        root = Path(temp)/'pkg'
        base = root/'opt'/APP
        assembly(source,base/'app')
        runtime(base,components)
        javascript(base/'app',components)
        copy(HERE/'run',base/'run')
        copy(HERE/'mirror.desktop',root/'usr/share/applications'/(APP+'.desktop'))
        copy(HERE.parents[1]/'packaging/node.svg',root/'usr/share/icons/hicolor/scalable/apps'/(APP+'.svg'))
        inventory = []
        for p in scan(root):
            rel = p.relative_to(root).as_posix()
            need(not any(ord(c)<32 or c=='\\' for c in rel),'Unsafe filename')
            if p.parent in (base/'bin',base/'lib') or '.so' in p.name:
                buf = p.read_bytes()
                if buf.startswith(b'\x7fELF'):
                    levels = {int(v) for v in re.findall(rb'GLIBC_2\.(\d+)\x00',buf)}
                    need(not levels or max(levels)<=39,'Requires newer glibc than Ubuntu 24.04: '+rel)
            need(p.suffix.lower() not in {'.key','.crt','.pem','.p12','.journal','.sqlite','.log'},
                 'Unexpected host data in build')
            inventory.append(sha(p)+'  '+rel+'\n')
        (dest/'FILES.sha256').write_text(''.join(inventory))
        copy(dest/'FILES.sha256',base/'FILES.sha256')
        output(dest/'mirror.cdx.json',dict(bomFormat='CycloneDX',specVersion='1.5',version=1,
            metadata=dict(component=dict(name=APP,version=VERSION,type='application')),
            components=[dict(type='library',name=name,version=version) for name,version in sorted(components)]))
        copy(dest/'mirror.cdx.json',base/'mirror.cdx.json')
        size = sum((p.stat().st_size+1023)//1024 for p in scan(root))
        (root/'DEBIAN').mkdir()
        (root/'DEBIAN/control').write_text(f"""Package: {APP}
Version: {VERSION}
Architecture: amd64
Section: utils
Priority: optional
Maintainer: MONTREAL.AI <MontrealAI@users.noreply.github.com>
Installed-Size: {size}
Depends: libc6 (>= 2.38), libstdc++6, libgcc-s1, libcrypt1, libzstd1, zlib1g, xdg-utils
Description: SOVEREIGN NODE offline TEST reader and local Helia proof mirror
 Unsigned engineering build. Uses the default browser. No automatic startup.
""")
        for p in [root,*root.rglob('*')]:
            p.chmod(0o755 if p.is_dir() or p==base/'run' or p.parent==base/'bin' else 0o644)
            os.utime(p,(EPOCH,EPOCH))
        subprocess.run(['dpkg-deb','--root-owner-group','-Zgzip','-z4','--build',root,dest/DEB],
                       check=True,env=dict(PATH='/usr/bin:/bin',LC_ALL='C',SOURCE_DATE_EPOCH=str(EPOCH)))
    (dest/'SHA256SUMS').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(dest.iterdir())))
    print(DEB, sha(dest/DEB), (dest/DEB).stat().st_size, 'bytes', len(components), 'components')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source,args.output)
