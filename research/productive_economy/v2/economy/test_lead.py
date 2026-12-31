"""Synthetic inputs only. No contact, transaction, or evidence of a real mandate."""
from pathlib import Path
from copy import deepcopy
import json,sys
from lead import *
R=Path(__file__).resolve().parent
t=dict(unit='scenario-cent',consent_only=True,term='example-1',posted=2750,readiness=120,per_call=20,recovery_terms=2,slots=2,success_floor_pct=88,minimum_gain=100)
h=digest(t)
funds=dict(cash=11000,prior=2000,collected=18200,full_expense=8900,earned_held=1000,cap=6400,spent=600,review_slots=2,power_floor_pct=100,
 ledger_checked=True,head_current=True,authority_checked=True,controls_checked=True,finite_term=True,term=t['term'],existing_entitlements=['old'])
def lead(n):
    d=dict(id=f'inquiry-{n}',terms_sha256=h,entitlement=f'right-{n}',funding_reference=f'buyer-escrow-{n}',buyer_limit=3500,use_value=4000,outside_price=3200,
        roles={k:dict(controller='mock-'+k,domain='zone-'+k) for k in ROLES},evidence={k:digest(['mock',n,k]) for k in PROOFS},
        voluntary=True,own_rights=True,no_circularity=True,fixed_review_fee=True,timely_appeal=True,quality_bound=True,escrow_planned=True,verdict_independent=True,
        alternatives={})
    for name,extra in zip(ALTS,[0,170,1200,500,940]):
        c=dict(zip(COSTS,[65,100,50,extra if name in ('reuse','develop') else 0,extra if name in ('human','hybrid') else 0,
                          120 if name=='hybrid' else 0,95,15,45,600,75,50,160,140,50,55,30]))
        d['alternatives'][name]=dict(meets_spec=True,rights=True,costs=c,outside_return=55,worst_outlay=sum(c.values())+660)
    return d
a,b,c,d=[lead(i) for i in range(4)]
b['outside_price']=2400
del c['evidence']['appeal']
d['roles']['reviewer']=d['roles']['provider']
s=dict(funds=funds,leads=[a,b,c,d])
result=screen(t,h,s)
assert [u['decision'] for u in result['decisions'].values()]==['recommend','abstain','screen','decline']
assert result['planned_net']>0 and result['amount_authorized']==0
assert result['proposed_worst_cash']+result['contingency']<=result['unrestricted_earned_ceiling']==5800
def single(item,f=funds):return screen(t,h,dict(funds=f,leads=item))['decisions'][item['id']]
assert single(a)['method']=='ordinary'
for delta in [dict(entitlement='old'),dict(voluntary=False),dict(no_circularity=False),dict(terms_sha256='changed'),dict(verdict_independent=False),dict(funding_reference='')]:
    assert single(a|delta)['decision']!='recommend'
for delta in [dict(collected=8000),dict(prior=10900),dict(cap=600),dict(head_current=False),dict(review_slots=0),dict(finite_term=False),dict(term='stale')]:
    assert single(a,funds|delta)['decision']=='abstain'
for delta in [dict(funding_reference=a['funding_reference']),dict(entitlement=a['entitlement'])]:
    both=screen(t,h,dict(funds=funds,leads=[a,lead(7)|delta]))
    assert all(row['decision']=='decline' for row in both['decisions'].values())
for delta in [dict(posted=5000),dict(posted=True)]:
    try:screen(t|delta,h,s)
    except ValueError:pass
    else:raise ValueError('reprice')
alt=deepcopy(a)
alt['alternatives']['ordinary']['rights']=False
assert single(alt)['method']=='reuse'
more=screen(t,h,dict(funds=funds,leads=[a,lead(3),lead(7)]))
assert len([v for v in more['decisions'].values() if v['decision']=='recommend'])==2
for name,data in [('prices',t),('intake',s),('decision',result)]:
    p=R/(name+'.json')
    payload=json.dumps(data,sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv:p.write_text(payload)
    else:assert p.read_text()==payload
print('PASS',h)
