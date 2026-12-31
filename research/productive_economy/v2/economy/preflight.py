"""Disjoint follow-up comparing buy-side screening and investment, no orders sent."""
from dispatch import *
assert hashlib.sha256((ROOT/'preflight.md').read_bytes()).hexdigest()=='b37fba1b654bcd73f5e74adc96de120b22ad4ba5ea4e42093664f4524c200499'
CAL=['screenfit','screentest']
def save(name,obj):
 raw=json.dumps(obj,sort_keys=True,indent=2)+'\n'
 if '--write' in sys.argv:(ROOT/name).write_text(raw)
 else:assert raw==(ROOT/name).read_text()
def replay():
 cases=[make(stage,e,i) for stage,count in zip(CAL,(2,12)) for e in ENV for i in range(count)]
 both={}
 for channel in ['outbound','screen','gated']:
  for p in POL:
   if channel=='gated' and p not in ['acquire','develop','expand','joint','adaptive']:continue
   both[channel+'/'+p]=[dict(run(c,p,channel),channel=channel) for c in cases]
 snap=dict(scope="conditional Canadian cents. No commercial relationship.",cases_sha256=pack('fresh.ndjson.gz',cases),
           runs_sha256=pack('screen.ndjson.gz',(r for rows in both.values() for r in rows)))
 for stage in CAL:
  snap[stage]={k:summarize([r for r in rows if r['id'].startswith(stage+'/')]) for k,rows in both.items()}
 sel=min(both,key=lambda p:(-snap[CAL[0]][p]['profit'],p))
 snap['selected']=sel
 snap['by_environment']={e:{k:sum(r['profit'] for r in rows if r['id'].startswith('screentest/'+e+'/')) for k,rows in both.items()} for e in ENV}
 test=list(zip(*(rs[16:] for rs in both.values())))
 snap['worst_regret']={k:max(max(r['profit'] for r in batch)-batch[i]['profit'] for batch in test) for i,k in enumerate(both)}
 snap['by_path_optimum_score']=sum(max(r['profit'] for r in batch) for batch in test)
 b=both['outbound/ordinary']; a=both['screen/ordinary']
 snap['screen_vs_outbound']={k:sum((s['profit']>o['profit'])-(s['profit']<o['profit'])==v for s,o in zip(a[16:],b[16:])) for k,v in [('better',1),('equal',0),('worse',-1)]}
 snap['premium_stress']={}
 for channel in ['outbound','screen']:
  for p in ['ordinary','human','hybrid','acquire','develop','expand','joint','adaptive','abstain']:
   rows=[]
   for case in cases[16:]:
    cx=json.loads(json.dumps(case))
    for term in cx['terms']:
     for op in term['offers']:op['price']+=500
    rows.append(run(cx,p,channel))
   snap['premium_stress'][channel+'/'+p]=summarize(rows)
 save('preflight.json',snap)
 print('fit',sel)
 for k,v in snap['screentest'].items():print(k,v['profit'],v['accepted'],v['gains'],v['losses'],v['investment'])
 print(snap['screen_vs_outbound'])
 print(snap['screentest'][sel])
def wages():
 # Government median wages are anchors, not loaded service prices. Cents, exact per line upward rounding.
 w={'period':'2024–25, Montréal Region. Job Bank. Role anchors only. No employer quote or measured labour time.',
    'support':[2100,3200,5385],'developer':[3000,4769,6730],
    'sources':['https://www.jobbank.gc.ca/marketreport/wages-occupation/3772/22446','https://www.jobbank.gc.ca/marketreport/wages-occupation/22548/22446?wbdisable=true'],
    'scope':'conditional cents. An ordinary archive update. Two work units. Each method meets the same standard by assumption. Standalone full term with 20-start cost allocation for reusable rights.','rows':[]}
 def ceil(x,d):return -(-x//d)
 for j,u in enumerate(['low','median','high']):
  for load in (125,150,180):
   for method in MODES:
    c=cost(method,2)
    c['operator']=ceil(w['support'][j]*load*MODES[method][0]*2,6000)
    c['verification']=ceil(w['developer'][j]*load*3,6000)
    c.update(lead=65,screen=20,rights={'acquire':80,'develop':270}.get(method,0),setup=15,readiness=120,network=20,
      retry_allowance=42,review_replacement_allowance=25,appeal_allowance=48)
    w['rows'].append(dict(tier=u,load_percent=load,method=method,cost=c,total=sum(c.values()),
       break_even_at_success={str(z):ceil(100*sum(c.values()),z) for z in (75,88,95,100)}))
 save('wages.json',w)
 print([(x['method'],x['total'],x['break_even_at_success']['88']) for x in w['rows'] if x['tier']=='median' and x['load_percent']==150])
if __name__=='__main__':replay();wages()
