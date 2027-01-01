"""Reconstruct activation, pricing, assignment, impact and evidence totals without candidate imports."""
import sys,hashlib,json,math,csv
from pathlib import Path
D=Path(__file__).parent
get=lambda n:json.loads((D/(n+'.json')).read_bytes())
def check(prev):
 tape=(prev/'loop/results.json').read_bytes()
 assert hashlib.sha256(tape).hexdigest()=='e2725e08d87ffb485f717f21faafe04fdf3ac18dc0fd258dc8b5a04a92e3f84e'
 data=json.loads(tape)['paths'];a=get('audit');f=a['finance']
 digest=hashlib.sha256((D/'design.md').read_bytes()).digest()
 def period(j,t,p):
    return 4 if not p['available'] else sum(int(hashlib.sha256(digest+f'0/{j}/{t}/{i}'.encode()).hexdigest()[:16],16)*12<2**64 for i in range(4))
 def cost(case,share,lag,m,r,tail):
    out=[]
    for j,x in enumerate(data):
        old=x['results']['fraction90']['log']
        term=set().union(*(set(range(t,t+p['lag']+1)) for t,p in enumerate(x['periods']) if old[t][2]))
        need=70;spent=[];income=[];n=active=0
        for t,(p,b) in enumerate(zip(x['periods'],old)):
            on=int(t in term) if case=='term' else b[-1]
            income.append(0 if t<lag else old[t-lag][2]*15*share//100)
            cash=810+sum(income)-sum(spent)
            q=b[2];n+=q;active+=on
            holding=70+m*(68*(r+max(1,b[-2]-t+1))+q) if on else 70
            need=max(need,810+holding-cash)
            k=4 if case=='base' else period(j,t,p)
            bill=p['power']*(q+(52+4*k)*on)
            spent.append(bill)
            if (share,lag,m,r,tail)==(100,1,2,2,0):
                assert f[case]['rows'][j]['log'][t]==[t,on,q,income[-1],cash,holding,k*on,bill,cash-bill]
            if case=='base':assert cash-bill==b[8]
        amount=sum(spent)+68*tail*m;net=sum(income)-amount
        out.append([net,max(0,-net),int(net<0),amount,sum(income),active,n,max(0,need-810),need])
    return {k:(max if k=='minimum' else sum)(v) for k,v in zip('net loss negative expense cleared active orders extra minimum'.split(),zip(*out))}
 for k in ('base','option','term'):assert cost(k,100,1,2,2,0)==f[k]['totals']
 for k,v in f['stress'].items():assert cost('option',*map(int,k.split('/')))==v
 seed=json.loads((prev/'order/observed.json').read_bytes())['chain']
 def val(j,t):
    bs=hashlib.sha256(('%s/%d/%d'%(seed,j,t)).encode()).digest()[:6]
    return [b&15 if j%4==0 else 15 if j%4==3 else (b&3)+12*int(i//2==2*(j%4-1)) for i,b in enumerate(bs)]
 for name,start in [('older',0),('fresh',64)]:
    score=base=cap=wins=gain=0
    for j in range(start,start+64):
        for t in (0,2,4):
            x,y=val(j,t),val(j,t+1);delta=[b-c for b,c in zip(x,y)]
            base+=sum(x[::2]+y[1::2]);cap+=sum(y)+sum(sorted(delta)[3:])
            for u,v in zip(delta[::2],delta[1::2]):
                trade=u<=0<=v
                score+=v if trade else u
                wins+=int(not trade and v>u);gain=max(gain,0 if trade else v-u)
            score+=sum(y)
    assert [a[name][k] for k in ['utility','base','ceiling','wins2','max2']]==[score,base,cap,wins,gain]
 for size,n,common,actual,v,d in a['evidence']:
    count=100;bill=3600
    for i in range(n):bill+=3*count+2*math.ceil(count/size);count=20 if not i or common else 0
    assert bill==actual and v==d==count//2
 h=get('product-readback');p,q=h['histories']
 assert p['origin']!=q['origin'] and q['height']==q['unique_committed_ids']==56
 assert sum(row['amount'] for row in q['deliveries'])==9000
 z=q['totals'];assert z['settled']==9360 and z['reserved']==z['settled']+z['job_refunds']==9514 and q['terminal_escrow']==0
 u=h['screen']['sums'];assert u['collected']-u['expense']==190 and 190-u['starts']==-263 and u['earned']-u['expense']==78830
 r6=json.loads(((prev.parent if (prev.parent/'native.json').is_file() else Path('lab'))/'native.json').read_bytes())['r6']
 h=r6['receipt'];r=r6['repeat']
 assert h['height']==37 and sum(h['balances'].values())==700 and r['committed']==0
 assert {k:n-h['balances'][k] for k,n in r['required'].items() if n>h['balances'][k]}==r['deficits']=={'service-payer':26,'service-reviewer':10}
 print('RECONCILED   576 period entries, 48 stresses, 128 markets, 5 appeal schedules, distinct H42/H56 and 453 starts')
if __name__=='__main__':
 assert __debug__
 check(Path(sys.argv[1]))
