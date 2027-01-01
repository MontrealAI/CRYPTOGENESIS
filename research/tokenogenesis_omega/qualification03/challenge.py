"""Independent cash reconstruction. Only the test harness calls the candidate, for new histories."""
from pathlib import Path
import json,sys,hashlib,copy
from collections import Counter
D=Path(__file__).parent
sha=lambda b:hashlib.sha256(b).hexdigest()
pin='0a0efbe54be2f7fbfb4ec3c1dd3ff787e70a56725509afc4bad8b29a2585e786'
def vary(k,j,x,seed):
 x=copy.deepcopy(x)
 for t,p in enumerate(x['periods']):
    u=hashlib.sha256(bytes.fromhex(seed)+bytes([k,j,t])).digest()
    p['pool']=max(0,p['pool']+u[0]%19-9);p['direct']+=u[1]%16-5
    p['available']=p['available'] and bool(u[2]%13)
    p['benefit']+=u[3]%21-10;p['power']=1+u[4]%2
    p['energy']=max(0,p['energy']+u[5]%25-12)
    p['accept']=min(100,max(0,p['accept']+u[6]%21-10));p['lag']=1+u[7]%3
 return x
def verify(x,z,code,j):
 mode,m,tail,events,bad,cut=code.split('/')
 m,tail,bad,cut=map(int,(m,tail,bad,cut))
 term=set();pending=[];fee=cost=done=received=benefit=escrow=direct=capital=buyer=orders=bond=held=0
 builds=[]
 for t,(line,p) in enumerate(zip(z['log'],x['periods'],strict=True)):
    for due,g,n,h in pending:
        if due!=t:continue
        if h['disputed'] or not p['available'] or bad and t==4:held+=n;continue
        escrow-=h['price']*n;buyer-=(n-g)*h['price']
        received+=h['price']*g;done+=g;benefit+=g*(h['benefit']-h['price']-h['alternative'])
    direct+=12;n=line[1]
    if n:
        assert p['rights'] and p['separate'] and p['available'] and not p['disputed'] and p['benefit']>p['price']+p['alternative']
        assert 0<n<=min(10+10*sum(y<=t for y in builds),10+done//2,p['compute'],p['energy'],p['pool'])
        term.update(range(t,t+1+p['lag']))
        if mode in ('protected','bond'):bond=136*m
        orders+=n
        tender={'flat':15*n,'gross':m*(68*len(term)+orders)-fee}.get(mode,max(0,cost+m*(68*sum(y>=t for y in term)+n)+bond-fee))
        assert line[2]==tender
        fee+=tender;escrow+=n*p['price'];buyer+=n*p['price'];direct+=n*(12+p['direct'])
        pending.append((t+p['lag'],n*max(0,p['accept']-20*bad)//100,n,p))
    else:assert line[2]==0
    if line[5]:
        assert n and p['materials'] and p['staff']
        builds.append(t+p['lead']);capital+=p['capex']
    if t in term:
        a=4
        if p['available'] and events=='iid':
            a=sum(int(sha(hashlib.sha256((D/'design.md').read_bytes()).digest()+f'0/{j}/{t}/{i}'.encode())[:16],16)*12<2**64 for i in range(4))
        actual=(52+4*a+n)*(m if bad else p['power']);cost+=actual
        assert line[3]==actual,(code,j,t,line[3],actual,sorted(term),line[4])
    assert line[6:]==[done,24000-buyer,escrow,1800+received-direct-capital-fee,810+fee-cost,direct+cost+capital]
    if mode!='flat':assert fee-cost>=bond+68*m*sum(k>t for k in term)
    assert sum(line[7:])==26610 and min(line[7:])>=0 and line[9]>=160+12*(7-t)
 draw=tail*68*m*int(bool(term))
 blocked=bond-draw if bond else 0
 net=fee-cost-draw-blocked;owner=received-direct-capital-fee
 assert z==dict(attempts=orders,paid=done,held=held,escrow=escrow,owner=owner,negative_owners=int(owner<0),buyer_increment=benefit,installation=capital,
    intervals=len(term),fees=fee,security=cost,tail=draw,net=net,loss=max(0,-net),joint=owner+net,deposit=blocked,log=z['log'])
 if mode in ('bond','protected'):assert net>=0
def main(root):
 assert sha((D/'contract.py').read_bytes())==pin
 tapes=json.loads((root/'loop/results.json').read_bytes())['paths']
 primary=json.loads((D/'contracts.json').read_bytes())['cases']
 for code,s in primary.items():
    for i,(p,v) in enumerate(zip(tapes,s['records'],strict=True)):verify(p,v,code,i)
    for k,y in s['totals'].items():assert y==sum(v[k] for v in s['records'])
 from contract import run
 totals={};evidence=[]
 for mode in ['flat','gross','meter','protected','bond']:
    for shock in (0,1):
        code=mode+('/2/2/full/1/0' if shock else '/2/0/iid/0/0')
        summary=Counter()
        for k in range(16):
            for j,p in enumerate(tapes):
                case=vary(k%8,j,p,pin if k>=8 else 'c0cafe22641d69233ee8103ce0e4f6270760ab694caa9fa6435405dae786dc18')
                v=run(case,j,mode,tail=2*shock,events='full' if shock else 'iid',bad=shock)
                verify(case,v,code,j)
                summary.update({key:u for key,u in v.items() if key!='log'})
                summary['fresh_paid']+=int(k>=8)*v['paid'];summary['fresh_loss']+=int(k>=8)*v['loss']
                summary['deficits']+=int(v['loss']>0)
                evidence.append(sha(json.dumps(v,sort_keys=True).encode()))
        totals[code]=dict(summary)
 return dict(pin=pin,market_runs=len(evidence)+len(primary)*len(tapes),fresh=totals,fresh_digests=sha(''.join(evidence).encode()))
if __name__=='__main__':
 assert __debug__
 print(json.dumps(main(Path(sys.argv[1])),indent=1))
