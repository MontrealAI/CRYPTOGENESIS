"""Independent bounded comparator and worst-case regret arithmetic."""
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
import chronos_fast_transition as v2
p=Path(__file__).resolve().parent
q=json.loads((p/'fast-v3-policy-results.json').read_text())
rows=q['observations'];assert len(rows)==270
base={r['scenario']:r for r in rows if (r['policy'],r['reinvest_bps'],r['runway_months'])==('fixed',6500,0)}
v=v2.simulate(replace(v2.CASES[0],months=72))['rows'][-1]
assert v['cumulative']['qualified_net_cents']==base['core']['net_cents'] and v['cash_close']==base['core']['cash_close']
groups=defaultdict(list);policy=defaultdict(list)
for r in rows:groups[r['scenario']].append(r)
assert len(groups)==10 and set(len(x) for x in groups.values())=={27}
seen=set()
for scenario,group in groups.items():
 best=max(r['net_cents'] for r in group);worst=min(r['net_cents'] for r in group);span=best-worst
 for r in group:
  k=(r['policy'],r['reinvest_bps'],r['runway_months'])
  assert (scenario,k) not in seen;seen.add((scenario,k))
  assert r['cash_close']>=0 and r['net_cents']-r['reinvested_cents']==r['after_reinvestment_net_cents']
  if span:policy[k].append((scenario,Decimal(best-r['net_cents'])/Decimal(span)))
rank=[]
for k,v in policy.items():
 worst=max(v,key=lambda a:a[1]);mean=sum(a[1] for a in v)/len(v)
 rank.append({'policy':k[0],'reinvest_bps':k[1],'runway_months':k[2],'worst_normalized_regret':str(worst[1]),'worst_scenario':worst[0],'mean_normalized_regret':str(mean),'scenarios_in_regret':len(v)})
rank.sort(key=lambda r:(Decimal(r['worst_normalized_regret']),Decimal(r['mean_normalized_regret'])))
for s in q['summary']:
 k=(s['policy'],s['reinvest_bps'],s['runway_months']);z=[r for r in rows if (r['policy'],r['reinvest_bps'],r['runway_months'])==k]
 assert s['wins']==sum(r['net_cents']>base[r['scenario']]['net_cents'] for r in z)
 assert s['ties']==sum(r['net_cents']==base[r['scenario']]['net_cents'] for r in z)
 assert s['losses']==sum(r['net_cents']<base[r['scenario']]['net_cents'] for r in z)
print(json.dumps({'scope':'bounded modeled comparison, normalized regret within tested scenario ranges, not calibrated forecast or globally optimal strategy','comparisons':len(rows),'core_baseline_exact_v2_72months':True,'input_sha256':sha256((p/'fast-v3-policy-results.json').read_bytes()).hexdigest(),'ranked_policies':rank},indent=2))
