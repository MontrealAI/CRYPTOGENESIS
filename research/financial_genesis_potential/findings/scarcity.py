"""Post-hoc factorial check. Same books, separate shared financing scarcity from a cost advantage."""
import os,sys,json
from pathlib import Path
from dataclasses import replace
here=Path(__file__).resolve().parent
os.chdir(here)
from holdout import books,independent
from engine import plans,select
out={}
for i,p,protected,cases in books():
 for label in ('parity','native','private','dispersed'):
  for short in [False,True]:
   book=cases[label]
   if short:book=replace(book,funds=max(0,book.funds-2))
   if short and label=='native':assert book==cases['scarce']
   y=select(plans(book,'CDMHJ'))[0]
   z=select(plans(book,'CDMHF'))[0]
   assert independent(book,(0,1,2,3,5))[0]==z.rank()
   assert independent(book,(0,1,2,3,4))[0]==y.rank()
   row=out.setdefault(label+('-tight' if short else '-base'),dict(wins=0,ties=0,losses=0,issues=0,gain=0))
   row['wins' if y.lower>z.lower else 'ties' if y.lower==z.lower else 'losses']+=1
   row['issues']+=int(y.k>0)
   row['gain']+=y.lower-z.lower
assert out['native-tight']['wins']==185 and out['parity-tight']['issues']==0
payload=json.dumps(out,indent=2)+'\n'
if '--write' in sys.argv:Path('scarcity.json').write_text(payload)
assert Path('scarcity.json').read_text()==payload
print(payload)
