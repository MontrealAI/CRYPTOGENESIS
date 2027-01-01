"""Reproduce deterministic results from a fresh copy. Native observers are separate."""
from pathlib import Path
import sys,json,subprocess,hashlib,csv
from collections import Counter
D=Path(__file__).resolve().parent
def check(prev):
 assert __debug__
 for line in (D/'SHA256SUMS').read_text().splitlines():
    pin,file=line.split('  ',1)
    assert hashlib.sha256((D/file).read_bytes()).hexdigest()==pin,file
 original=list(csv.DictReader(open(prev/'register.csv')))
 rows=list(csv.DictReader(open(D/'register.csv')))
 assert len(original)==len(rows)==32
 for old,new in zip(original,rows):
    assert all(new[k]==v for k,v in old.items()) and new['Q03_same_criterion']==old['successor']
    assert new['Q03_scoped']==('PASS' if new['id']=='U01' else old['successor']) and new['formal']=='HOLD'
 for k in ['status','Q03_same_criterion','Q03_scoped']:print(k,dict(Counter(t[k] for t in rows)),flush=True)
 for s,w in [('audit','audit'),('contract','contracts'),('challenge','challenge')]:
    raw=subprocess.check_output([sys.executable,'-B',str(D/(s+'.py')),str(prev)])
    assert raw==(D/(w+'.json')).read_bytes(),w
    print(w,'matched',flush=True)
 subprocess.run([sys.executable,'-B',str(D/'check.py'),str(prev)],check=True)
 assert all(min(p['gaps'])>0 for p in json.loads((D/'print.json').read_bytes()).values())
 assert len(json.loads((D/'browser.json').read_bytes()))==4
if __name__=='__main__':check(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else D.parent/'successor')
