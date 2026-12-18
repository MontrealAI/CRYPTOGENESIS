"""Stage #269 service and exact #190 Python files from two verified checkouts."""
import json,hashlib,shutil,sys
from pathlib import Path
source,adapter,review,target=map(Path,sys.argv[1:])
spec=json.loads((review/'runtime.json').read_bytes())
def copy(f,k):
    data=f.read_bytes()
    if hashlib.sha256(data).hexdigest()!=spec['files'][k]: raise ValueError(k)
    p=target/k
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(data)
for k in spec['files']:
    if k.startswith('baseline/'): copy(source/k[9:],k)
    if k in ('web/port.py','web/field.py','package-lock.json'): copy(adapter/k,k)
    if k in ('service.py','guard.py','base.json','tip.json','selection.json') and (review/k).is_file(): copy(review/k,k)
import subprocess
for k,repo in [('base.json',source),('tip.json',adapter)]:
    if (target/k).exists(): continue
    files={}
    for row in subprocess.check_output(['git','-C',repo,'ls-tree','--full-tree','-rz','HEAD']).split(b'\0'):
        if not row: continue
        head,path=row.decode().split('\t',1)
        mode,kind,blob=head.split()
        if kind=='blob': files[path]=[mode,blob]
    (target/k).write_text(json.dumps(files,separators=(',',':'),ensure_ascii=False))
    if hashlib.sha256((target/k).read_bytes()).hexdigest()!=spec['files'][k]: raise ValueError(k)
if len(list((target/'baseline').rglob('*.py')))!=770: raise ValueError('module count')
