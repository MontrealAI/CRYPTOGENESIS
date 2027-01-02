"""Discrete-state audit, independent of the native selector and of the archived economic engine."""
from itertools import product
from hashlib import sha256
from pathlib import Path
import json

def oracle(book,rails,shared,liquid):
    # Assign each job to any one provider, or decline. Keep independent finance uncertainty
    # endpoints. For every shared event realization evaluate every route under the same numeraire.
    jobs=book['jobs']
    rows={}
    for assignment in product('-'+rails,repeat=len(jobs)):
        chosen=[i for i,v in enumerate(assignment) if v!='-']
        if len(chosen)>book['funds'] or any(not jobs[i]['consents'] or jobs[i]['reserve']>jobs[i]['bid'] for i in chosen):continue
        mask=sum(1<<i for i in chosen)
        counts=[assignment.count(c) for c in rails]
        key='p%d_'%mask+''.join(map(str,counts))
        if key in rows:continue
        quotes=book['quotes']
        if any(n>q['capacity'] for n,q in zip(counts,quotes)):continue
        aggregate=sum(x for required,x in book['synergies'] if required&mask==required)
        v=sum(jobs[i]['proceeds'] for i in chosen)+aggregate
        ask=sum(jobs[i]['bid'] for i in chosen)
        labor=sum(jobs[i]['reserve'] for i in chosen)
        low=sum(q['fixed']+sum(q['per']+2*i for i in range(n)) for q,n in zip(quotes,counts) if n)
        spread=sum(q['setup_risk']+q['unit_risk']*n for q,n in zip(quotes,counts) if n)
        high=low+spread
        if v+sum(jobs[i]['extra'] for i in chosen)-low<ask:continue
        bounds=[]; normalized=[]
        remaining=sum(jobs[i]['extra'] for i in chosen if not (i==3 and shared))
        for realization in range((jobs[3]['extra'] if shared else 0)+1):
            for bonus,cost in product([0,remaining],[low,high]):
                value=v+bonus+(realization if 3 in chosen else 0)-labor-cost
                bounds.append(value);normalized.append(value-realization)
        rows[key]=dict(id=key,mask=mask,amounts=counts,atoms=assignment.count('J')*1000000,
                    lower=min(bounds),upper=max(bounds),cash=v-ask-high,
                    floor=min(normalized),ceiling=max(normalized),outlay=ask+high)
    best=sorted([r for r in rows.values() if r['cash']>=0],
                key=lambda r:(-r['lower'],r['atoms'],len(r['amounts'])-r['amounts'].count(0),r['mask'].bit_count(),r['id']))[0]
    threshold=max(r['ceiling'] for r in rows.values() if not r['atoms'])
    authorized=best['atoms'] if best['floor']>threshold and best['outlay']<=liquid-7 else 0
    return [rows[x] for x in sorted(rows)],best,threshold,authorized

def confirm(publication,mode,serialize,hash_it):
    raw=(Path(__file__).parent/'book.json').read_bytes()
    assert sha256(raw).hexdigest()=='27c42c98c26a7a175e159665208db0a5e4f53cfe6f66cc4efeccdad7eeb1f410'
    b=json.loads(raw)
    cert=publication['certificate'];e=publication['evidence']
    matched=mode!='unlinked'
    rails='CDMHJF'
    if mode=='equivalent':
        rails+='X'
        b['quotes'].append(dict(b['quotes'][4]))
    assert serialize(b)==serialize(e['book']) and e['name']==mode and e['rails']==rails
    assert e['base']==sha256(raw).hexdigest() and e['first']==5 and e['publication']==0 and e['through']==10
    assert e['contrary']==e['related']==[] and e['funding']['alreadyPledged']==0
    receipt=dict(customer='Buyer',terms='F16-3',unit='point',units=1,delivery='job3',
              period='single',failure='no-receipt-before-acceptance',index=[0,1,2,3],additions=[0,1,2,3])
    assert e['receipt']==receipt and e['realizations']==({r:receipt for r in rails} if matched else {})
    liquid=145 if mode=='shortfall' else 146
    assert e['funding']['liquid']==liquid and e['funding']['closeout']==7
    rows,best,threshold,authorized=oracle(b,rails,matched,liquid)
    assert serialize(cert['portfolios'])==serialize(rows) and len(rows)==cert['compared']
    assert best['id']==cert['candidate'] and cert['lower']==best['floor']
    assert cert['outsideUpper']==threshold and cert['margin']==best['floor']-threshold
    assert cert['free']==liquid-7 and cert['outlay']==best['outlay']
    assert cert['offset']==(3 if matched else 0)
    assert cert['bookRoot']==hash_it('F16-register',e)
    assert cert['new']==authorized==(1000000 if mode=='common' else 0)
    return best if authorized else None
