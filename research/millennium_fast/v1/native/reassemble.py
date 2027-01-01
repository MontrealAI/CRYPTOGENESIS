"""Private readback helper. Output stays private. Public deliverables use only aggregate results."""
import hashlib, json, sys, zipfile
from pathlib import Path
root=Path(sys.argv[1])
pins=json.loads(Path(sys.argv[2]).read_text())['archive_digests']
prefix='millennium-v5-smoke2/'
out=root/prefix
out.mkdir(mode=0o700,exist_ok=True)
def require(x):
    if not x: raise ValueError('archive identity or layout mismatch')
def digest(x):return hashlib.sha256(x).hexdigest()
for name,sha in pins.items():
    if not name.startswith('R318-Millennium-V5'):continue
    path=root/name
    require(digest(path.read_bytes())==sha)
    with zipfile.ZipFile(path) as arc:
        files=json.loads(arc.read('SHA256.json'))
        require(set(files)|{'SHA256.json'}|({'BOUNDARY.json'} if 'Partial' in name else set())==set(arc.namelist()))
        for item,expected in files.items():
            raw=arc.read(item)
            require(digest(raw)==expected)
            if item.startswith(prefix):
                n=item[len(prefix):]
                if n.isdecimal() or n in ('summary.json','bound.json','schedule.json'):
                    target=out/n
                    if target.exists():require(target.read_bytes()==raw)
                    else:target.write_bytes(raw)
    print(name,len(files),flush=True)
require({int(p.name) for p in out.iterdir() if p.name.isdecimal()}==set(range(1,1954)))
require(digest((root/'millennium-v5-1000-verified.json').read_bytes())=='3cb6985f1163dc4357cb58a09f72a5dd62ec4db613d127769ee367504699a852')
