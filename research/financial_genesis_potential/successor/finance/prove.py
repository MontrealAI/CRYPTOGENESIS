"""Fresh bounded comparisons using a different direct oracle. Each input is a fictional order."""
from pathlib import Path
from itertools import product
from collections import Counter
import json,random,sys,hashlib,copy,math
from gate import audit,coverage
assert __debug__
p=Path(__file__).resolve().parent
for line in (p/'FREEZE.sha256').read_text().splitlines():
 h,name=line.split('  ');assert hashlib.sha256((p/name).read_bytes()).hexdigest()==h
rand=random.Random(int((p/'seed.txt').read_text()));R=rand.randint
def draw():
 return dict(jobs=[dict(bid=100,reserve=R(65,110),proceeds=R(80,195),extra=R(0,9),consents=R(1,10)>1) for _ in range(4)],
  synergies=[(i,R(0,40)) for i in [3,12,15]],quotes=[dict(fixed=R(0,33),per=R(0,25),capacity=R(1,4),setup_risk=R(0,4),unit_risk=R(0,2)) for _ in range(6)],
  funds=R(1,4),recovery=1)
def direct(b,f):
 # Each job can be declined, assigned to a known supplier, or placed at a hypothetical missing facility.
 options=[[-1]+[i for i in range(7)] if j['consents'] and j['bid']>=j['reserve'] else [-1] for j in b['jobs']]
 best=(0,0,0);outside=[0]*3
 for x in product(*options):
  mask=sum(1<<i for i,v in enumerate(x) if v!=-1);n=len(x)-x.count(-1)
  counts=[x.count(j) for j in range(6)]
  if any(a>z['capacity'] for a,z in zip(counts,b['quotes'])):continue
  g=sum(j['proceeds'] for j,a in zip(b['jobs'],x) if a!=-1)
  own=sum(j['reserve'] for j,a in zip(b['jobs'],x) if a!=-1)
  due=sum(j['bid'] for j,a in zip(b['jobs'],x) if a!=-1)
  extra=sum(j['extra'] for j,a in zip(b['jobs'],x) if a!=-1)
  for bits,benefit in b['synergies']:
   if bits&mask==bits:g+=benefit
  low=high=0
  for c,z in zip(counts,b['quotes']):
   if c:
    low+=z['fixed']+sum(z['per']+2*i for i in range(c))
    high+=z['setup_risk']+z['unit_risk']*c
  high+=low
  if not x.count(6) and n<=b['funds'] and due+high<=min(g,f-45):best=max(best,(g-own-high,-x.count(4),-mask))
  if not x.count(4):
   for a in range(3):
    if a==0 and (n>b['funds'] or x.count(6)):continue
    charge=low+(30*x.count(6) if a==2 else 0)
    if g+extra>=due+charge:outside[a]=max(outside[a],g+extra-own-charge)
 return [(0 if best[0]<=u else -best[1],best[0]-u) for u in outside]
paths=[[(3,7,q,5,5)]*4 for q in [0,14]]
def decide(b,f,floor=None,**kw):
 scope=dict(fixedOpportunitySet=True,receiptsBounded=True,omitted='closed' if floor is None else 'open',floor=floor,additiveFloor=True)
 return audit(b,paths,f,kw.pop('scope',scope),primary=kw.pop('primary',b),review=kw.pop('review',b),challenge=kw.pop('challenge',[]),**kw)
def crisis():
 # Cash can never be negative, even when each period ends prematurely.
 def ok(path,x):
  for old,c,r,u,v in path:
   x-=old+c
   if x<u:return False
   x+=r
   if x<v:return False
  return True
 checks=0;worst=0
 for seq in product(range(3),repeat=8):
  d,c,a,b,e,f,g,h=seq;path=[(0,d,c,a,b),(0,e,f,g,h)]
  got=coverage([path])
  assert got==next(y for y in range(7) if ok(path,y))
  checks+=1
 for seq in product([(3,7,14,5,5),(3,7,0,5,5),(3,11,0,8,7),(3,8,3,12,6)],repeat=6):
  val=coverage([seq]);assert not ok(seq,val-1) and ok(seq,val)
  worst=max(worst,val)
 assert coverage(paths)==45
 return dict(exhaustive=checks,six_period=4**6,worst=worst,protectedMinimum=45)
def study():
 count=Counter();rows=[];examples={}
 for i in range(384):
  b=draw();f=R(140,620);baseline=direct(b,f)
  series=[]
  for j,a in enumerate([None,0,30]):
   x=decide(b,f,a)
   assert x[1:]==baseline[j],(i,x,baseline[j])
   assert decide(b,f,a,progress=0)==x==decide(b,f,a,progress=10**12)
   series.append(x)
   count[['closed','zero','floor30'][j]]+=int(x[1]>0)
  assert series[1][1]==0
  if series[2][1]:assert series[0][1]==series[2][1]
  if series[0][1]>0:examples.setdefault('possible',dict(i=i,book=b,available=f,outcomes=series))
  if series[2][1]>0:examples.setdefault('floor',dict(i=i,book=b,available=f,outcomes=series))
  # Replace the J route by a noncreating equivalent under unchanged constraints. No additional slots.
  clone=copy.deepcopy(b)
  from gate import costs
  clone['quotes'].insert(4,dict(fixed=0,per=0,capacity=0,setup_risk=0,unit_risk=0))
  initial=costs(4,b['quotes'],None)
  moved=costs(4,clone['quotes'],None)
  assert all(k==0 for (t,k) in moved)
  for n in range(5):
   original=[v for (t,k),v in initial.items() if t==n]
   assert moved[n,0]==(min(a for a,beta in original),min(beta for a,beta in original))
  # Separate control with missing route.
  clone=copy.deepcopy(b)
  clone['quotes'][4]=dict(fixed=0,per=0,capacity=0,setup_risk=0,unit_risk=0)
  assert decide(clone,f)[1]==0
  assert decide(b,f,challenge=['unanswered'])[:2]==('review',0) and decide(b,f,review=clone)[1]==0
  assert decide(b,f,prepaid=f-44)[:2]==('service',0)
  assert decide(b,f,scope=dict(fixedOpportunitySet=False,receiptsBounded=True,omitted='open',floor=30,additiveFloor=True))[1]==0
  drop=copy.deepcopy(b);drop['jobs'][0]['consents']=False
  assert decide(drop,f)[1:]==direct(drop,f)[0]
  rows.append([i,f,*[x[1] for x in series],*[x[2] for x in series]])
 return dict(counts=count,examples=examples,rows=rows,coverage=crisis())
res=study()
payload=json.dumps(res,sort_keys=True,ensure_ascii=False,indent=1)+'\n'
f=p/'challenge.json'
if '--record' in sys.argv:
 assert not f.exists();f.write_text(payload)
assert f.read_text()==payload
print('PASS 384 cases. Positive decisions',res['counts'],'coverage',res['coverage'])
