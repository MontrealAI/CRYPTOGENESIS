"""Exact common-basis admission for isolated, closed TEST books. No oracle for outside offers."""
from itertools import product
from binding import ROOT,sha,canonical,digest,loads,L

PIN='27c42c98c26a7a175e159665208db0a5e4f53cfe6f66cc4efeccdad7eeb1f410'
MODES=['common','unlinked','equivalent','shortfall']
def demand(ok,msg):
    if not ok:raise L.LedgerError(msg)
def source():
    b=(ROOT/'book.json').read_bytes()
    demand(sha(b)==PIN,'unrecognized prior market')
    return loads(b)
def evidence(mode):
    demand(mode in MODES,'unapproved publication')
    b=source()
    # A reference to one accepted output, conditional event and exact payout contract.
    # Hypothetical price points need external coverage independent of any native creation.
    same=dict(customer='Buyer',terms='F16-3',unit='point',units=1,delivery='job3',
              period='single',failure='no-receipt-before-acceptance',index=[0,1,2,3],additions=[0,1,2,3])
    rails='CDMHJF'
    if mode=='equivalent':
        rails+='X';b['quotes'].append(b['quotes'][4].copy())
    return dict(name=mode,base=PIN,book=b,rails=rails,contrary=[],related=[],
            receipt=same,realizations=({rail:same.copy() for rail in rails} if mode!='unlinked' else {}),
            funding=dict(custody='external-TEST-fixture',fund='exclusive-F16',liquid=145 if mode=='shortfall' else 146,
               closeout=7,alreadyPledged=0,priority='first',rights='prepaid-or-refunded',unit='point'),
            publication=0,first=5,through=10)
def assess(e):
    # Pure reconstruction, exposed separately to independent finite tests. Caller checks source identity first.
    b=e['book'];jobs=b['jobs']; names=e['rails'];quotes=b['quotes']
    demand(len(quotes)==len(names) and names in ('CDMHJF','CDMHJFX'),'missing route record')
    demand(not e['contrary'] and not e['related'] and b['recovery']==1,'unresolved evidence')
    spec=e['receipt']; table=e['realizations']
    matched=(set(table)==set(names) and all(canonical(row)==canonical(spec) for row in table.values())
             and spec['index']==spec['additions']==list(range(jobs[3]['extra']+1)))
    common=jobs[3]['extra'] if matched else 0
    rows=[]
    for mask in range(1<<len(jobs)):
        covered=[x for i,x in enumerate(jobs) if mask & (1<<i)]
        if len(covered)>b['funds'] or any(not x['consents'] or x['bid']<x['reserve'] for x in covered):continue
        proceeds=sum(x['proceeds'] for x in covered)+sum(amt for flags,amt in b['synergies'] if mask&flags==flags)
        need=sum(x['bid'] for x in covered)
        value=proceeds-sum(x['reserve'] for x in covered)
        upside=sum(x['extra'] for x in covered)
        for counts in product(*(range(min(len(covered),q['capacity'])+1) for q in quotes)):
            if sum(counts)!=len(covered):continue
            low=sum((q['fixed']+n*q['per']+n*(n-1)) for q,n in zip(quotes,counts) if n)
            high=low+sum((q['setup_risk']+q['unit_risk']*n) for q,n in zip(quotes,counts) if n)
            if proceeds+upside<need+low:continue
            # Subtract the same variable from EVERY choice, even decline. Minimize creation at ties.
            # Keep original lower bound for the objective. The offset is a certificate only.
            rows.append(dict(id='p'+str(mask)+'_'+''.join(map(str,counts)),mask=mask,amounts=list(counts),
                 atoms=counts[4]*1000000,lower=value-high,upper=value+upside-low,cash=proceeds-need-high,
                 floor=value-high-(0 if mask&8 else common),ceiling=value+upside-low-(common if mask&8 else 0),
                 outlay=need+high))
    rows=sorted(rows,key=lambda x:x['id'])
    best=min((r for r in rows if r['cash']>=0),key=lambda x:(-x['lower'],x['atoms'],
               sum(n>0 for n in x['amounts']),x['mask'].bit_count(),x['id']))
    bound=max(r['ceiling'] for r in rows if r['atoms']==0)
    evidence=e['funding']
    free=evidence['liquid']-evidence['alreadyPledged']-evidence['closeout']
    if not best['atoms']:why='zero-cost-or-tie'
    elif best['floor']<=bound:why='no-strict-advantage'
    elif best['outlay']>free:why='insufficient-external-cover'
    else:why='admit'
    return dict(bookRoot=digest('F16-register',e),portfolios=rows,compared=len(rows),offset=common,
        candidate=best['id'],lower=best['floor'],outsideUpper=bound,margin=best['floor']-bound,
        outlay=best['outlay'],free=free,reason=why,new=best['atoms'] if why=='admit' else 0)
def screening(mode):
    e=evidence(mode)
    return dict(ref='RISK',evidence=e,certificate=assess(e))
def authenticate(publication,mode,h):
    expected=evidence(mode)
    demand(canonical(publication['evidence'])==canonical(expected),'different source, rights, liquidity or common exposure')
    demand(expected['first']<=h<=expected['through'],'outside the published decision interval')
    proof=assess(expected)
    demand(canonical(proof)==canonical(publication['certificate']),'unproved economic choice')
    return proof
