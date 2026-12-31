"""Byte-for-byte independent rerun of the JS engine and separate exact regret audit."""
import argparse
import csv
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def demand(ok,reason):
    if not ok: raise ValueError(reason)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def audit(path):
    rows=list(csv.DictReader((path/'contest.csv').read_text().splitlines()))
    summary=list(csv.DictReader((path/'regret.csv').read_text().splitlines()))
    policies=[d['policy'] for d in summary]
    worlds=sorted(set(d['world'] for d in rows))
    pairs={(d['policy'],d['world']):d for d in rows}
    demand(len(pairs)==len(rows)==len(policies)*len(worlds),'grid')
    demand(len(set(policies))==len(policies),'policies')
    exact={}
    for world in worlds:
        best=max(int(pairs[p,world]['net']) for p in policies)
        for p in policies:
            r=pairs[p,world]
            loss=best-int(r['net'])
            measure=Fraction(loss,max(1,abs(best)))
            demand(int(r['loss'])==loss and math.isclose(float(r['regret']),float(measure),rel_tol=1e-13),'row regret')
            exact[p,world]=measure
    output={}
    for name,held in [('training',False),('held',True)]:
        subset=[w for w in worlds if w.startswith('held')==held]
        worst={}
        for r in summary:
            p=r['policy']
            regrets=[exact[p,w] for w in subset]
            worst[p]=max(regrets)
            for suffix,value in [('Max',max(regrets)),('Mean',sum(regrets)/len(regrets))]:
                demand(math.isclose(float(r[name+suffix]),float(value),rel_tol=1e-13),'aggregate regret')
        opt=min(worst.values())
        output[name]=dict(worlds=subset,winners=[p for p in policies if worst[p]==opt],worst_regret=str(opt))
    ties=[]
    for i,p in enumerate(policies):
        for q in policies[:i]:
            if all(exact[p,w]==exact[q,w] for w in worlds):ties.append([q,p])
    return dict(matched_pairs=len(rows),policies=policies,identical_net_profiles=ties,groups=output)

def main():
    sources=['model.js','build.js','games/policy.js','contest.js']
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        (work/'games').mkdir()
        for name in sources:
            (work/name).write_bytes((ROOT/name).read_bytes())
        for name in ['build.js','contest.js']:
            subprocess.run(['node',name],cwd=work,stdout=subprocess.PIPE,check=True)
        payload={}
        for f in sorted((work/'data').iterdir()):
            demand(f.read_bytes()==(ROOT/'data'/f.name).read_bytes(),'artifact mismatch '+f.name)
            payload[f.name]=digest(f)
        result=dict(scope='Fresh execution of the same JavaScript in a temporary directory. Independent rational regret audit.',status='PASS',
                    source_sha256={k:digest(ROOT/k) for k in sources},
                    output_sha256=payload,contest=audit(work/'data'))
        return (json.dumps(result,indent=2)+'\n').encode()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--emit',action='store_true',help='Return the new readback only. Default compares against frozen report.')
    a=p.parse_args()
    data=main()
    if not a.emit:
        demand(data==(HERE/'rebuilt.json').read_bytes(),'frozen readback')
    print(data.decode(),end='')
