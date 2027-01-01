"""Verify the post hoc policy comparison and compute finite-set regret exactly."""
import argparse, csv, hashlib, json, math
from fractions import Fraction
from pathlib import Path

root=Path(__file__).resolve().parent
def must(ok,reason):
    if not ok: raise ValueError(reason)
def table(p):
    return list(csv.DictReader(p.read_text().splitlines()))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def review():
    spec=json.loads((root/'extension.json').read_bytes())
    table1=table(root/'extension.csv')
    policy=list(spec['policies'])
    candidate=spec['candidate']
    old={(r['world'],r['policy']):r for r in table(root.parent/'data/contest.csv')}
    by_pair={(r['world'],r['policy']):r for r in table1}
    must(len(table1)==len(by_pair)==len(policy)*(len(spec['reused'])+len(spec['fresh'])),'matrix coverage')
    controls=0
    out={}
    for group in ('reused','fresh'):
        worlds=spec[group]
        measures={p:[] for p in policy}
        ranks={p:[] for p in policy}
        for w in worlds:
            group_rows=[by_pair[w,p] for p in policy]
            best=max(int(r['net']) for r in group_rows)
            def vector(row):
                return tuple(int(row[k])*sign for k,sign in zip(['net','accepted','securityUSD','unavailable','traffic'],[1,1,-1,-1,-1]))
            for p in policy:
                row=by_pair[w,p]
                must(row['group']==group and int(row['alphaCash'])>=0 and int(row['securityUSD'])>=0,'scope or budget')
                if (w,p) in old:
                    ref=old[w,p]
                    for a,b in [('net','net'),('alphaCash','alphaCash'),('accepted','accepted'),('cost','securityUSD'),('unavailable','unavailable')]:
                        must(ref[a]==row[b],'control mismatch')
                    controls+=1
                loss=best-int(row['net'])
                ratio=Fraction(loss,max(1,abs(best)))
                must(int(row['loss'])==loss and math.isclose(float(row['regret']),float(ratio),rel_tol=1e-14),'regret')
                measures[p].append((w,ratio))
                front=not any(all(a>=b for a,b in zip(vector(other),vector(row))) and vector(other)!=vector(row) for other in group_rows)
                ranks[p].append(int(front))
        out[group]={}
        for p in policy:
            worst=max(measures[p],key=lambda pair:pair[1])
            changes=[int(by_pair[w,p]['net'])-int(by_pair[w,'target']['net']) for w in worlds]
            out[group][p]=dict(max_regret_exact=str(worst[1]),max_regret=float(worst[1]),first_worst_world=worst[0],mean_regret=float(sum(x[1] for x in measures[p])/len(worlds)),
                               wins=sum(x>0 for x in changes),ties=changes.count(0),losses=sum(x<0 for x in changes),nondominated_worlds=sum(ranks[p]))
    return dict(status='PASS',scope='Post hoc joint design. A closed finite comparison only.',candidate=candidate,
                exact_overlap_controls=controls,matched_runs=len(table1),fresh_worlds=len(spec['fresh']),
                design_sha256=sha(root/'extension.json'),source_sha256=sha(root/'explore.js'),results_sha256=sha(root/'extension.csv'),summary=out)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--emit',action='store_true')
    a=p.parse_args()
    raw=(json.dumps(review(),indent=2)+'\n').encode()
    if not a.emit:
        must(raw==(root/'extension-audit.json').read_bytes(),'audit result')
    print(raw.decode(),end='')
