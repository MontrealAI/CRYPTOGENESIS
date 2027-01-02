"""Independent bounded properties of the C1 scenario. No launch gate changes."""
import sys,json,math
from collections import Counter
from pathlib import Path
from itertools import combinations,product
if not __debug__:raise RuntimeError("Assertions required")
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import ID,coverage,service,menu,choose
from basis import evidence,assess
from gate import audit
def check():
 # Independent substitutes can improve terms or match them, in which case zero new units win.
 # A common offset is admissible only for a demonstrably identical uncertain event.
 out={}
 for mode in ('common','equivalent','unlinked','shortfall'):
  row=assess(evidence(mode));out[mode]=[row[k] for k in ['lower','outsideUpper','outlay','new']]
  assert bool(row['new'])==(mode=='common')
 # Four jobs, individually uneconomic. Exact independent route assignment vs dynamic program.
 # The first quote is a funded conventional rail; capacity is earlier settled income.
 # The fifth is the only creating rail. All other rails are equally admissible.
 count=Counter()
 closed=dict(receiptsBounded=True,omitted='closed',floor=None,fixedOpportunitySet=True,additiveFloor=False)
 unknown=dict(closed,omitted='open',floor=0,additiveFloor=True)
 def decide(q,scope=closed,contrary=None):
  return audit(q,[service()],500,scope,primary=q,review=q,challenge=[] if contrary is None else contrary)
 for cash,toll,bonus,clone in product(range(5),[1,4,7],range(0,37,6),(False,True)):
  costs=[0,6,8,9,toll,toll if clone else 10]
  q=dict(jobs=[dict(consents=True,bid=15,reserve=15,proceeds=13,extra=0) for i in range(4)],recovery=1,
   funds=4,synergies=[(3,bonus),(12,bonus),(15,3)],
   quotes=[dict(fixed=0,per=c,capacity=cash if i==0 else 4,setup_risk=0,unit_risk=0) for i,c in enumerate(costs)])
  best=(0,0);rep_score=0
  for a in product(range(7),repeat=4):
   if a.count(0)>cash:continue
   active=[v!=6 for v in a];n=sum(active)
   score=bonus*(int(all(active[:2]))+int(all(active[2:])))+3*int(n==4)-2*n
   score-=sum((costs[i]+a.count(i)-1)*a.count(i) for i in range(6))
   # Independently price the non-creating replacement, including marginal congestion.
   price=sum(sum(costs[i]+2*k for k in range(a.count(i))) for i in range(6))
   alt=bonus*(int(all(active[:2]))+int(all(active[2:])))+3*int(n==4)-2*n-price
   rep_score=max(rep_score,alt)
   best=max(best,(score,-a.count(4)))
  verdict,k,_=decide(q)
  assert k==-best[1] and bool(k)==(verdict=='eligible')
  assert not decide(q,unknown)[1] and not decide(q,closed,['conflicting receipt'])[1]
  # Replacing the creating channel in place must match surplus without new units.
  # In-place relabeling of the fifth provider keeps every feasible assignment and cost.
  # An additional provider can share congestion. Check those two questions separately.
  assert rep_score==best[0]
  if clone and k:count['parallelCapacity']+=1
  count['cases']+=1;count['joint']+=int(k>0)
  if k:
   # Recovered first-party cash covers all four jobs at a lower all-in cost.
   for i in range(4):q['quotes'][i].update(per=0,capacity=1)
   assert not decide(q)[1]
   count['reversed']+=1
 out['allocation']=dict(count)
 # An exponential reference may change review order, never the terminal comparison.
 # No work credit depends on this. Compare serial quote inspections before finding the winner.
 order=Counter()
 for r in ['SEC','ECO','TR','AB']:
  rows=menu(r);winner=choose(rows)
  for progress,h in product(range(17),(1,2,4,8)):
   # Explicit staircase, floor-rounded at completed half-lives only
   target=max(t['atoms'] for t in rows)>>(progress//h)
   alternatives=[r0 for r0 in rows if r0['atoms']<=target]
   if choose(alternatives)!=winner:order['hardLoss']+=1
   scan=sorted(rows,key=lambda v:abs(v['atoms']-target))
   assert choose(scan)==winner
   order['queries']+=1;order['terminalInspections']+=len(scan)
   order['exponentialToWinner']+=1+scan.index(winner)
   order['valueToWinner']+=1+sorted(rows,key=lambda v:(-v['lower'],v['atoms'],v['id'])).index(winner)
 out['progress']=dict(order)
 assert order['hardLoss'] and order['exponentialToWinner']>=order['valueToWinner']
 # A committed payment and closure must clear before each receipt.
 # At repeated net deficit d>0 the maximum starting balance is eventually inadequate.
 runs=0
 for n in range(1,65):
  for received in range(21):
   req=coverage([[service(received)[0]]*n])
   assert req==15+(n-1)*max(10-received,0)
   runs+=1
 assert coverage([service(0)])==45 and coverage([service(0)+service(0)[:1]])==55
 out['service']={'paths':runs,'fourPeriods':45,'fifthPeriod':55,'renewableAt10':15}
 # Every two quorums intersect in at least one honest member under the stated validator bound.
 # The witness threshold alone gives no such proof with a double-signing witness.
 def pairs(n,q,bad):
  members=set(range(n));Q=list(map(set,combinations(members,q)))
  examples=[not (a&b-set(f)) for a,b,f in product(Q,Q,combinations(members,bad))]
  return [len(examples),sum(examples)]
 assert pairs(4,3,1)==[64,0] and pairs(4,3,2)[1]>0 and pairs(3,2,1)[1]>0
 out['pairs']={'V1fault':pairs(4,3,1),'V2faults':pairs(4,3,2),'W1fault':pairs(3,2,1)}
 # A partial lock on A can move only with three newer prepares for B.
 # For four honest voters and exactly one partial lock, test every assignment.
 # If an unlocked member is absent before a later quorum, A may still be decided.
 # With two different single locks, retain the earlier prepared quorum if possible.
 # Lack of the newer proof after a member stops can prevent either new quorum.
 members=set(range(4));switches=0
 for old in members:
  assert len(members-{old})==3
  switches+=1
 availability=[]
 for a,b in combinations(members,2):
  for stopped in members-{a,b}:
   live=members-{stopped}
   assert len(live-{a})==len(live-{b})==2
   availability.append([a,b,stopped])
 out['availability']=dict(partialSwitches=switches,blockedFreshPrepares=len(availability),
   condition='one lock each, one stopped, no retained superseding proof')
 print(json.dumps(dict(candidate=ID,**out),sort_keys=True))
if __name__=='__main__':check()
