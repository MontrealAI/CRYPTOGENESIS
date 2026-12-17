"""Build an unsigned Ubuntu reader and two native build inputs. No download or activation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
NAME = 'sovereign-node-test-reader'
VERSION = '0.1.0~test1'
DEB = f'{NAME}_{VERSION}_amd64_UNSIGNED.deb'
SITE = 'https://github.com/MontrealAI/CRYPTOGENESIS'
SOURCES = ['build.py', 'node.desktop', 'node.svg', 'build-mac.sh', 'main.m', 'reader.wxs']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def archive(path, files):
    with zipfile.ZipFile(path, 'x') as out:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            out.writestr(info, data)


def ubuntu(dest, page):
    layout = {
        f'usr/share/{NAME}/index.html': page,
        f'usr/share/applications/{NAME}.desktop': (HERE/'node.desktop').read_bytes(),
        f'usr/share/icons/hicolor/scalable/apps/{NAME}.svg': (HERE/'node.svg').read_bytes(),
    }
    size = sum((len(v)+1023)//1024 for v in layout.values())
    control = f"""Package: {NAME}
Version: {VERSION}
Architecture: amd64
Section: utils
Priority: optional
Maintainer: MontrealAI <MontrealAI@users.noreply.github.com>
Installed-Size: {size}
Depends: xdg-utils
Homepage: {SITE}
Description: SOVEREIGN NODE TEST offline sample reader (unsigned development build)
 Opens a local example in the default web browser. No background services.
"""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)/'pkg'
        for name, data in {**layout, 'DEBIAN/control': control.encode()}.items():
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(0o644)
        for path in [root, *root.rglob('*')]:
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (946684800, 946684800))
        subprocess.run(['dpkg-deb', '--root-owner-group', '-Znone', '--build', root, dest],
                       check=True, env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin', 'SOURCE_DATE_EPOCH': '946684800'})
    return layout


def build(html, dest, revision):
    if revision and not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Expected full Git commit ID')
    page = html.read_bytes()
    page.decode('utf-8')
    if b'<html' not in page.lower() or b'/*SCRIPT*/' in page or b'/*STYLE*/' in page:
        raise ValueError('Expected one self-contained HTML page')
    dest.mkdir(parents=True, exist_ok=False)
    layout = ubuntu(dest/DEB, page)
    plist = plistlib.dumps(dict(CFBundleExecutable='Reader', CFBundleName='SOVEREIGN NODE TEST Reader',
                                 CFBundleIdentifier='ai.montreal.sovereign.testreader', CFBundleVersion='1',
                                 CFBundleShortVersionString='0.1.0', CFBundlePackageType='APPL',
                                 LSMinimumSystemVersion='12.0'))
    archive(dest/'macOS-universal-BUILD-INPUTS.zip',
            {'Info.plist': plist, 'main.m': (HERE/'main.m').read_bytes(), 'index.html': page,
             'build-mac.sh': (HERE/'build-mac.sh').read_bytes()})
    archive(dest/'Windows-x64-BUILD-INPUTS.zip',
            {'reader.wxs': (HERE/'reader.wxs').read_bytes(), 'index.html': page})
    write_json(dest/'ubuntu.cdx.json', {
        'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
        'metadata': {'component': {'type': 'application', 'name': NAME, 'version': VERSION}},
        'components': [{'name': k, 'type': 'file', 'hashes': [{'alg': 'SHA-256', 'content': sha(v)}]}
                       for k,v in layout.items()] + [
            {'type': 'application', 'name': name, 'scope': 'required'}
            for name in ['xdg-utils', 'system default browser with local HTML support']]
    })
    inputs = {name: sha((HERE/name).read_bytes()) for name in SOURCES}
    inputs['index.html'] = sha(page)
    def descriptor(name, digest):
        return {'name': name, 'digest': {'sha256': digest}}
    write_json(dest/'provenance.UNSIGNED.json', {
        '_type': 'https://in-toto.io/Statement/v1',
        'subject': [descriptor(f.name, sha(f.read_bytes())) for f in sorted(dest.iterdir())],
        'predicateType': 'https://slsa.dev/provenance/v1',
        'predicate': {
            'buildDefinition': {
                'buildType': SITE+'/blob/test/join-in-browser-ipfs/research/node-app/packaging/README.md',
                'externalParameters': {'declaredSourceCommit': revision, 'version': VERSION},
                'resolvedDependencies': [descriptor(k,v) for k,v in inputs.items()]},
            'runDetails': {'builder': {'id': 'urn:montrealai:local-untrusted-builder',
                            'version': {'python': sys.version.split()[0], 'dpkg-deb': subprocess.check_output(
                                ['dpkg-deb','--version'], text=True, env={'LC_ALL':'C','PATH':'/usr/bin:/bin'}).splitlines()[0]}}}}
    })
    sums = ''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in sorted(dest.iterdir()))
    (dest/'SHA256SUMS').write_text(sums, encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source-commit')
    args = parser.parse_args()
    build(args.html, args.output, args.source_commit)
