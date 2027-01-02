"""Recompute bounded research outputs. No external data, signers or network."""
from pathlib import Path
import itertools,collections,hashlib,csv,json,tempfile,subprocess,sys
if not __debug__:raise RuntimeError('assertions required')
root=Path(__file__).resolve().parent
def rows(name):
 with (root/name).open() as f:return list(csv.DictReader(f))
def check():
 with tempfile.TemporaryDirectory() as td:
  for m in ['boundary','settlement','economy','rights']:
   subprocess.run([sys.executable,'-IB',root/'models'/(m+'.py')],cwd=td,check=True)
  pins=json.loads((root/'models/expected.json').read_bytes())
  assert len(pins)==13
  for name,h in pins.items():
   assert hashlib.sha256((Path(td)/(name+'.csv')).read_bytes()).hexdigest()==h,name
 records=rows('dispositions.csv')
 assert collections.Counter(r['edition'] for r in records)=={'M01-22':1046,'NW01-05':370}
 for lang in ['EN','FR']:
  text=(root/('Missions-'+lang+'.md')).read_text()
  assert all(text.count('## %02d · '%i)==1 for i in range(1,23))
 triples=[''.join(t) for t in itertools.combinations('1234567',3)]
 matrix=rows('matrix.csv')
 assert [r['triple'] for r in matrix]==triples
 for r in matrix:
  assert r['return'] in ['V'+i for i in r['triple']] and r['owner_atoms']=='52200000000000000'
  assert (r['H3_due_atoms'],r['H4_due_atoms'])==('3000000001','0')
  assert r['physical'].startswith('HOLD') and r['lawful'].startswith('HOLD')
 for n,w in enumerate([0,15,25,31,34,35,35,35]):
  assert all(sum(bool(set(x)&set(t)) for t in triples)==w for x in itertools.combinations('1234567',n))
 print('13 recovered tables, 22 bilingual entries, 1,416 historical dispositions, 128 route sets. Field HOLD.')
if __name__=='__main__':check()
