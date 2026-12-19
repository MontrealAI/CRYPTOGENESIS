#!/usr/bin/env python3
"""Turn the exact private #285 tar into the private TCP-only TEST release payload."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

PRIVATE = 'eaacdd40c2da4f3590d7ad20c4b5dbbdc3ee0c7337db9f721ac32500e48a411d'
TREE = 'f26c3b0463329808f6cf20958626cd586a0a822c27ce7e7cfc1d1581228d2846'
ROOT = 'Four-NODE-TEST'
# The selected launchers import helia/light, use libp2p TCP and no WebRTC.
# Never remove a file from an installed runner or silently fall back to host npm.
DROP = ('@node-datachannel', 'node-datachannel', '@libp2p/webrtc')
INSTRUCTIONS = """The attested subject is the complete SOVEREIGN-C1-Four-NODE-TEST-Runtime.zip.
Follow VERIFY-TEST.md from the independently pinned protected publisher commit.
Check the signed outer ZIP before using its installer or any file inside.
The old private tar is a build input only. This transport build uses TCP.
Browser bundles, browser maps and optional WebRTC packages are excluded.
It supports neither WebRTC nor public browser connections.

Suivre VERIFY-TEST.md depuis la révision protégée et vérifiée séparément.
Vérifier l’attestation du ZIP complet avant d’utiliser son contenu.
Ce paquet TCP privé exclut WebRTC et les fichiers destinés au navigateur.

Use a single immutable installation for both roles on 00003 with distinct
unprivileged service users and separate private state. Allow these users
read and traverse access to the installation and execution of node only.
Charge staging and both processes to the same host limits. Refuse a second
copy of the runtime. Verify the installed inventory before each start.

"""

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def build(source, target):
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp) / ROOT
        with source.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != PRIVATE:
                raise SystemExit('HOLD: unrecognized #285 input')
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode='r:gz') as archive:
                archive.extractall(tmp, filter='data')
        manifest = root / 'FILES.sha256'
        if sha(manifest) != TREE:
            raise SystemExit('HOLD: private inventory changed')
        subprocess.run(['sha256sum','--quiet','-c',manifest.name],cwd=root,check=True)
        modules = root / 'node_modules'
        for item in DROP:
            shutil.rmtree(modules / item)
        for path in modules.rglob('*'):
            if path.name.endswith(('.min.js','.min.js.map')):
                path.unlink()
        guide = root / 'OPERATIONS.md'
        original = guide.read_text(encoding='utf-8')
        guide.write_text(original[:original.index('~~~sh')] + INSTRUCTIONS +
                         original[original.index('Use a dedicated non-root'):],encoding='utf-8')
        manifest.unlink()
        files = sorted((p for p in root.rglob('*') if p.is_file()), key=bytes)
        if any(p.suffix == '.node' for p in files):
            raise SystemExit('HOLD: native npm extension still present')
        with manifest.open('x',encoding='utf-8') as out:
            for p in files:
                out.write(sha(p) + '  ./' + str(p.relative_to(root)) + '\n')
        for p in [root, *root.rglob('*')]:
            if p.is_symlink():
                raise SystemExit('HOLD: unexpected link')
            p.chmod(0o700 if p.is_dir() or p == root / 'node' else 0o600)
        # Same GNU tar format and compression as the upstream private build.
        subprocess.run(['bash','-eo','pipefail','-c',
            'tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner '
            '-cf - Four-NODE-TEST | gzip -1n > transport.tar.gz'],
            cwd=tmp,check=True,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'})
        archive = Path(tmp) / 'transport.tar.gz'
        installed = sum(p.stat().st_size for p in files) + manifest.stat().st_size
        if installed + archive.stat().st_size > 256 * 1024**2:
            raise SystemExit('HOLD: package alone exceeds the host write budget')
        os.link(archive, target)
        print(sha(target),target.name,sha(manifest),manifest.name,len(files),'files',
              archive.stat().st_size,'compressed bytes',installed,'installed file bytes')

if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
