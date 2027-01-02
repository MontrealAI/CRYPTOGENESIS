"""Prospective decision under incomplete offers. No retroactive alteration of rights.
Prices, amounts, coverage and portfolio values are integer test points, not SOV.
"""
from itertools import product
def need(b):
 if not b:raise ValueError('unestablished input or invalid units')
def nat(*xs):need(all(type(n) is int and n>=0 for n in xs))
def coverage(paths):
 """Finite protected service through funded exit, even if all subsequent fees vanish.
 Per step: first pay earned + operating claims, then collect settled cash. Protect
 additional immediate closure before and after receipt; don't double-count claims."""
 need(paths)
 ans=0
 for path in paths:
  need(path)
  net=0
  for owed,operate,collect,stop1,stop2 in path:
   nat(owed,operate,collect,stop1,stop2)
   net-=owed+operate
   ans=max(ans,stop1-net)
   net+=collect
   ans=max(ans,stop2-net)
 return ans
def possibilities(order):
 """Enumerate production sets once. A coalition bonus requires all named jobs."""
 jobs=order['jobs']
 for take in product([False,True],repeat=len(jobs)):
  group=[j for j,y in zip(jobs,take) if y]
  if any(not j['consents'] or j['bid']<j['reserve'] for j in group):continue
  m=sum(1<<i for i,y in enumerate(take) if y)
  gross=sum(j['proceeds'] for j in group)+sum(v for k,v in order['synergies'] if k&m==k)
  yield (m,len(group),gross,sum(j['reserve'] for j in group),sum(j['bid'] for j in group),sum(j['extra'] for j in group))
def costs(n,routes,unknown):
 """Dynamic program. Minimum complete worst and best charges at each normal/new count.
 Omitted suppliers, if permitted, have unrestricted capacity at an independently
 established per-slot lower bound. They can combine with every recorded route."""
 M={(0,0):(0,0)}
 for i,r in enumerate(routes):
  nxt={}
  for (slots,k),(cheap,dear) in M.items():
   for q in range(min(n-slots,r['capacity'])+1):
    fixed=r['fixed'] if q else 0
    low=fixed+q*(r['per']+q-1)
    high=low+(r['setup_risk']+q*r['unit_risk'] if q else 0)
    key=slots+q,k+q if i==4 else k
    l,h=nxt.get(key,(cheap+low,dear+high))
    nxt[key]=min(l,cheap+low),min(h,dear+high)
  M=nxt
 if unknown is not None:
  for (num,k),(low,_) in list(M.items()):
   if k:continue
   for extra in range(1,n-num+1):
    key=num+extra,0
    prev,worst=M.get(key,(low+extra*unknown,None))
    M[key]=(min(prev,low+extra*unknown),worst)
 return M
def audit(book,paths,float_available,scope,*,primary,review,challenge,progress=None,prepaid=0):
 # primary and review must be supplied by independent intakes in operation.
 # Equality establishes agreement only. No identity or truth inferred here.
 if not primary or primary!=book or review!=book or challenge!=[]:return 'review',0,0
 if set(scope)!={'receiptsBounded','omitted','floor','fixedOpportunitySet','additiveFloor'}:return 'scope',0,0
 if not (scope['fixedOpportunitySet'] is True and scope['receiptsBounded'] is True):return 'unknown',0,0
 if scope['omitted']=='closed':need(scope['floor'] is None);floor=None
 elif scope['omitted']=='open':
  if scope['additiveFloor'] is not True:return 'unknown',0,0
  floor=scope['floor'];nat(floor)
 else:return 'unknown',0,0
 nat(float_available,prepaid,book['funds'])
 need(len(book['quotes'])==6)
 for q in book['quotes']:nat(*(q[k] for k in ('fixed','per','capacity','setup_risk','unit_risk')))
 for j in book['jobs']:
  nat(j['bid'],j['reserve'],j['proceeds'],j['extra']);need(type(j['consents']) is bool)
 for k,v in book['synergies']:nat(k,v)
 if book['recovery']!=1 or type(book['recovery']) is not int:return 'restore',0,0
 free=float_available-prepaid-coverage(paths)
 if free<0:return 'service',0,0
 n=len(book['jobs'])
 real=costs(n,book['quotes'],None)
 bound=costs(n,book['quotes'],floor)
 best=(0,0,0);u=0
 for m,t,revenue,cost,pay,extra in possibilities(book):
  # Relax common liquidity for an unregistered substitute. This can only enlarge its upper bound.
  if (floor is not None or t<=book['funds']) and (t,0) in bound:
   lo=bound[t,0][0]
   if revenue+extra>=pay+lo:u=max(u,revenue+extra-cost-lo)
  if t>book['funds']:continue
  for k in range(t+1):
   if (t,k) not in real:continue
   high=real[t,k][1]
   if pay+high<=min(revenue,free):
    best=max(best,(revenue-cost-high,-k,-m))
 score,k,m=best
 if not k or score<=u:return 'outside-or-decline',0,score-u
 return 'eligible',-k,score-u
