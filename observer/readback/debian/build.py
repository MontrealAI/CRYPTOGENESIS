"""Reproducible local Debian wrapper. Only the signed-history reader and notices."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import os
import subprocess

NAME = 'omega-test-y-h15'
VERSION = '0.1~h15-1'
READER = Path('usr/share') / NAME / 'NODE.html'
LAUNCHER = Path('usr/share/applications') / (NAME + '.desktop')
ICON = Path('usr/share/icons/hicolor/scalable/apps') / (NAME + '.svg')
DOC = Path('usr/share/doc') / NAME
HTML = '71eee9b1d449562e65563673aa4fdabda60508a7751210e14ca0ad956290b45f'
ZIP = '01d47ad1dd8b58ef0cf178c2ba5882cb35ac9d2eafd2eb6c63747b457b4f4e4e'
EPOCH = '1798718629'
DESKTOP = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=SOVEREIGN Ω NODE · TEST-Y H15
GenericName=Historical receipt reader
GenericName[fr]=Lecteur de reçus historiques
Comment=Verify TEST history through block 15 without a private key
Comment[fr]=Vérifier l’historique TEST jusqu’au bloc 15 sans clé privée
TryExec=/usr/bin/xdg-open
Exec=/usr/bin/xdg-open /{READER}
Icon={NAME}
Terminal=false
Categories=Utility;
StartupNotify=false
"""
SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
<rect width="128" height="128" rx="28" fill="#20162e"/>
<g stroke="#fbd598" stroke-width="4" fill="none" stroke-linejoin="round">
<circle cx="64" cy="64" r="49"/>
<path d="M63 103C61 71 35 81 23 58Q25 38 44 34L64 73L84 34Q103 38 105 58C93 81 67 71 65 103" fill="#bc8754"/>
<path d="M64 22L91 58L64 95L37 58Z" fill="#89449a"/>
<path d="M64 22L75 58L64 95L53 58Z" fill="#faeafa" stroke="#e9c8f6" stroke-width="2"/>
<path d="M37 58H91" stroke="#f6cff9" stroke-width="2"/></g></svg>
"""


def digest(raw):
    return sha256(raw).hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def payload(public):
    kit = public/'Sovereign-Node-H15.zip'
    require(digest(kit.read_bytes()) == ZIP, 'portable kit')
    with ZipFile(kit) as archive:
        html = archive.read('NODE.html')
        require(digest(html) == HTML and html == (public/'Node-Offline.html').read_bytes(), 'reader')
        return {READER: html, DOC/'copyright': archive.read('proof-notices.txt'),
                READER.parent/'sbom.json': archive.read('sbom.json'), LAUNCHER: DESKTOP.encode(), ICON: SVG.encode()}


def build(public, dest, version=VERSION):
    require(version in (VERSION, '0.1~h15-2'), 'wrapper revision')
    require(not dest.exists() and not dest.is_symlink(), 'choose a new package file')
    data = payload(public)
    kib = sum((len(raw)+1023)//1024 for raw in data.values())
    data[Path('DEBIAN/control')] = f"""Package: {NAME}
Version: {version}
Architecture: all
Section: utils
Priority: optional
Maintainer: Local TEST build <noreply@example.invalid>
Installed-Size: {kib}
Recommends: xdg-utils, www-browser
Description: SOVEREIGN Omega NODE v8.8.8 historical TEST-Y H15 reader
 Browser-based historical receipt viewer with an embedded public archive.
 No enrollment, network service, private credentials or payment authority.
 A graphical browser with Web Crypto, local scripts and workers is required.
""".encode()
    env = dict(os.environ, SOURCE_DATE_EPOCH=EPOCH, TZ='UTC', LC_ALL='C')
    with TemporaryDirectory(dir=dest.parent) as tmp:
        tree = Path(tmp)/'tree'
        for name, raw in data.items():
            path = tree/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o644)
        for directory in [tree, *tree.rglob('*')]:
            if directory.is_dir():
                directory.chmod(0o755)
        package = Path(tmp)/'local.deb'
        subprocess.run(['dpkg-deb', '--root-owner-group', '--uniform-compression', '-Zgzip', '-z9',
                        '--build', tree, package], check=True, env=env, stdout=subprocess.DEVNULL)
        with dest.open('xb') as stream:
            stream.write(package.read_bytes())
    return digest(dest.read_bytes())


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('public', type=Path, help='directory with the pinned portable ZIP and standalone HTML')
    p.add_argument('destination', type=Path)
    args = p.parse_args()
    print(build(args.public, args.destination), args.destination)
