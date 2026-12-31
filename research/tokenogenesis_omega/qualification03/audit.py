"""Economic reconstruction. Every account and service window is isolated."""
import sys,math,json,hashlib,itertools
from collections import Counter
from pathlib import Path
from fractions import Fraction as Q
from contract import calls,paths,D
def longest(cash,old,price,recovery,units):
 if not all(type(k)==int and k>=0 for k in (cash,old,price,recovery,units)) or not price:raise ValueError
 return max(0,((cash-old)//price-units)//68-recovery)
def fixed(x,j,mode='iid',seed=0,share=100,lag=1,price=2,tail=2,used=0,only=False):
 s=810;cost=income=periods=n=0;need=70;last=-1;log=[];first=None
 rows=x['results']['fraction90']['log']
 for t,(p,r) in enumerate(zip(x['periods'],rows)):
    credit=rows[t-lag][9]*share//100 if t>=lag else 0
    s+=credit;income+=credit
    q=r[2];n+=q
    if q:last=max(last,t+p['lag'])
    on=int(t<=last) if only else r[-1]
    assert not q or on
    through=last if only else r[-2]
    minimum=70+price*(68*(tail+max(1,through-t+1))+q) if on else 70
    if minimum>s and first is None:first=t
    need=max(need,810+minimum-s)
    count=calls(mode,j,t,seed) if p['available'] else 4
    bill=(on*(52+4*count)+q)*p['power'];cost+=bill;periods+=on
    log.append([t,on,q,credit,s,minimum,count*on,bill,s-bill]);s-=bill
    if mode=='full' and not only and share==100 and lag==1:assert s==r[8]
    if first is None:assert s>=70+price*68*(tail+max(0,through-t))
 cost+=used*price*68
 assert used<=tail and s-used*price*68==810+income-cost
 return dict(net=income-cost,loss=max(0,cost-income),negative=int(cost>income),expense=cost,cleared=income,active=periods,orders=n,extra=max(0,need-810),minimum=need,first=first,log=log)
def money(x):
 def arm(**kw):
    rows=[fixed(p,i,**kw) for i,p in enumerate(x)]
    return dict(totals={k:(max if k=='minimum' else sum)(r[k] for r in rows) for k in rows[0] if k not in ('log','first')},rows=rows)
 result=dict(base=arm(mode='full'),option=arm(),term=arm(only=True))
 assert [result[k]['totals']['net'] for k in result]==[-1724,880,3036]
 result['stress']={'/'.join(map(str,[s,l,p,r,t])):arm(share=s,lag=l,price=p,tail=r,used=t)['totals'] for s,l,p,r in itertools.product([0,50,100],[1,3],[2,4],[2,5]) for t in [0,r]}
 result['trials']={}
 for m in ['iid','common','long','shock']:
    z=[arm(mode=m,seed=i)['totals']['net'] for i in range(256)]
    result['trials'][m]=[min(z),max(z),sum(v<0 for v in z)]
 distribution={0:1};weight=trials=0
 for p in x:
    for a,b in zip(p['periods'],p['results']['fraction90']['log']):
        if b[-1] and a['available']:
            for _ in range(4):
                d=Counter();weight+=a['power'];trials+=1
                for k,v in distribution.items():d[k]+=11*v;d[k+a['power']]+=v
                distribution=d
 assert sum(distribution.values())==12**trials
 result['independent_negative']=float(Q(sum(v for k,v in distribution.items() if (weight-k)*4<1724),12**trials))
 result['expected_net_by_standby']=[str(Q((5-k)*weight*11,12)-1724) for k in range(6)]
 result['columns']='period active attempts released opening reserved referrals spent closing'.split()
 return result
def exchanges(seed,start,strict):
 from economy import matrix
 z=Counter();seen=[]
 for j in range(start,start+64):
    v=matrix(seed,j)
    for t in (0,2,4):
        a,b=v[t:t+2];diff=[u-w for u,w in zip(a,b)]
        def choose(d):
            def exchange(k):return d[k]<0<d[k+1] if strict else d[k]<=0<=d[k+1] and d[k]!=d[k+1]
            return [a[i] if i%2==exchange(i-i%2) else b[i] for i in range(6)]
        before=choose(diff);base=a[::2]+b[1::2]
        z.update(base=sum(base),ceiling=sum(b)+sum(sorted(diff)[3:]),utility=sum(before))
        for k in (1,2):
            for team in itertools.combinations(range(6),k):
                best=0
                for reports in itertools.product((-1,0,1),repeat=k):
                    d=diff.copy()
                    for i,value in zip(team,reports):d[i]=value
                    after=choose(d);w=[after[i]-before[i] for i in team]
                    if sum(w)>0 and min(w)>=0:z['pareto']+=1
                    best=max(best,sum(w))
                if best>z[f'max{k}']:seen=[j,t,a,b,team,best]
                z[f'max{k}']=max(z[f'max{k}'],best)
                z[f'wins{k}']+=int(best>0);z[f'teams{k}']+=1
 assert not z['wins1'] and (strict or not z['pareto'])
 return dict(z,example=seen)
def reviews(batch,rounds,shared):
 pending=[];confirmed=refused=cost=0
 for j in range(1,601):
    for v in (0,1):
        values=[(53*j+2)%101,(17*j+35)%103,(29*j+7)%107]
        values[j%3]+=1-v
        pending.append((j,v,values))
 for i in range(rounds+1):
    waiting=[]
    cost+=3*len(pending)+(2*math.ceil(len(pending)/batch) if i else 0)
    for j,v,values in pending:
        if (j%12==0 if i==0 else j%60==0 and (i==1 or shared)):
            waiting.append((j,v,values));continue
        approved=all(0<=y<m and (y-h*j-b)%m==0 for y,h,b,m in zip(values,[53,17,29],[2,35,7],[101,103,107]))
        assert approved==v
        confirmed+=approved;refused+=not approved
    pending=waiting
 return [batch,rounds,shared,cost,600-confirmed,600-refused]
def risks():
 for n in (4,7,10,13,20,49):
    q=2*n//3+1
    for c in sorted({1,4,n}):
        big=n%c
        for hit in (0,1):
            for p in (Q(1,100),Q(1,10)):
                z=0
                for a,b in itertools.product(range(big+1),range(c-big+1)):
                    seats=(c-a-b)*(n//c)+big-a
                    if seats-hit*(n//c+int(a<big))<q:
                        z+=math.comb(big,a)*math.comb(c-big,b)*p**(a+b)*(1-p)**(c-a-b)
                yield [n,q,c,hit,float(p),float(z),1-float((1-z)**1000),min(1,float(1000*z)),1-float(((1-z)*Q(99999,100000))**1000)]
def main(root):
 sys.path.insert(0,str(root/'order'))
 seed=json.loads((root/'order/observed.json').read_bytes())['chain']
 return dict(finance=money(paths(root)),older=exchanges(seed,0,False),strict=exchanges(seed,0,True),fresh=exchanges(seed,64,False),
    evidence=[reviews(*a) for a in [(1,0,0),(1,1,0),(10,1,0),(10,2,0),(10,2,1)]],
    rewards=[[str(p),g,str(100-19*g*p),str(103-p*(8+19*g)),max(5,math.floor(103/p-19*g)+1) if p else None] for p in [Q(0),Q(1,10),Q(1,2),Q(1)] for g in (0,29)],
    risk=list(risks()),retention=[[y,k,(6*k+3)*12*y+16*3*y+8,1-(.972*(1-.1**k))**(12*y)] for y,k in itertools.product([1,5,10],[1,2,3])])
if __name__=='__main__':
 assert __debug__
 print(json.dumps(main(Path(sys.argv[1])),separators=(',',':')))
