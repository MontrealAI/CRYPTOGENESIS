"""Run alongside the two unzipped, hash-checked editions. No edits to either source."""
from pathlib import Path
import hashlib,sys,json,shutil,subprocess,tempfile
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
base,century,target=map(lambda p:Path(p).resolve(),sys.argv[1:])
here=Path(__file__).resolve().parent
def replace(s,k,v):
 if s.count(k)!=1:raise ValueError(k)
 return s.replace(k,v)
def write(f,s):f.write_text(s,encoding='utf-8')
for path,hashval in json.loads((here/'pins.json').read_text()).items():
 d,k=path.split('/',1)
 if H((base if d=='kit' else century)/k)!=hashval:raise ValueError('Source mismatch '+path)
with tempfile.TemporaryDirectory() as name:
 work=Path(name)
 (work/'century/games').mkdir(parents=True)
 shutil.copyfile(base/'research/century/games/policy.js',work/'century/games/policy.js')
 shutil.copyfile(here/'run.js',work/'run.js')
 # Apply only the two exact, audited replacements in the CENTURY measurement.
 s=(base/'research/century/model.js').read_text()
 s=replace(s,'let cash=c.capital','let incompatible=false;\n let cash=c.capital')
 s=replace(s,'const verified=P.safe',"""const tooLarge=q>0&&27240*q+1+Math.min(q,9)+2*Math.max(0,Math.min(q-9,90))+3*Math.max(0,q-99)>2097152;
  if(tooLarge) incompatible=true;
  const allowed=c.probe===0 || (c.probe===1?!tooLarge:!incompatible);
  const verified=allowed&&P.safe""")
 write(work/'century/model.js',s)
 # Continue the same predicate on the newly recomputed committee, carrying the latch.
 s=(base/'research/horizon.js').read_text()
 s=replace(s,'const r=prefix.at(-1);','const r=prefix.at(-1);\n let failedEncoding=prefix.some(row=>row.q>=77);')
 s=replace(s,'const verified=P.safe',"""const oversized=q>=77;
  failedEncoding ||= oversized;
  const allowed=c.probe===0 || (c.probe===1?!oversized:!failedEncoding);
  const verified=allowed&&P.safe""")
 write(work/'horizon.js',s)
 subprocess.run(['node',str(work/'run.js'),str(base),str(century),str(target)],cwd=work,check=True)
