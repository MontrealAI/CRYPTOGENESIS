"""Deterministic Ubuntu amd64 review package. No network or signing."""
from pathlib import Path
from hashlib import sha256
import os
import shutil
import subprocess
import sys
import tempfile

here=Path(__file__).resolve().parent
name='sovereign-node-test-preserve'
def run(*args):
    subprocess.run(args,check=True)
def hashfile(p):
    with p.open('rb') as f:
        return __import__('hashlib').file_digest(f,'sha256').hexdigest()

def package(dist,site,node,notices,output,version):
    if version not in ('0.2.0~test1','0.2.0~test2') or output.exists():
        raise ValueError('New review package required')
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        root=Path(temp)
        kit=root/'usr/lib'/name
        kit.parent.mkdir(parents=True)
        run(sys.executable,'-I','-B',here.parent/'desktop/package.py',dist,kit)
        run(sys.executable,'-I','-B',here/'stage.py',site,kit)
        for path,expected in [('bin/node','33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f'),
                              ('LICENSE','0d3371e921ea91519c5fb046f169eb2fb3ac3a9cee53d06a7e87604425dc491b')]:
            if hashfile(node/path)!=expected:
                raise ValueError(path)
        shutil.copyfile(node/'bin/node',kit/'node')
        shutil.copyfile(node/'LICENSE',kit/'NODE-LICENSE')
        for f in ['NOTICES.md','WALLET-LICENCE.md']:
            shutil.copyfile(notices/f,kit/f)
        shutil.copyfile(here/'START-HERE.md',kit/'START-HERE.md')
        (kit/'Open-NODE.sh').write_text("""#!/bin/sh
set -eu
umask 077
unset NODE_OPTIONS NODE_PATH
cd "$(dirname "$(readlink -f "$0")")"
awk '$2 != "app.car"' SHA256SUMS | sha256sum --quiet -c -
exec ./node node.mjs
""")
        files=sorted(p for p in kit.rglob('*') if p.is_file() and p!=kit/'SHA256SUMS')
        (kit/'SHA256SUMS').write_text(''.join(hashfile(p)+'  '+str(p.relative_to(kit))+'\n' for p in files))
        desktop=root/'usr/share/applications'/(name+'.desktop')
        desktop.parent.mkdir(parents=True)
        icon=root/'usr/share/icons/hicolor/scalable/apps'/(name+'.svg')
        icon.parent.mkdir(parents=True)
        shutil.copyfile(here.parent/'packaging/node.svg',icon)
        desktop.write_text(f"""[Desktop Entry]
Type=Application
Name=SOVEREIGN Ω NODE ∞ — TEST Preview
Name[fr]=SOVEREIGN Ω NODE ∞ — Aperçu TEST
Exec=/usr/lib/{name}/Open-NODE.sh
Icon={name}
Terminal=false
Categories=Utility;
""")
        control=root/'DEBIAN/control'
        control.parent.mkdir()
        size=sum((p.stat().st_size+1023)//1024 for p in files)
        control.write_text(f"""Package: {name}
Version: {version}
Architecture: amd64
Maintainer: MontrealAI <MontrealAI@users.noreply.github.com>
Section: utils
Priority: optional
Installed-Size: {size}
Depends: xdg-utils, libc6 (>= 2.35), libstdc++6, libgcc-s1
Description: SOVEREIGN NODE offline TEST review with opt-in Helia storage
 Historical test data only. No public services or installation scripts.
""")
        for p in [root,*root.rglob('*')]:
            p.chmod(0o755 if p.is_dir() or p in (kit/'node',kit/'Open-NODE.sh') else 0o644)
            os.utime(p,(1700000000,1700000000))
        os.environ['SOURCE_DATE_EPOCH']='1700000000'
        run('dpkg-deb','--root-owner-group','-Zgzip','-z4','--build',root,output)
        print(hashfile(output),output.name)

if __name__=='__main__':
    package(*map(Path,sys.argv[1:6]),sys.argv[6])
