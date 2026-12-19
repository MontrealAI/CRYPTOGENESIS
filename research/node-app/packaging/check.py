"""Rebuild twice, inspect platform inputs and exercise a disposable dpkg root."""
import io
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from build import build, DEB, NAME, sha


def run(*cmd, **kwargs):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, **kwargs).stdout


def check(html, tmp):
    one, two = tmp/'one', tmp/'two'
    for folder in (one, two):
        build(html, folder, None)
        run('sha256sum', '-c', 'SHA256SUMS', cwd=folder)
    assert sorted(p.name for p in one.iterdir()) == sorted(p.name for p in two.iterdir())
    for f in one.iterdir():
        assert f.read_bytes() == (two/f.name).read_bytes()
    page = html.read_bytes()
    with ZipFile(one/'macOS-universal-BUILD-INPUTS.zip') as z:
        assert z.read('index.html') == page
        assert plistlib.loads(z.read('Info.plist'))['CFBundleExecutable'] == 'Reader'
        run('/bin/sh', '-n', input=z.read('build-mac.sh'))
    with ZipFile(one/'Windows-x64-BUILD-INPUTS.zip') as z:
        assert z.read('index.html') == page
        assert ET.fromstring(z.read('reader.wxs')).find('.//{*}File').get('Source') == 'index.html'

    deb = one/DEB
    root = tmp/'sandbox'
    db = root/'var/lib/dpkg'
    for name in ['updates', 'info', 'parts', 'triggers']:
        (db/name).mkdir(parents=True)
    (db/'status').write_text("""Package: xdg-utils
Status: install ok installed
Priority: optional
Section: utils
Architecture: all
Version: 1.2.1
Maintainer: Test Fixture <noreply@example.invalid>
Description: Dependency record for package database testing only

""")
    (db/'info/xdg-utils.list').write_text('/.\n')
    run('dpkg-deb', '--control', deb, tmp/'control')
    assert [p.name for p in (tmp/'control').iterdir()] == ['control']
    desktop = root/f'usr/share/applications/{NAME}.desktop'
    target = root/f'usr/share/{NAME}/index.html'
    icon = root/f'usr/share/icons/hicolor/scalable/apps/{NAME}.svg'
    expected = {desktop, target, icon}
    # This isolated environment cannot chown to root. Keep the original .deb intact.
    with tarfile.open(fileobj=io.BytesIO(run('dpkg-deb','--fsys-tarfile',deb))) as tar:
        overrides = []
        found = set()
        for m in tar:
            p = root/m.name
            assert p.is_relative_to(root) and '..' not in p.parts
            assert (m.isdir() or m.isfile()) and m.uid == m.gid == 0
            assert m.mode == (0o755 if m.isdir() else 0o644)
            if m.isfile():
                found.add(p)
            if p != root:
                overrides.append(f'#{os.getuid()} #{os.getgid()} {m.mode:o} /{p.relative_to(root)}\n')
        assert found == expected
        (db/'statoverride').write_text(''.join(overrides))
    dpkg = ['dpkg', f'--root={root}', f'--log={tmp}/dpkg.log', '--force-not-root']
    legacy = root/'home/test/SOVEREIGN-Offline-u1-h11/sentinel'
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes(b'preserve')
    start = time.monotonic()
    run(*dpkg, '--install', deb)
    elapsed = time.monotonic() - start
    assert target.read_bytes() == page
    run('desktop-file-validate', desktop)
    assert f'Exec=/usr/bin/xdg-open /{target.relative_to(root)}\n' in desktop.read_text()
    run(*dpkg, '--purge', NAME)
    assert all(not path.exists() for path in expected)
    assert legacy.read_bytes() == b'preserve'
    print('PASS · two identical builds, native input inspection, disposable dpkg install/purge, desktop validation')
    print(f'Private dpkg install only: {elapsed:.3f} s · {deb.stat().st_size} bytes · {sha(deb.read_bytes())}')


if __name__ == '__main__':
    if not __debug__ or os.getuid() == 0 or len(sys.argv) != 2:
        sys.exit('Run as an ordinary user: python3 -B check.py index.html')
    with tempfile.TemporaryDirectory() as folder:
        check(Path(sys.argv[1]), Path(folder))
