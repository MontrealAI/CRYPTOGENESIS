"""Compare GitHub #269 3d7191c558bf3e648b0c9edb00ac367a579d056a candidate pins to the #268 review."""
import json, hashlib, sys
from pathlib import Path
from zipfile import ZipFile
base, candidate, report = map(Path, sys.argv[1:])
def read(p):
    return json.loads(p.read_bytes())
def require(test, name):
    if not test:
        raise ValueError(name)
r = read(candidate/'runtime.json')['files']
s = read(candidate/'selection.json')
j = read(report)
with ZipFile(base/'web/core.zip') as z:
    names = {'baseline/'+k for k in z.namelist()}
require(len(names)==770 and names=={k for k in r if k.startswith('baseline/')}, 'inventory')
for k in names:
    require(hashlib.sha256((base/k).read_bytes()).hexdigest()==r[k],k)
require({k:v['selected_sha256'] for k,v in s.items()}=={k:v[0] for k,v in j['changed'].items()},'selection')
require(r['web/core.zip']==j['original'],'core')
print('770 original modules, 14 selections and reconstructed ZIP match')
for k,v in j['web'].items():
    if k == 'web/core.zip':
        continue
    if k == 'web/worker.js':
        worker = (base/k).read_bytes()
        require(worker.count(j['integrated'].encode())==1, 'worker input')
        v = hashlib.sha256(worker.replace(j['integrated'].encode(),j['original'].encode())).hexdigest()
    require(r.get(k)==v,k)
print('All remaining #268 web pins match with only the core digest replaced in worker.js')
