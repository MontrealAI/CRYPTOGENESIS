"""From the 120,000 audited months to a compact browser projection. No network."""
import base64,csv,gzip,json,os,hashlib,pathlib,sys,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
scenarios="fast earlier slow noASI interrupted abundant decline correlated loss empty".split()
fields="phase intelligence opportunity willing accepted onchain transactions blocks txCap collections opex capex net cum ttm annual chainNet alphaNet cash escrow securityUSD securityNeed owners n q gov verified compute kWh kg orbitW beneficiaryUSD energy plants edition agiNet disputed rights review knowledge budget".split()
def b64(v):return base64.b64encode(v).decode('ascii')
def packed(a):
 # reversible first difference and constant-run coding; nulls have no predecessor
 prev=0; p=[]
 for x in a:
  d=x-prev if x!=None else None
  prev=x or 0
  if p and p[-1][0]==d:p[-1][1]+=1
  else:p.append([d,1])
 return [x if n==1 else [x,n] for x,n in p]
def generate():
 matrix={}; labels={}
 for name in scenarios:
  with gzip.open('../research/data/'+name+'.csv.gz','rt') as f: rows=list(csv.DictReader(f))
  assert len(rows)==12000
  series={}
  for key in fields:
   a=[int(x[key]) if x[key] else None for x in rows]
   assert all(n is None or abs(n)<2**53 for n in a)
   series[key]=packed(a)
  for k in ['reason']:
   for x in rows:labels.setdefault(x[k],len(labels))
   series[k]=packed([labels[x[k]] for x in rows])
  series['events']={x['t']:x['event'] for x in rows if x['event']}
  matrix[name]=series
 print(labels)
 return gzip.compress(json.dumps([list(labels),matrix],separators=(',',':')).encode(),compresslevel=9,mtime=0)
def pack(data):
 s=Path('atlas.html.in').read_text()
 fonts=''
 for f in sorted(Path('fonts').glob('*.ttf')):
  name='Display' if 'Garamond' in f.name else 'Text'
  style='italic' if 'Italic' in f.name else 'normal'
  weight='700' if 'Bold' in f.name else '400'
  fonts+='@font-face{font-family:'+name+';font-weight:'+weight+';font-style:'+style+';font-display:swap;src:url(data:font/ttf;base64,'+b64(f.read_bytes())+') format("truetype")}\n'
 for n in ['eclipse','leaf','tide','harvest']:
  s=s.replace('@'+n+'@','data:image/webp;base64,'+b64(Path('plates/'+n+'.webp').read_bytes()))
 s=s.replace('@fonts@',fonts).replace('@js@',Path('atlas.js').read_text()).replace('@data@',b64(data))
 s=s.replace('@licences@','\n'.join(f.read_text() for f in sorted(Path('fonts').glob('*.txt'))).replace('--','—'))
 Path('../Millennium-Omega.html').write_text(s)
if __name__=='__main__':
 p=Path('/tmp/millennium-payload-gz')
 if '--preview' not in sys.argv or not p.exists():p.write_bytes(generate())
 pack(p.read_bytes())
