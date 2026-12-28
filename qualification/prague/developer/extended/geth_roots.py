"""From the kit source root run PYTHONPATH=. python geth_roots.py EEST_ARCHIVE AUTHENTICATED_EVM > geth-roots.jsonl"""
from hashlib import file_digest
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json,sys,tarfile
from qualification.forks.vectors import project, digest, ARCHIVE
if __name__ == '__main__':
    archive,evm=map(Path,sys.argv[1:])
    for path,pin in ((archive,ARCHIVE),(evm,'80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8')):
        with path.open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=pin: raise ValueError('wrong artifact')
    selected={}
    with tarfile.open(archive,'r|gz') as t:
        for m in t:
            if not m.name.startswith('fixtures/state_tests/') or not m.name.endswith('.json'): continue
            for name,row in json.load(t.extractfile(m)).items():
                if 'Prague' in row['post'] and project(row):
                    if name in selected: raise ValueError(name)
                    selected[name]=row
    if len(selected)!=1391: raise ValueError('partition')
    failures=[]
    with TemporaryDirectory() as d:
        path=Path(d)/'tests.json'
        for i in range(0,len(selected),64):
            group={k:selected[k] for k in sorted(selected)[i:i+64]}
            path.write_text(json.dumps(group))
            r=run([str(evm.resolve()),'statetest',str(path)],capture_output=True,timeout=300)
            rows=json.loads(r.stdout)
            actual={row['name']:row for row in rows if row['fork']=='Prague'}
            if len(rows)!=len(group) or set(actual)!=set(group): raise ValueError('incomplete results')
            for k,v in group.items():
                row=actual[k]
                expected=v['post']['Prague'][0]['hash']
                match=row.get('pass') is True and row.get('stateRoot')==expected
                print(json.dumps(dict(case=k,input=digest(project(v)),original=expected,geth=row.get('stateRoot'),match=match,error=row.get('error')),sort_keys=True),flush=True)
                if not match: failures.append(k)
    if failures: raise ValueError(failures)
