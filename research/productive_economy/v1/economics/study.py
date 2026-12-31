"""Frozen finite experiment. Python 3.12+, no network, no money."""
from pathlib import Path
from hashlib import sha256
from itertools import combinations
from random import Random
import json, gzip, sys

BASE=Path(__file__).resolve().parent
PIN='ad3d11c4138182a0e8a56f9d31ce876d1a53f449'
DESIGN='571f110bc49426220f75064c6fa194d628db04531024fd82a634165abdf29a8c'
I=range(4)
ENV=['fast','normal','compression','thin','review','acquisition','delays','liquidity','failure','shared','capture','combined']
POLICIES=['ordinary','commerce','tool','joint','fixed90','adaptive','first','resource','greedy','abstain']
def ceil(x,y):return -(-x//y)

def price(P,d,b,k):
    # Frozen R6 worker game, power 100. Minimize total, break ties by pay vector.
    f=[100*(p['cost']+p['outside']+6) for p in P]
    c=[20*p['cost']+100*(p['outside']+b+6) for p in P]
    floor=[ceil(max(x-600,y-600)+max(100*b,50*k)+1,d) for x,y in zip(f,c)]
    L=[max(z,ceil(max(x,y)+100,d)) for x,y,z in zip(f,c,floor)]
    B={(i,j):ceil(max(f[i]+f[j]+100*k,c[i]+c[j]+100*b)+100,d) for i,j in combinations(I,2)}
    T=[ceil(sum(c)-x+100*(b+153)+100,d) for x in c]
    S=max(sum(L),ceil(sum(T),3),*(L[i]+T[i] for i in I),
          *(ceil(t+T[i]+T[j],2) for (i,j),t in B.items()))
    # A valid point at the bound certifies global minimality. Stop on any gap.
    U=[S-x for x in T]
    for a in range(max(L[0],S-sum(U[1:])),U[0]+1):
        for h in range(max(L[1],B[0,1]-a,S-a-U[2]-U[3]),min(U[1],S-a-B[2,3])+1):
            r=S-a-h
            t=max(L[2],r-U[3],B[0,2]-a,B[1,2]-h)
            if t<=min(U[2],r-L[3],r+a-B[0,3],r+h-B[1,3]):
                return dict(ids=[p['id'] for p in P],pay=[a,h,t,r-t],gross=S,
                    floor=sum(floor),resource=sum(p['cost']+p['outside'] for p in P))
    raise ValueError('unattained bound')

def market(phase,e,rep):
    seed=sha256(f'{PIN}/new-service/1/{phase}/{e}/{rep}'.encode()).hexdigest()
    R=Random(int(seed,16));draw=R.randint
    path=dict(seed=seed,environment=e,seed_capital=530 if e in ['liquidity','combined'] else 1100,
              restricted=80,rounds=[])
    for t in range(8):
        d=30 if e=='capture' and t>=3 else 90
        b=draw(6,10);k=35 if d==30 else 5
        pool=[dict(id=i,controller=(i%6)%3 if e=='shared' and t in [3,4] else i%6,zone=i%5,
                   cost=max(10,draw(18,40)-(t*2 if e=='fast' else 0)),outside=draw(3,11),
                   online=draw(1,100)>6,capital=draw(26,88)) for i in range(7)]
        live=[p for p in pool if p['online'] and p['capital']>=p['cost']+6]
        quotes=[price(g,d,b,k) for g in combinations(live,4) if
                all(len({p[key] for p in g})==4 for key in ['controller','zone'])]
        jobs=[]
        for j in range(draw(0,1) if e=='thin' else draw(1,3)):
            value=draw(460,620)
            cap=value-draw(15,85)-(95 if e in ['compression','combined'] else 0)
            offer=min(cap-1,draw(410,550))
            jobs.append(dict(id=j,kind=['proof-index','replay','reconciliation'][j],value=value,
                outside_ceiling=cap,price=offer,funded=draw(1,100)>8 and not(e=='shared' and t>=6),
                rights=draw(1,100)>5,lag=draw(3,5) if e in ['delays','combined'] else draw(1,2),
                load=draw(0,30),failed=draw(1,100)<=(28 if e in ['failure','combined'] else 4)))
        path['rounds'].append(dict(t=t,pool=pool,audit=d,bribe=b,cartel=k,quotes=quotes,jobs=jobs,
             reviews=draw(0,1) if e in ['review','combined'] else 3,lead=18 if e=='acquisition' else 3))
    return path

def quote(j,m,tool,policy):
    costs=dict(onboarding=6,human=8,inference=12,infrastructure=6,energy=3,
               production=37+j['load']-(30 if tool else 0),maintenance=4+(3 if tool else 0),
               support=6,capital=2*j['lag'],review=18,fees=36)
    menu=[]
    for q in m['quotes']:
        total=q['gross']+sum(costs.values())
        # Include all 60 fee units in the value screen. Workers pay 24 from gross.
        if j['value']<=total+24 or total>=j['price'] or not j['rights'] or not j['funded']:continue
        menu.append((q,dict(id=j['id'],providers=q['ids'],costs=dict(costs,wages=q['gross']),
                           total=total,margin=j['price']-total,
                           welfare=j['value']-(total-q['gross']-18-36+q['resource']+14+40))))
    if not menu:return None
    order={'first':['floor','gross'],'resource':['resource','gross']}.get(policy,['gross','resource'])
    return min(menu,key=lambda x:[x[0][i] for i in order]+[x[0]['ids']])[1]

def portfolio(offers,limit,budget,policy):
    if policy=='abstain':return []
    if policy=='greedy':
        out=[]
        for q in sorted(offers,key=lambda a:-a['margin']):
            if len(out)<limit and q['total']+18<=budget:
                out.append(q);budget-=q['total']+18
        return sorted(x['id'] for x in out)
    choices=(a for n in range(limit+1) for a in combinations(offers,n)
             if sum(x['total']+18 for x in a)<=budget)
    return [q['id'] for q in max(choices,key=lambda a:(sum(x['margin'] for x in a),
                  sum(x['welfare'] for x in a),tuple(-x['id'] for x in a)))]

def run(path,p):
    free=seed=path['seed_capital']-path['restricted'];due=[0]*14
    slots=1;tool=False;rows=[];revenue=0;cost=0;accepted=0;refund=0;security=0;welfare=0
    for m in path['rounds']:
        t=m['t'];free+=due[t]
        lead=min(free,len(m['jobs'])*m['lead']) if p!='abstain' else 0
        free-=lead;cost+=lead;welfare-=lead+63;security-=63
        offers=list(filter(None,[quote(j,m,tool,p) for j in m['jobs'][:lead//m['lead']]]))
        ids=portfolio(offers,min(slots,m['reviews']),free,p)
        booked=0;paid=lead;returning=0
        for i in ids:
            j=m['jobs'][i];x=next(o for o in offers if o['id']==i)
            fail=j['failed'];outlay=x['total']+18*fail
            paid+=outlay;free-=outlay;cost+=outlay;security+=60-40
            welfare+=x['welfare']-(j['value']+18)*fail
            if fail:
                returning+=j['price'];refund+=j['price']
            else:
                due[t+j['lag']]+=j['price'];booked+=j['price'];revenue+=j['price'];accepted+=1
        invest=[];available=max(0,free-seed)
        if p=='fixed90':available=available*9//10
        if t<7 and p not in ['abstain','ordinary']:
            if not tool and p!='commerce' and available>=95 and (p!='adaptive' or (accepted>=2 and t<=4)):
                tool=True;available-=95;invest.append('tool')
            if slots<3 and p!='tool' and available>=110 and (p!='adaptive' or min(len(offers),m['reviews'])>slots):
                slots+=1;invest.append('slot')
        new=95*('tool' in invest)+110*('slot' in invest)
        free-=new;cost+=new;welfare-=new
        assert free>=0
        rows.append(dict(offers=offers,award=ids,expenses=paid,earned=booked,refund=returning,
                         collected=due[t],invest=invest,outlay=new,free=free))
    assert free+sum(due[8:])==seed+revenue-cost
    return dict(profit=revenue-cost,accepted=accepted,sales=revenue,cost=cost,refund=refund,
                received=sum(due[:8]),outstanding=sum(due[8:]),free=free,security_net=security,
                resource_surplus=welfare,reinvested=sum(x['outlay'] for x in rows),rows=rows)

def summarize(paths):
    fields=['profit','sales','cost','accepted','received','outstanding','refund','reinvested','security_net','resource_surplus']
    def stats(p,ps):
        runs=[x['results'][p] for x in ps]
        return dict(**{k:sum(x[k] for x in runs) for k in fields},
            worst_regret=max(max(y['profit'] for y in x['results'].values())-x['results'][p]['profit'] for x in ps),
            loss_paths=sum(x['profit']<0 for x in runs),security_covered=sum(x['security_net']>=0 for x in runs))
    train={p:stats(p,paths[:8])['profit'] for p in POLICIES}
    winner=min(train,key=lambda p:(-train[p],p))
    test=paths[8:]
    return dict(scope='Modeled MU only. Independent draws, equal weights, no probabilities or market inference.',
        design=DESIGN,source=PIN,development=train,selected=winner,test_paths=len(test),
        test={p:stats(p,test) for p in POLICIES},
        per_environment_profit={e:{p:stats(p,[x for x in test if x['environment']==e])['profit']
                                  for p in POLICIES} for e in ENV})
def packed(o):return (json.dumps(o,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
    assert sha256((BASE/'design.md').read_bytes()).hexdigest()==DESIGN
    ps=[]
    for phase,env,n in [('fit',ENV[:8],1),('test',ENV,4)]:
        for e in env:
            for i in range(n):
                path=market(phase,e,i);path['results']={p:run(path,p) for p in POLICIES};ps.append(path)
    s=summarize(ps)
    raw=b''.join(map(packed,ps));s['paths_sha256']=sha256(raw).hexdigest()
    summary=json.dumps(s,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:
        (BASE/'paths.ndjson.gz').write_bytes(gzip.compress(raw,mtime=0))
        (BASE/'summary.json').write_text(summary)
    else:
        assert gzip.decompress((BASE/'paths.ndjson.gz').read_bytes())==raw
        assert (BASE/'summary.json').read_text()==summary
    print(s['selected'],{p:d['profit'] for p,d in s['test'].items()},s['paths_sha256'])
if __name__=='__main__':main()
