"""Sensitivity only. No additional policy training or change to the holdouts."""
from dispatch import *
import copy

def check():
 from json import loads
 # Rejection and identity checks at exact envelope boundaries.
 spec=dict(cash=540,held=150,liquid=100,power_floor=100,recovery=2,horizon=1,duty=120,variable=30,controls=True,assent=True)
 assert quote(**spec)['periods']==1
 for correction in [dict(cash=539),dict(held=151),dict(liquid=99),dict(power_floor=99),dict(recovery=3)]:
  assert quote(**(spec|correction))['periods']==0
 for correction in [dict(cash=True),dict(cash=-1),dict(power_floor=0),dict(liquid=101),dict(assent=False),dict(controls=False),dict(held=541)]:
  assert quote(**(spec|correction)) is None
 base=[json.loads(s) for s in gzip.decompress((ROOT/'fresh.ndjson.gz').read_bytes()).splitlines() if s.startswith(b'{"id":"screentest')]
 assert len(base)==96
 grid=[]
 for retention in [100,90,75,50,25,0]:
  for friction in (0,100,250,500):
   rows=[]
   for ex in base:
    case=copy.deepcopy(ex)
    rng=random.Random(case['seed']+':channel-dropout')
    for term in case['terms']:
     term['acquisition']+=friction
     for op in term['offers']:
      if rng.randrange(100)>=retention:op['qualified']=False
    rows.append(run(case,'ordinary','screen'))
   x=summarize(rows)
   if retention==100 and friction==0:assert x==loads((ROOT/'preflight.json').read_bytes())['screentest']['screen/ordinary']
   grid.append(dict(available_percent=retention,extra_acquisition_cents=friction,**x))
 cfg=dict(conditional_only=True,rows=grid,positive_cells=sum(x['profit']>0 for x in grid))
 raw=json.dumps(cfg,sort_keys=True,indent=2)+'\n'
 if '--write' in sys.argv:(ROOT/'stress.json').write_text(raw)
 else:assert raw==(ROOT/'stress.json').read_text()
 print('positive cells',cfg['positive_cells'])
 for q in grid:
  if q['extra_acquisition_cents']==0 or q['available_percent']==100:print(q['available_percent'],q['extra_acquisition_cents'],q['profit'],q['collected']-q['expense'])
if __name__=='__main__':check()
