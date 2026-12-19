"""Build a portable Linux TEST directory with private on-demand Helia storage."""
from hashlib import sha256
from pathlib import Path
import os
import shutil
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from build import assemble

retention = here.parents[1]/'genesis_test/join/native/multiuser/live/continuous/mesh/passage/retention'
dist, out = map(Path,sys.argv[1:])
os.umask(0o077)
out.mkdir()
(out/'application').mkdir()
for name, expected in {
    'app.car':'83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc',
    'manifest.json':'01fdced62796dd80b469d08e518b11403e5bf3f9a1b2e5a2fe92609aca13d14d'
}.items():
    data = (dist/name).read_bytes()
    if sha256(data).hexdigest()!=expected:
        raise ValueError(name)
    (out/name).write_bytes(data)
for name in ('node.mjs','cold.mjs','review.json','Open-NODE.sh','START-HERE.md'):
    shutil.copyfile(here/name,out/name)
(out/'Open-NODE.sh').chmod(0o700)
for name in ('archive.mjs','package-lock.json','package.json','application/delivery.mjs',
             'application/unixfs.mjs','application/preserve.mjs'):
    shutil.copyfile(retention/name,out/name)
(out/'index.html').write_bytes(assemble(desktop=True))
# Use a clean npm ci from the retention lock. Never collect local operator state.
for path in (retention/'node_modules').rglob('*'):
    if '.bin' in path.parts:
        continue
    if path.is_symlink():
        raise ValueError(path)
    if path.is_file():
        target=out/path.relative_to(retention)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(path,target)
files=sorted(f for f in out.rglob('*') if f.is_file())
(out/'SHA256SUMS').write_text(''.join(sha256(f.read_bytes()).hexdigest()+'  '+str(f.relative_to(out))+'\n' for f in files))
print(len(files),'files')
