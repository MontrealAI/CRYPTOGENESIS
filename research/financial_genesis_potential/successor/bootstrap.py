"""Recover the pinned review subset for CI. No original packets, wallets or key files."""
from pathlib import Path
import zipfile,json,hashlib,sys,shutil,argparse
from source_scope import historical_bytes,compare_current
assert __debug__
parser=argparse.ArgumentParser()
parser.add_argument('--tree',action='store_true')
parser.add_argument('--historical-revision')
args=parser.parse_args()
if args.historical_revision and not args.tree:parser.error('--historical-revision requires --tree')
here=Path(__file__).resolve().parent
base=here/'base'
pack=here.parent/'Potential-Review.zip'
assert hashlib.sha256(pack.read_bytes()).hexdigest()=='e8b64881aebc5c12edcd6abcdee68cea6c5cb5450cdca4ed4bd1c1ad7a0d24df'
with zipfile.ZipFile(pack) as z:
 paths={p:h for h,p in [row.split('  ',1) for row in z.read('SOURCE.sha256').decode().splitlines()]}
 for name,h in paths.items():
  if name.split('/')[0] not in ('protocol','main','economics','constitution','horizon'):continue
  out=base/name
  assert base in out.resolve().parents
  payload=z.read(name);assert hashlib.sha256(payload).hexdigest()==h
  out.parent.mkdir(parents=True,exist_ok=True)
  if not out.exists():out.write_bytes(payload)
  assert out.read_bytes()==payload
pins=json.loads((base/'main'/'pins.json').read_bytes())
assert pins['revision']=='4980c5ab5c2266a2675450f4debba27e22a5629b' and len(pins['blobs'])==19
for n,k in pins['blobs'].items():
 b=(base/'main'/n).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==k
 if args.tree:
  comparator=historical_bytes(here.parents[2],args.historical_revision,n) if args.historical_revision else (here.parents[2]/n).read_bytes()
  assert comparator==b,n
if args.historical_revision:
 compare_current(here.parents[2],pins['blobs'],args.historical_revision)
print('Pinned native source matched',len(pins['blobs']),'object identities. Comparator:',args.historical_revision or ('current checkout' if args.tree else 'verified archive only'))
