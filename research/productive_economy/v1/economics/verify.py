"""Second implementation. Reads evidence, never imports the policy code."""
from hashlib import sha256
from itertools import combinations,product
from collections import Counter
from pathlib import Path
from functools import lru_cache
import gzip,json,sys
if not __debug__:raise SystemExit('assertions required')
root=Path(__file__).resolve().parent
read=lambda name:json.loads((root/name).read_text())
stats=Counter()
worst=[-10**9]*4
ir=10**9
patterns=[]
for a in product(range(6),repeat=4):
    if any(a):patterns.append((*a,a.count(3)>=2,a.count(4)>=2,a.count(4)>=3,3-a.count(0)))
@lru_cache(None)
def certify(P,d,b,k,w):
    global ir
    stats['distinct_quotes']+=1
    F=[];C=[];base=[];payoffs=[]
    for (c,o),v in zip(P,w):
        honest=100*(v-c-o-6)
        ir=min(ir,honest)
        fake=(100-d)*v
        censor=fake+100*b-80*c
        payoffs.append((0,-honest,fake-40*c-honest,fake-honest,censor-honest,-100))
        F.append(100*(c+o+6));C.append(20*c+100*(o+6+b))
        base.append(1+(max(100*(c+o),20*c+100*(o+b))+max(100*b,50*k))//d)
    assert all(x>=y for x,y in zip(w,base))
    # Necessary homogeneous deviations, independently summed.
    def lower(S):
        n=len(S)
        x=sum(F[i] for i in S)+(100*k if n>=2 else 0)
        y=sum(C[i] for i in S)+(100*b if n>=2 else 0)+(15300 if n>=3 else 0)
        return (max(x,y)+99+d)//d
    seats=set(range(4))
    T=[lower(seats-{i}) for i in range(4)]
    L=[max(base[i],lower([i])) for i in range(4)]
    certificates=[sum(L),(sum(T)+2)//3]+[x+y for x,y in zip(L,T)]
    certificates.extend((T[i]+T[j]+lower([i,j])+1)//2 for i,j in combinations(seats,2))
    assert max(certificates)==sum(w)
    A,B,C,D=payoffs
    for a,h,c,e,f,z,t,n in patterns:
        g=A[a]+B[h]+C[c]+D[e]+100*(f*k+z*b+t*153)
        assert g<=-100
        if g>worst[n]:worst[n]=g
    return sum(base)

def groups(m):
    live=[p for p in m['pool'] if p['cost']+6<=p['capital'] and p['online']]
    groups=[v for v in combinations(live,4) if len({p['controller'] for p in v})==len({p['zone'] for p in v})==4]
    assert len(groups)==len(m['quotes'])
    for q,v in zip(m['quotes'],groups):
        pairs=tuple((p['cost'],p['outside']) for p in v)
        assert [p['id'] for p in v]==q['ids']
        assert q['gross']==sum(q['pay']) and q['resource']==sum(a+b for a,b in pairs)
        assert q['floor']==certify(pairs,m['audit'],m['bribe'],m['cartel'],tuple(q['pay']))
        stats['quote_rows']+=1

def check(x,p,r):
    stats['paths']+=1
    seed=x['seed_capital']-x['restricted']
    slots=1;tool=0;income=Counter();vals=Counter();free=seed
    for t,(m,line) in enumerate(zip(x['rounds'],r['rows'],strict=True)):
        stats['periods']+=1
        assert m['t']==t and line['collected']==income[t]
        free+=income[t]
        jobs=m['jobs'];offers={}
        lead=0 if p=='abstain' else min(len(jobs)*m['lead'],free)
        free-=lead
        for j in jobs[:lead//m['lead']]:
            if not j['funded'] or not j['rights']:continue
            assert 0<j['price']<j['outside_ceiling']<j['value']
            n=j['id'];costs=dict(fees=36,review=18,production=37+j['load']-30*tool,
                human=8,inference=12,support=6,maintenance=4+3*tool,onboarding=6,
                infrastructure=6,energy=3,capital=2*j['lag'])
            expense=sum(costs.values())
            elig=[q for q in m['quotes'] if q['gross']+expense<min(j['price'],j['value']-24)]
            if not elig:continue
            def order(q):
                if p=='first':return q['floor'],q['gross']
                if p=='resource':return q['resource'],q['gross']
                return q['gross'],q['resource']
            q=sorted(elig,key=order)[0];total=expense+q['gross']
            offers[n]=dict(id=n,providers=q['ids'],total=total,costs=dict(costs,wages=q['gross']),
                margin=j['price']-total,welfare=j['value']-expense-q['resource'])
        assert list(offers.values())==line['offers']
        limit=min(slots,m['reviews'])
        if p=='greedy':
            chosen=[];room=free
            for o in sorted(offers.values(),key=lambda x:-x['margin']):
                if room>=o['total']+18 and len(chosen)<limit:
                    room-=o['total']+18;chosen.append(o['id'])
            chosen.sort()
        else:
            states={(0,0):(0,0,())}
            for n,o in offers.items():
                for (spent,count),v in list(states.items()):
                    u=spent+o['total']+18
                    if u>free or count==limit:continue
                    z=(v[0]+o['margin'],v[1]+o['welfare'],v[2]+(-n,))
                    states[u,count+1]=max(states.get((u,count+1),(-1,)),z)
            chosen=[-i for i in max(states.values())[2]]
        assert line['award']==chosen
        paid=lead;earned=refund=0
        vals['security_net']-=63;vals['resource_surplus']-=63+lead
        for n in chosen:
            j=jobs[n];o=offers[n];paid+=o['total']
            vals['security_net']+=20;vals['resource_surplus']+=o['welfare']
            stats['orders']+=1
            if j['failed']:
                stats['refunded']+=1
                refund+=j['price'];paid+=18
                vals['resource_surplus']-=j['value']+18
            else:
                earned+=j['price'];income[t+j['lag']]+=j['price']
                vals['accepted']+=1
        assert (paid,earned,refund)==(line['expenses'],line['earned'],line['refund'])
        assert sum(jobs[n]['price'] for n in chosen)==earned+refund
        free-=paid-lead
        plans=[]
        if t<7 and p not in ['ordinary','abstain']:
            cap=max(0,free-seed)
            if p=='fixed90':cap=9*cap//10
            if not tool and cap>=95 and p!='commerce' and (p!='adaptive' or t<5 and vals['accepted']>1):
                plans.append('tool');tool=1;cap-=95
            if cap>=110 and slots<3 and p!='tool' and (p!='adaptive' or slots<min(len(offers),m['reviews'])):
                plans.append('slot');slots+=1
        assert line['invest']==plans
        investment=sum({'tool':95,'slot':110}[i] for i in plans)
        assert investment==line['outlay'] and investment<=max(0,free-seed)
        free-=investment
        assert line['free']==free>=0, (p,t,free,line['free'],line)
        vals.update(dict(cost=paid+investment,refund=refund,sales=earned,reinvested=investment))
        vals['resource_surplus']-=investment
    assert len(x['rounds'])==8
    vals.update(dict(received=sum(income[t] for t in range(8)),free=free,profit=vals['sales']-vals['cost']))
    vals['outstanding']=sum(v for t,v in income.items() if t>=8)
    assert free+vals['outstanding']+x['restricted']==x['seed_capital']+vals['profit']
    assert all(vals[k]==v for k,v in r.items() if k!='rows')

def audit(rows,s):
    assert len(rows)==56 and len({x['seed'] for x in rows})==56
    for x in rows:
        for m in x['rounds']:groups(m)
        for p,r in x['results'].items():check(x,p,r)
    for p,fields in s['test'].items():
        assert sum(x['results'][p]['profit'] for x in rows[:8])==s['development'][p]
        results=[x['results'][p] for x in rows[8:]]
        for k,v in fields.items():
            if k=='security_covered':a=sum(r['security_net']>=0 for r in results)
            elif k=='loss_paths':a=sum(r['profit']<0 for r in results)
            elif k=='worst_regret':a=max(max(y['profit'] for y in x['results'].values())-x['results'][p]['profit'] for x in rows[8:])
            else:a=sum(r[k] for r in results)
            assert a==v
        for e,totals in s['per_environment_profit'].items():
            assert totals[p]==sum(x['results'][p]['profit'] for x in rows[8:] if x['environment']==e)
    assert s['selected']==min(s['development'],key=lambda p:(-s['development'][p],p))

def main():
    for data,summary in [('paths','summary'),('sensitivity','sensitivity')]:
        block=gzip.decompress((root/(data+'.ndjson.gz')).read_bytes())
        doc=read(summary+'.json')
        assert sha256(block).hexdigest()==doc['paths_sha256']
        rows=[json.loads(s) for s in block.splitlines()]
        if data=='paths':
            audit(rows,doc);original={x['seed'] for x in rows}
        else:
            assert len(rows)==224 and not original.intersection(x['seed'] for x in rows)
            for delta,s in doc['cases'].items():
                subset=[x for x in rows if x['shift']==int(delta)]
                assert [x['seed'] for x in subset]==[x['seed'] for x in rows[:56]]
                audit(subset,s)
    out=json.dumps(dict(checks=stats,deviations=stats['distinct_quotes']*len(patterns),
        maximum_gain_hundredths_by_number_deviating=worst,
        minimum_honest_worker_surplus_hundredths=ir),indent=2,sort_keys=True)+'\n'
    print(out)
    if '--write' in sys.argv:(root/'checks.json').write_text(out)
    else:assert out==(root/'checks.json').read_text()
if __name__=='__main__':main()
