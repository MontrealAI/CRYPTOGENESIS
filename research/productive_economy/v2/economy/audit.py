"""Independent accountant. No imports from either policy or protocol implementation."""
from pathlib import Path
from collections import Counter
import hashlib,json,gzip,sys,itertools,statistics
assert __debug__
R=Path(__file__).resolve().parent
stats=Counter()
def read(name,digest):
 data=gzip.decompress((R/name).read_bytes())
 assert hashlib.sha256(data).hexdigest()==digest
 for line in data.splitlines():yield json.loads(line)
def solve(opts,room,budget,time,fixed):
 # Dynamic programming independent of combinations. Keep a right in the signature until exhaustion.
 states={(0,0,0,frozenset()):(0,())}
 for v in opts:
  for (n,b,m,ids),(net,select) in list(states.items()):
   if n==room or b+v['hold']+fixed>budget or m+v['minutes']>time or v['right'] in ids:continue
   k=(n+1,b+v['hold'],m+v['minutes'],ids|{v['right']})
   states[k]=max(states.get(k,(-10**12,())),(net+v['score'],select+(-v['i'],)))
 value,index=max(states.values())
 return [-i for i in index] if value>fixed else []
def reconstruct(row,case):
 stats['trajectories']+=1
 cash=case['opening'];protected=case['prior'];costs=Counter();due=Counter()
 prices=Counter();buyer_savings=0
 paid=0;index=0;accepted=0;claims=set();initial_cost=0;slots=2
 channel=row.get('channel','outbound')
 inbound=channel!='outbound'
 policy=row['policy']
 mode=policy if policy in ('human','hybrid') else 'ordinary'
 # Combine base resource categories independently. Support, upkeep, compute and energy differ by route.
 intercept={'human':1090,'hybrid':1190,'ordinary':1180,'acquire':1070,'develop':1000}
 slope={'human':1212,'hybrid':626,'ordinary':125,'acquire':66,'develop':29}
 for t,(a,l) in enumerate(zip(case['terms'],row['ledger'],strict=True)):
  assert t==l['t'] and cash==l['opening']
  cash+=due.pop(t,0)
  k=a['fx']
  if mode!=l['mode']:
   assert mode=='ordinary' and l['mode'] in ('acquire','develop')
   mode=l['mode'];value={'acquire':1600,'develop':5400}[mode]
   assert cash-case['opening']>=value
   costs[mode]+=value;cash-=value
   stats['realized_earnings_investments']+=1
  if slots!=l['slots']:
   assert slots==2 and l['slots']==3 and cash-case['opening']>=1200
   slots=3;costs['expand']+=1200;cash-=1200
   stats['realized_earnings_investments']+=1
  if l['entered']:
   assert policy!='abstain'
   c=(20+300*int(t==0)) if inbound else 4*a['acquisition']
   costs['acquisition']+=c;cash-=c
  assert cash==l['cash_after_leads']
  room=min(slots,a['review_slots']);budget=cash-protected-k*240
  assert l['available']==budget and budget>=0
  opts=[]
  if l['entered'] and a['coverage'] and budget>=k*(120+20*room):
   for i,o in enumerate(a['offers']):
    gross=o['price']
    if not o['qualified'] or o['affiliate'] or gross>o['budget'] or gross>=o['value'] or gross>=o['alternative']:continue
    net=intercept[mode]+o['x']*slope[mode]+20*k+inbound*a['acquisition']
    opts.append(dict(right=o['right'],i=i,minutes={'human':8,'hybrid':4}.get(mode,0)*o['x'],
                      hold=net+1250,score=88*gross//100-120-net))
  assert opts==l['options'],(opts,l['options'],mode)
  if policy not in ('fifo','greedy'):
   assert solve(opts,room,budget,36,120*k)==l['chosen']
   stats['optimal_selections']+=1
  selection=[v for v in opts if v['i'] in l['chosen']]
  assert len(selection)==len(l['chosen'])<=room and sum(v['minutes'] for v in selection)<=36
  if selection:
   assert sum(v['hold'] for v in selection)+120*k<=budget
   costs['readiness']+=120*k;cash-=120*k
   stats['funded_terms']+=1
  for v in selection:
   i=v['i'];order=row['orders'][index];index+=1
   o=a['offers'][i];p=o['price']
   assert o['right'] not in claims and (t,i)==(order['t'],order['j'])
   claims.add(o['right']);prices['deposited']+=p
   unanswered=o['missing'] and not o['replacement']
   appeal=not unanswered and not o['defective'] and o['withheld'] and policy!='veto'
   if unanswered or (appeal and not o['decided']):to='protected'
   elif o['defective'] or (o['withheld'] and policy=='veto'):to='refunded'
   else:to='earned'
   assert sum(order[j] for j in ('earned','protected','refunded'))==p==order[to]
   prices[to]+=p
   if to=='earned':
    accepted+=1
    if o['lag']:due[t+o['lag']]+=p
    else:cash+=p
    buyer_savings+=min(o['value'],o['alternative'])-p
   expense=v['hold']-1250+300*o['retry']+350*o['missing']+600*appeal
   assert 0<expense==order['cost']<=v['hold']
   costs['orders']+=expense;cash-=expense
  assert l['closing']==cash and cash>=protected+240*k and l['receivable']==sum(due.values())
  stats['rounds']+=1
 assert prices['deposited']==prices['earned']+prices['protected']+prices['refunded']
 assert prices['earned']==row['earned']==row['collected']+row['receivable']
 assert prices['protected']==row['locked'] and prices['refunded']==row['refund']
 assert sum(costs.values())==row['expense']==sum(row['costs'].values())
 assert row['closing']==cash==case['opening']+row['collected']-row['expense']
 assert cash-case['opening']+sum(due.values())==row['profit']
 assert row['starts']==len(row['orders'])==index and row['accepted']==accepted
 assert row['investment']==sum(costs[j] for j in ('expand','acquire','develop'))
 assert row['security']==costs['readiness']+sum(case['terms'][a['t']]['fx']*20 for a in row['orders'])
 stats['funded_orders']+=index
 if channel=='screen' and policy=='ordinary' and case['id'].startswith('screentest/'):
  stats['fresh_screened_buyer_gross_savings_on_paid_deliveries']+=buyer_savings
def check(data,src,runs):
 meta=json.loads((R/data).read_text())
 cases={x['id']:x for x in read(src,meta['cases_sha256'])}
 seen=set();total={}
 for x in read(runs,meta['runs_sha256']):
  p=x['policy'] if 'channel' not in x else x['channel']+'/'+x['policy']
  q=x['id'].split('/')[0];key=(q,p)
  assert (x['id'],p) not in seen;seen.add((x['id'],p))
  reconstruct(x,cases[x['id']])
  total.setdefault(key,[]).append(x)
 for (q,p),rows in total.items():
  y=meta[q][p]
  assert len(rows)==len([c for c in cases if c.startswith(q+'/')])==y['n']
  for k in ('profit','accepted','starts','expense','earned','locked','refund','security','investment','receivable','collected'):
   assert sum(z[k] for z in rows)==y[k]
  assert statistics.median(z['profit'] for z in rows)==y['median']
  assert sum(z['profit']<0 for z in rows)==y['losses']
 stage='fit' if 'fit' in meta else 'screenfit'
 assert min(meta[stage],key=lambda p:(-meta[stage][p]['profit'],p))==meta.get('fit_winner',meta.get('selected'))
 return {x['seed'] for x in cases.values()}
if __name__=='__main__':
 first=check('summary.json','cases.ndjson.gz','runs.ndjson.gz')
 second=check('preflight.json','fresh.ndjson.gz','screen.ndjson.gz')
 assert first.isdisjoint(second) and len(first)==len(second)==112
 stats['distinct_paths']=len(first|second)
 raw=json.dumps(dict(stats),sort_keys=True,indent=2)+'\n'
 if '--write' in sys.argv:(R/'audit.json').write_text(raw)
 else:assert raw==(R/'audit.json').read_text()
 print(raw)
