"""Run with pinned upstream modules on PYTHONPATH. No ledger writes."""
from itertools import product,permutations
from contract import admit,decide,protect
from cover import quote
from cryptogenesis import sov_constitution as c
from cryptogenesis.ledger import LedgerError
import json

def run():
    terms=dict(funds=104,prior=40,rights=True,checker='R',provider='ABCD',orders=tuple('1234'),price=8,audit_cap=8)
    s=admit(**terms)
    assert protect(s)==104
    for k,v in [('rights',False),('funds',103),('prior',41),('checker','A'),('provider','ABCA'),('orders',tuple('1231'))]:
        assert not admit(**dict(terms,**{k:v}))
    n=0
    for choices in product(('evidenced','deficient','contested'),repeat=4):
        for path in permutations(range(4)):
            state=s
            for i in path:
                args=(str(i+1),'ABCD'[i],'R',choices[i],8 if i%2 else 3)
                assert not decide(state,args[0],args[1],'D',args[3],args[4])
                state=decide(state,*args)
                assert not decide(state,*args)
                assert state['cash']>=protect(state)
            paid=sum(row[2] for row in state['entries'].values())
            assert paid==8*choices.count('evidenced') and state['cash']+paid+22==104
            n+=1
    paths=n;assert paths==1944
    q=dict(cash=160,held=40,liquid=100,power_floor=50,recovery=2,horizon=12,duty=10,variable=1,controls=True,assent=True)
    count=0
    for budget,power,l,r in product(range(350),(1,25,33,50,100),(0,50,100),range(6)):
        row=quote(**dict(q,cash=budget,power_floor=power,liquid=l,recovery=r))
        if budget<40:assert row is None
        else:
            costs=next(x for x in range(1,1001) if x*power>=1000)
            call=next(x for x in range(1,101) if x*power>=100)
            feasible=[i for i in range(1,13) if 100*(i*(costs+call)+r*costs)<=(budget-40)*l]
            assert row['periods']==max(feasible,default=0) and row['authorized']==0
        count+=1
    for x in ['controls','assent','power_floor','recovery']:
        assert quote(**dict(q,**{x:None})) is None
    # Direct inherited fee-only predicate at both sides of the discontinuity.
    m=0
    for n,share,cost,backing,steady in product((4,20,64),(1000,5000,10000),(1,5,20),(0,1,4),(False,True)):
        seats={f'seat{i}' for i in range(n)}
        least=(max(0,cost-backing)*10000*n+share-1)//share
        for f in {0,max(0,least-1),least,least+1}:
            doc=dict(interval='finite',gross_fee_floor_atoms=str(f),operators={o:dict(routine_cost_atoms=str(cost-1),
                recovery_cost_atoms='1',reserve_cap_atoms=str(backing)) for o in seats})
            try:
                response=c._interval(doc,seats,share,fee_only=steady)
                assert response==('finite',n*backing)
                ok=True
            except LedgerError:ok=False
            assert ok==((not steady or backing==0) and f>=least)
            m+=1
    # H37 documentary limits retained. There is no operation on the historical accounts.
    gaps=[max(0,due-cash) for due,cash in [(231,205),(12,2)]]
    assert gaps==[26,10]
    return dict(eligible_contract_paths=paths,decisions=paths*4,liquidity=count,
          native_interval_calls=m,H37=gaps,example=quote(**q))
if __name__=='__main__':
    assert __debug__
    print(json.dumps(run(),indent=2))
