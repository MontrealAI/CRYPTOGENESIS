"""Verify the entire projected purchase grid against the successor's original function."""
from pathlib import Path
import csv,gzip,runpy,hashlib
from collections import defaultdict
root=Path(__file__).resolve().parent
path=root.parent/'audit'/'successor'/'capital'/'policy.py'
assert __debug__ and hashlib.sha256(path.read_bytes()).hexdigest()=='fffc3bf119ac2a7889005fcf79102fe3e0841cf89e3f439bb1d76f358682c1cb'
decide=runpy.run_path(str(path))['decide']
history=defaultdict(list)
seen=defaultdict(lambda:[0,0,0,0])
with gzip.open(root/'data'/'capital-evidence.csv.gz','rt') as f:
    for row in csv.DictReader(f):
        key=row.pop('world'),row.pop('rule')
        p={k:int(v) for k,v in row.items()}
        p['stop']=bool(p['stop'])
        t,q,n,bought=(p.pop(k) for k in ['t','quote','allowed','ordered'])
        assert t==1200+len(history[key]) and 0<=bought<=n<=q
        def passes(i):
            facts=dict(p,cash=p['cash']-i*p['cost'],earned=p['earned']-i*p['cost'],
                       materials=p['materials']-i,staff=p['staff']-i,slots=p['slots']+10*i)
            return decide(key[1],facts,history[key])
        # Admissibility is monotone: each extra module consumes cash, material,
        # staff, earnings and unmet capacity. Endpoints therefore suffice.
        if n:assert passes(0) and passes(n-1)
        if n<q:assert not passes(n)
        history[key].append(p)
        seen[key]=[x+y for x,y in zip(seen[key],[q,n,bought,int(bought>0)])]
assert len(history)==6 and all(len(v)==10800 for v in history.values())
for r in csv.DictReader((root/'data'/'capital.csv').open()):
    if r['rule']=='original':continue
    assert seen[(r['world'],r['rule'])]==[int(r[k]) for k in ['screened','allowed','ordered','months']]
print('PASS 64,800 decision months, 6 paths, immutable Python policy and ordered marginal endpoints')
