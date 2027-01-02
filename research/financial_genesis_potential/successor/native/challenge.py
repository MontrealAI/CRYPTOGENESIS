"""Local post-profile challenge of the economic evaluator. Independent discrete outcome enumeration."""
from pathlib import Path
from dataclasses import asdict
from collections import Counter
import sys,hashlib,json,os
from basis import ROOT,evidence,assess,source,MODES
from enumerate_book import oracle
if not __debug__:raise ValueError('assertions required')
E=ROOT.parent/'base/economics'
sys.path.insert(0,str(E))
for n,v in {'holdout.py':'9372ff49c03fe98af8749b925bbf0ab0129e30b512884a6971768616c3b41720',
            'engine.py':'9b4b4feb4786b401b04384ae7409364146bfdee68ea75675f50c719be0019bdf',
            'second.txt':'d7a1679c0f3348c381e7c945b8a04081d4547eec9dbf8199378b2b52d2384c41'}.items():
    assert hashlib.sha256((E/n).read_bytes()).hexdigest()==v
os.chdir(E)
import holdout
def prior():
    holdout.SEED=int((E/'second.txt').read_text())
    b=next(x['uncertain'] for i,_,_,x in holdout.books() if i==16)
    assert source()==json.loads(json.dumps(asdict(b)))
def challenge():
    prior()
    holdout.SEED=int((ROOT/'fresh-seed.txt').read_text())
    totals=Counter()
    for idx,_,_,cases in holdout.books():
        # TEST only. Admit all existing settlement at reported F cost as an extra rival.
        b=json.loads(json.dumps(asdict(cases['uncertain'])))
        points=list(range(1+b['jobs'][3]['extra']))
        seen=[]
        for mode in ('unlinked','common'):
            e=evidence(mode);e['book']=b;e['funding']['liquid']=1000
            for row in [e['receipt'],*e['realizations'].values()]:
                row.update(index=points,additions=points)
            a=assess(e)
            rows,best,upper,amount=oracle(b,e['rails'],mode=='common',1000)
            assert rows==a['portfolios'] and a['new']==amount and a['outsideUpper']==upper
            assert best['id']==a['candidate']
            assert (a['margin']>0 and amount>0) or amount==0
            totals[mode+'_issued']+=bool(amount);totals['comparisons']+=1
            totals['feasible_rows']+=len(rows)
            seen.append(amount)
        totals['books']+=1
        totals['stand_down_under_shared']+=bool(seen[0] and not seen[1])
        totals['newly_admitted_under_shared']+=bool(not seen[0] and seen[1])
        # An admitted common basis can be used only if it helps. TEST book 16 has a positive marginal effect.
        # Fallback is the original standalone certificate when it is independently sufficient.
    for m in MODES:
        e=evidence(m)
        if m=='common':
            for rail in e['rails']:
                x=evidence(m);x['realizations'][rail]['period']='other'
                bad=assess(x)
                assert bad['new']==bad['offset']==0
                totals['period_controls']+=1
    return totals
if __name__=='__main__':
    counts=challenge()
    p=ROOT/'challenge.json'
    if '--record' in sys.argv:
        assert not p.exists()
        p.write_text(json.dumps(counts,indent=2,sort_keys=True)+'\n')
    assert counts==json.loads(p.read_text())
    print('Additional finite economic checks',dict(counts))
