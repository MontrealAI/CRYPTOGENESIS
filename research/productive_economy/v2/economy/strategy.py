"""Isolated incentive checks, independent of cash simulations or executable account rules."""
from itertools import product,combinations
from fractions import Fraction as F
from pathlib import Path
import json,sys
assert __debug__
R=Path(__file__).resolve().parent
def procurement():
 # One unit, three suppliers, bid units. Canonical tie by index. All are already qualified.
 bids=range(1,7); profiles=list(product(bids,repeat=3)); 
 profiles_count={}
 for mechanism in ['first','second','posted']:
  count={};evidence={}
  def pay(cost,reports):
   feasible=[i for i in range(3) if reports[i]<=4 or mechanism!='posted']
   free=[0]*3
   if feasible:
    winner=(min(feasible) if mechanism=='posted' else min(feasible,key=lambda i:(reports[i],i)))
    price=(4 if mechanism=='posted' else (reports[winner] if mechanism=='first' else sorted(reports)[1]))
    free[winner]=price-cost[winner]
   return free
  for size in [1,2,3]:
   gain=0;cases=0;best=0
   for cost in profiles:
    honest=pay(cost,cost);profit=False
    for group in combinations(range(3),size):
     
     for r in product(bids,repeat=size):
      if all(r[i]==cost[j] for i,j in enumerate(group)):continue
      alternative=list(cost)
      for j,v in zip(group,r):alternative[j]=v
      u=pay(cost,alternative)
      delta=sum(u[j]-honest[j] for j in group)
      cases+=1
      if delta>0:profit=True
      if delta>best:
       best=delta;evidence[size]={'cost':cost,'reports':alternative,'group':group,'gain':delta}
    gain+=profit
   count[size]=dict(profitable_profiles=gain,total_profiles=len(profiles),deviations=cases,max_gain=best)
  profiles_count[mechanism]=dict(count=count,witness=evidence)
 return profiles_count
def deviation():
 # No deposit forfeiture. Explicit effort checks separate the producer and reviewer.
 outcomes={}
 for p in [95,70,30,0]:
  samples=[]
  for fake,skip in [(1,0),(0,1),(1,1)]:
   # All deterrence is via non-payment for an invalid or unverified performance.
   # Honest primary reviewer always reports fake work. An omitted review instead triggers an independent check with probability p.
   worker=(1200-850 if not fake else (12*(100-p) if skip else 0)-50)
   reviewer=(6*(100-p)-20 if skip else 600-380)
   coalition=(worker-350)*fake+(reviewer-220)*skip
   samples.append(dict(fake=fake,skip=skip,worker=worker,reviewer=reviewer,coalition_gain=coalition))
  outcomes[p]=samples
 assert [s['coalition_gain'] for s in outcomes[95]]==[-400,-210,-550]
 assert [s['coalition_gain'] for s in outcomes[30]]==[-400,180,620]
 return outcomes
def demand():
 levels=range(0,5001,100)
 # Posted p=2450, receipted valid outcome. Outside option utility normalized to zero.
 profits=dc=cartel=0
 for value,ceiling in product(levels,repeat=2):
  net=min(value,ceiling)-2450
  honest=max(0,net)
  profits+=int(any(v>honest for v in [net,0]))
  # Buyer tries to hold up one successful delivery. Old veto can refund the whole price.
  if net>0:dc+=1;cartel+=int(2450>0)
 return dict(cases=len(levels)**2,profitable_binary_lies=profits,
    positive_buyer_profiles=dc,veto_free_rides=cartel,
    veto_gain=2450,protected_with_no_time_value_gain=0,
    delay_gain_if_one_percent_float=0,
    note='Prepayment precludes recovering float. Unobserved delay preferences or side payments are outside the game.')
def repeat():
 rows=[]
 for periods in [1,3,10,40]:
  for delta in [50,90,99]:
   for observe in [10,50,95]:
    # Deviation gains 100 immediately. If observed once, no further rents of 29 on the remaining opportunities.
    loss=F(observe*29,100)*sum(F(delta,100)**i for i in range(1,periods))
    net=100-loss
    rows.append(dict(remaining_including_now=periods,discount=delta,detection=observe,gain_fraction=str(net),
                     deviation_profitable=net>0))
 return rows
def main():
 d=dict(unit='Distinct nonposting games. See README. No underwriting from these results.',
      suppliers=procurement(),effort=deviation(),buyer=demand(),repeated=repeat(),
      fake_plus_skip_min_detection_percent=min(p for p in range(101) if 18*(100-p)-70<570),
      skip_min_detection_percent=min(p for p in range(101) if 6*(100-p)-20<220))
 raw=json.dumps(d,sort_keys=True,indent=2)+'\n'
 if '--write' in sys.argv:(R/'strategy.json').write_text(raw)
 else:assert raw==(R/'strategy.json').read_text()
 print({k:[x['profitable_profiles'] for x in v['count'].values()] for k,v in d['suppliers'].items()})
 print(d['fake_plus_skip_min_detection_percent'],d['skip_min_detection_percent'])
if __name__=='__main__':main()
