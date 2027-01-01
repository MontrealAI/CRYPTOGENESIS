"""Voluntary eight-period TEST model. No live posting or change in earned rights."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).parent
S=hashlib.sha256((D/'design.md').read_bytes()).digest()
def paths(root):
 data=(root/'loop/results.json').read_bytes()
 assert hashlib.sha256(data).hexdigest()=='e2725e08d87ffb485f717f21faafe04fdf3ac18dc0fd258dc8b5a04a92e3f84e'
 return json.loads(data)['paths']
def calls(mode,j,t,seed=0):
 if mode=='full':return 4
 def miss(i):
    keys=[seed]+([] if mode=='shock' else [j] if mode=='long' else [j,t])+[i]
    return int.from_bytes(hashlib.sha256(S+'/'.join(map(str,keys)).encode()).digest()[:8],'big')*12<2**64
 return sum(miss(i) for i in range(4)) if mode=='iid' else 4*miss(0)
def run(x,j,mode='gross',m=2,tail=0,events='iid',bad=0,cut=0):
 assert mode in ('flat','gross','meter','protected','bond') and m in (2,4) and 0<=tail<=2
 a,b,s,e,end=1800,24000,810,0,-1
 spent=fees=paid=benefit=done=orders=capital=held=active=0
 queue=[];installed=[];log=[]
 bond=136*m if mode in ('bond','protected') else 0
 for t,r in enumerate(x['periods']):
    a-=12;spent+=12
    for due,n,g,unit,inc in queue:
        if due!=t:continue
        if not r['available'] or bad and t==4:held+=n;continue
        done+=g;benefit+=inc*g;a+=g*unit;b+=(n-g)*unit;e-=n*unit
    reachable=min(r['pool'],10+done//2)
    margin=r['benefit']-r['price']-r['alternative']
    direct=r['direct']+12;protected=160+12*(7-t)
    valid=r['available'] and margin>0 and r['rights'] and r['separate'] and t+r['lag']<8 and not r['disputed']
    limit=min(10+10*sum(t>=u for u in installed),reachable,r['energy'],r['compute'],b//r['price']) if valid else 0
    opts=[(0,0,0)]
    for n in range(1,limit+1):
        added=max(0,t+r['lag']-max(t-1,end))
        new=m*(68*added+n)+(bond if not orders else 0)
        free=s-810-m*68*max(0,end-t+1)-(bond if orders else 0)
        bill=new if mode=='gross' else max(0,new-max(0,free))
        if mode=='flat':
            bill=15*n
            if s+bill<70+m*(68*(max(end-t,r['lag'])+3)+n):continue
        good=n*max(0,r['accept']-cut)//100
        forecast=good*r['price']-n*direct-bill
        if mode=='bond' and not orders:forecast+=bond
        if forecast>0 and a>=protected+n*direct+bill:opts.append((forecast,n,bill))
    score,n,bill=max(opts)
    if n:
        end=max(end,t+r['lag']);a-=n*direct+bill;fees+=bill;s+=bill;spent+=n*direct
        orders+=n;e+=n*r['price'];b-=n*r['price']
        queue.append((t+r['lag'],n,n*max(0,r['accept']-20*bad)//100,r['price'],margin))
    cost=0
    if t<=end:
        active+=1
        price=52+4*calls(events,j,t) if r['available'] else 68
        cost=(m if bad else r['power'])*(price+n)
        s-=cost;paid+=cost;spent+=cost
    floor=70+136*m if mode=='flat' else 810+bond*int(orders>0)
    assert s>=floor+m*68*max(0,end-t)
    earned=max(0,a-1800)
    build=bool(n and min(r['materials'],r['staff']) and min(reachable,r['energy'],r['compute'])>10+10*len(installed) and
        t+r['lead']+r['lag']<8 and a-protected>=r['capex'] and 9*earned>=10*r['capex'])
    if build:installed.append(t+r['lead']);capital+=r['capex'];spent+=r['capex'];a-=r['capex']
    assert min(b,e,a-protected)>=0 and b+e+a+s+spent==26610
    log.append([t,n,bill,cost,end,int(build),done,b,e,a,s,spent])
 draw=tail*68*m*int(active>0)
 s-=draw;spent+=draw
 assert b+e+a+s+spent==26610 and s>=70
 reserve=(bond-draw) if bond and orders else 0
 if bond:assert s-reserve>=810
 return dict(attempts=orders,paid=done,held=held,escrow=e,owner=a-1800,negative_owners=int(a<1800),buyer_increment=benefit,
    installation=capital,intervals=active,fees=fees,security=paid,tail=draw,net=s-reserve-810,loss=max(0,810+reserve-s),joint=a+s-2610-reserve,deposit=reserve,log=log)
def calc(root):
 x=paths(root)
 info={}
 for mode in ['gross','meter','protected','flat','bond']:
    for params in [(2,0,'iid',0,0),(2,0,'full',0,0),(2,0,'full',1,0),(2,2,'full',1,0),(4,0,'full',1,0),(2,0,'full',1,20)]:
        rows=[run(p,j,mode,*params) for j,p in enumerate(x)]
        info['/'.join(map(str,[mode,*params]))]=dict(totals={k:sum(v[k] for v in rows) for k in rows[0] if k!='log'},records=rows)
 return dict(columns='t quantity tender service due build completed buyer escrow firm security cumulative_external'.split(),cases=info)
if __name__=='__main__':
 assert __debug__
 print(json.dumps(calc(Path(sys.argv[1])),separators=(',',':')))
