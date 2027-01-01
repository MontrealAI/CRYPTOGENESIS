"""Paired finite service decision. Reads no accounts. All economic amounts are synthetic Canadian cents."""
from pathlib import Path
import hashlib,random,json,gzip,sys,itertools,statistics
from bound import quote
assert __debug__, 'run with assertions enabled'
ROOT=Path(__file__).resolve().parent
PIN='6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2'
assert hashlib.sha256((ROOT/'design.md').read_bytes()).hexdigest()=='b4dcb7f50a9752634dedeb60add82975f45291eaecc866c0ce26a91e014c5a97'
assert hashlib.sha256((ROOT/'bound.py').read_bytes()).hexdigest()=='19a8726eca4ae9031c2c7e16ee5b182cd3f0da3e69b3c8e748f1af69e00df74d'
ENV=['online','outage','scarce','liquidity','refusal','acceleration','combined','zero']
POL=['abstain','human','hybrid','ordinary','fifo','greedy','acquire','develop','expand','joint','adaptive','veto']
# Cash outlays on one full-service update. Work units are 1..3. Independent review charged separately.
MODES={
# operator minutes per unit, inference, compute per unit, energy per unit, upkeep, support per order
'human':(8,0,8,4,40,170),'hybrid':(4,120,20,6,60,130),
'ordinary':(0,0,115,10,140,160),'acquire':(0,0,60,6,95,95),'develop':(0,0,25,4,55,65)}
def cost(mode,x):
 m,i,c,e,u,s=MODES[mode]
 return dict(onboarding=100,operator=m*x*150,inference=i,compute=c*x,energy=e*x,maintenance=u,
             support=s,infrastructure=45,capital=50,research=50,verification=600,delivery=35)
def make(phase,env,q):
 seed=hashlib.sha256(f'{PIN}/{phase}/{env}/{q}'.encode()).hexdigest()
 rng=random.Random(seed); r=rng.randrange
 row={'id':f'{phase}/{env}/{q}','seed':seed,'opening':6800 if env in ('liquidity','combined') else 17000,
      'prior':1500,'terms':[]}
 for t in range(8):
  z=env=='combined'
  fx=2 if z or env=='liquidity' else 1
  pressure=env=='acceleration'
  scarce=env=='scarce'
  item=dict(review_slots=1 if scarce or z else 3,fx=fx,acquisition=210 if z else 65,
      coverage=not(z and r(4)==0),labour_limit=36,offers=[])
  for j in range(4):
   # Buyers know value and alternatives but no one sees the future outcome.
   x=r(1,4)
   posted=1550+450*x-(t*95 if pressure else 0)
   value=r(1500,5501) if env!='zero' else 0
   outside=r(100,901) if env=='online' else r(1200,5001)
   budget=r(1700,5401)
   oid=(t*4+j)
   if r(9)==0 and j:oid-=1
   item['offers'].append(dict(right=oid,x=x,price=posted,value=value,alternative=outside,budget=budget,
      repeat=(j in (0,1) and t>0),qualified=r(12)>0,affiliate=r(9)==0,
      defective=r(100)<(24 if z else 6),retry=r(100)<14,
      missing=r(100)<(27 if scarce or z else 7),replacement=r(100)<80,
      withheld=r(100)<(50 if env=='refusal' or z else 8),decided=r(100)<84,
      lag=3 if z or env=='liquidity' else r(0,2)))
  row['terms'].append(item)
 return row
def choose(policy,opts,slots,cap,lab,sec):
 # Enumerate each subset. Myopic score = conservative expected consideration less cost and expected exception premium.
 def valid(a):
  return (a and len(a)<=slots and len({v['right'] for v in a})==len(a)
          and sum(v['hold'] for v in a)+sec<=cap and sum(v['minutes'] for v in a)<=lab)
 if policy in ('fifo','greedy'):
  a=[]
  for v in (opts if policy=='fifo' else sorted(opts,key=lambda x:-x['score'])):
   if v['score']>0 and valid(a+[v]):a.append(v)
  return sorted(v['i'] for v in a) if sum(v['score'] for v in a)>sec else []
 best=(0,())
 for k in range(1,slots+1):
  for a in itertools.combinations(opts,k):
   if valid(a):
    u=sum(v['score'] for v in a)-sec
    key=(u,tuple(-v['i'] for v in a))
    if u>0 and key>best:best=key
 return [-i for i in best[1]]
def run(case,policy,channel="outbound"):
 screen=channel!="outbound"
 opening=case['opening']; prior=case['prior']
 cash=opening;due=[0]*12;costs={};orders=[];ledger=[]
 mode=policy if policy in ('human','hybrid') else 'ordinary'
 slots=2; n=0;protection=policy!='veto';previous=[]
 def pay(label,v):
  nonlocal cash
  costs[label]=costs.get(label,0)+v
  cash-=v
  assert cash>=prior
 for t,a in enumerate(case['terms']):
  start=cash
  cash+=due[t];due[t]=0
  fx=a['fx'];buffer=240*fx
  offer_count=sum(x['price']<min(x['value'],x['alternative']) and x['price']<=x['budget'] and x['qualified'] and not x['affiliate'] for x in a['offers'])
  target='ordinary';adds=0
  # Earned money is measured after real collection and all outlays. No use of an unsettled receivable.
  gains=max(0,min(cash-opening,cash-prior-buffer))
  if (not screen or channel=='screen' or (a['coverage'] and offer_count>1 and gains>=3500)) and policy in ('acquire','develop','expand','joint','adaptive') and t and t<=5:
   cap=policy in ('expand','joint') or policy=='adaptive' and len(previous)>=2 and sum(previous[-2:])>=6 and a['review_slots']>2
   tool=policy in ('acquire','develop','joint') or policy=='adaptive' and n>=3 and 250*(8-t)*min(2,sum(previous[-2:])//2)>1600
   if tool and mode=='ordinary':
    skin='develop' if policy=='develop' else 'acquire'
    investment=5400 if skin=='develop' else 1600
    if gains>=investment:
     pay(skin,investment);mode=skin;gains-=investment
   if cap and slots==2 and gains>=1200:
    pay('expand',1200);slots=3
  previous.append(offer_count)
  lead=a['acquisition']*4
  available=cash-prior-buffer
  if screen:
   lead=20+300*int(t==0)
   enter=policy!='abstain' and available>=lead
  else:enter=policy!='abstain' and a['coverage'] and available>=lead and (t==0 or n or previous[0]>0)
  if enter:pay('acquisition',lead)
  options=[]
  cover=quote(cash=cash,held=prior,liquid=100,power_floor=100//fx,recovery=2,horizon=1,
            duty=120,variable=20*min(slots,a['review_slots']),controls=a['coverage'],assent=bool(enter))
  if cover and cover['periods']==1:
   for j,x in enumerate(a['offers']):
    if x['price']>=min(x['value'],x['alternative']) or x['price']>x['budget'] or not x['qualified'] or x['affiliate']:continue
    base=sum(cost(mode,x['x']).values())+20*fx+(a['acquisition'] if screen else 0)
    options.append(dict(i=j,right=x['right'],minutes=MODES[mode][0]*x['x'],score=(88*x['price'])//100-base-120,
                        hold=base+300+350+600))
  spendable=cash-prior-buffer
  chosen=choose(policy,options,min(slots,a['review_slots']),spendable,a['labour_limit'],120*fx)
  line=dict(t=t,opening=start,cash_after_leads=cash,entered=bool(enter),mode=mode,slots=slots,
            available=spendable,options=options,chosen=chosen)
  if chosen:pay('readiness',120*fx)
  for j in chosen:
   x=a['offers'][j]
   p=x['price']
   c=cost(mode,x['x']);c.update(network=20*fx,retry=300*int(x['retry']),review_recovery=350*int(x['missing']))
   if screen:c['prospecting']=a['acquisition']
   accepted=returned=locked=0
   if x['missing'] and not x['replacement']:locked=p
   elif x['defective']:returned=p
   elif x['withheld']:
    if not protection:returned=p
    else:
     c['appeal']=600
     if x['decided']:accepted=p
     else:locked=p
   else:accepted=p
   if accepted:n+=1
   for k,v in c.items():pay(k,v)
   if x['lag']:due[t+x['lag']]+=accepted
   else:cash+=accepted
   orders.append(dict(t=t,j=j,earned=accepted,refunded=returned,protected=locked,cost=sum(c.values())))
  line.update(closing=cash,receivable=sum(due))
  ledger.append(line)
 total=sum(costs.values());earned=sum(r['earned'] for r in orders)
 return dict(id=case['id'],policy=policy,ledger=ledger,orders=orders,costs=costs,expense=total,profit=earned-total,
   collected=earned-sum(due),receivable=sum(due),closing=cash,earned=earned,accepted=n,starts=len(orders),
   locked=sum(r['protected'] for r in orders),refund=sum(r['refunded'] for r in orders),
   investment=sum(costs.get(k,0) for k in ('expand','acquire','develop')),security=costs.get('network',0)+costs.get('readiness',0))
def pack(name,data):
 raw=('\n'.join(json.dumps(x,sort_keys=True,separators=(',',':')) for x in data)+'\n').encode()
 if '--write' in sys.argv:(ROOT/name).write_bytes(gzip.compress(raw,6,mtime=0))
 else:assert raw==gzip.decompress((ROOT/name).read_bytes())
 return hashlib.sha256(raw).hexdigest()
def summarize(rows):
 vals=sorted(i['profit'] for i in rows)
 return dict(**{k:sum(i[k] for i in rows) for k in ('starts','accepted','earned','expense','profit','collected','receivable','locked','refund','investment','security')},
   gains=sum(v>0 for v in vals),losses=sum(v<0 for v in vals),n=len(vals),p10=vals[(len(vals)-1)//10],
   p90=vals[9*(len(vals)-1)//10],median=statistics.median(vals),worst=min(vals),best=max(vals))
def main():
 cases=[make(stage,e,i) for stage,count in [('fit',2),('test',12)] for e in ENV for i in range(count)]
 rows=[run(c,p) for c in cases for p in POL]
 d=dict(unit='conditional Canadian cents. Selection score sums independent paths. No pooled account.',environments=ENV,
  cases_sha256=pack('cases.ndjson.gz',cases),runs_sha256=pack('runs.ndjson.gz',rows))
 for k in ['fit','test']:
  d[k]={p:summarize([r for r in rows if r['policy']==p and r['id'].split('/')[0]==k]) for p in POL}
 chosen=min(POL,key=lambda p:(-d['fit'][p]['profit'],p));d['fit_winner']=chosen
 d['by_environment']={e:{p:summarize([r for r in rows if r['policy']==p and r['id'].startswith('test/'+e+'/')])['profit'] for p in POL} for e in ENV}
 d['worst_regret']={p:max(max(r['profit'] for r in rows if r['id']==c['id'])-next(r['profit'] for r in rows if r['id']==c['id'] and r['policy']==p) for c in cases if c['id'].startswith('test/')) for p in POL}
 raw=json.dumps(d,sort_keys=True,indent=2)+'\n'
 if '--write' in sys.argv:(ROOT/'summary.json').write_text(raw)
 else:assert raw==(ROOT/'summary.json').read_text()
 print('fit',chosen)
 for k,v in d['test'].items():print(k,v['profit'],v['accepted'],v['gains'],v['losses'],v['locked'],v['investment'])
if __name__=='__main__':main()
