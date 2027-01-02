"""Reproducible, opt-in derivation from the exact merged C1 archive. No installed files changed."""
from pathlib import Path
import hashlib,json,sys,zipfile
ROOT=Path(__file__).resolve().parent
C1='0a6697140fe7b98aae893323f7dea4bdc98753607d1187fb73640bdce9294cbe'
def demand(ok,n):
    if not ok:raise ValueError(n)
def sha(x):return hashlib.sha256(x).hexdigest()
def build(source,out):
    with zipfile.ZipFile(source) as z:
        m=z.read('MANIFEST.json')
        demand(sha(m)==C1,'different C1')
        files={p:z.read(p) for p in json.loads(m)}
        demand({p:sha(v) for p,v in files.items()}==json.loads(m),'C1 hash')
    def change(path,*pairs):
        s=files[path].decode()
        for old,new in pairs:
            demand(s.count(old)==1,'unexpected '+path+' '+old)
            s=s.replace(old,new)
        files[path]=s.encode()
    change('native/terms.py',("VS=['V1','V2','V3','V4']","VS=['V1','V2','V3','V4','V5','V6','V7']"),
        ('def terms(ref,mode=',"""def terms(ref,mode='common'):
    from capability import offer
    return quoted(ref,mode) | {'grant':offer(ref)}
def quoted(ref,mode="""),
        ('def delivery(ref):',"""def delivery(ref):
    from capability import material
    return delivered(ref) | {'recovery':material(ref)}
def delivered(ref):"""))
    change('engine.py',('quorum=[3,4]','quorum=[5,7]'),('[(VS,3)]','[(VS,5)]'),
        ("  super()._apply(s,item,h)", """  if a=='earn':
   from capability import validate
   d=b['payload']
   validate(terms(d['ref'])['grant'],d['recovery'],d['source'],d['prefix'])
  super()._apply(s,item,h)"""))
    change('run.py',('VS[:3] if height<16 else VS[1:]','VS[:5] if height<16 else VS[1:6]'),
        ('(VS[:2],b),(VS[2:],alt)','(VS[:3],b),(VS[3:],alt)'),('for v in VS[:3]','for v in VS[:5]'),
        ("['V1','V3','V4'] if other","['V1','V3','V4','V5','V6'] if other"),
        ("  step('reserve',terms('SEC'),BORDER);step('earn',delivery('SEC'),VERIFY)", """  step('reserve',terms('SEC'),BORDER)
  for field in ('program','licence','reference'):
   broken=delivery('SEC');del broken['recovery'][field]
   no('incomplete durable grant '+field,'earn',broken,VERIFY)
  step('earn',delivery('SEC'),VERIFY)"""),
        ("   ledger.commit(f);frames.append(f)", """   if height==3:
    from itertools import combinations
    # Counterfactual certificates over the SAME proposal, never separate histories.
    pool={r:stores[r].prepare(b,n) for r in VS}
    yes={r:stores[r].confirm(b,n,pool) for r in VS}
    pair=dict(view=n,prepare=pool,confirm=yes)
    final={r:stores[r].vote(b,pair)['signatures'] for r in VS}
    routes=0
    for lost in combinations(VS,3):
     keep=set(VS)-set(lost)
     def subset(group):
      pick=lambda m:{v:m[v] for v in sorted(group)}
      return dict(body=b,witnesses=w,certificate=pick(final),rounds=dict(view=n,prepare=pick(pool),confirm=pick(yes)))
     refuse('four survivors '+''.join(lost),lambda:ledger.fork().commit(subset(keep)))
     for recovered in lost:
      packet=subset(keep|{recovered})
      peer=ledger.fork()
      peer.commit(packet)
      assert peer.tip==L.block_id(b) and peer.state_commitment()==b['state_root']
      routes+=1
    assert routes==105
    print('C1-derived TEST: 35 four-voter stops and 105 same-proposal certificate subsets',flush=True)
   ledger.commit(f);frames.append(f)"""))
    change('observer.py',("voters=['V1','V2','V3'] if n<=15 else ['V2','V3','V4']",
        "voters=['V1','V2','V3','V4','V5'] if n<=15 else ['V2','V3','V4','V5','V6']"),
        ("[['V1','V2'],['V3','V4']]","[['V1','V2','V3'],['V4','V5','V6','V7']]"),
        ("trial['prepare'],['V1','V2','V3']","trial['prepare'],['V1','V2','V3','V4','V5']"),
        ("group=['V1','V3','V4']","group=['V1','V3','V4','V5','V6']"),
        ("    policies={","    check(prior['quorum']==[5,7] and set(g['validators'])=={'V'+str(i) for i in range(1,8)},'roster')\n    policies={"),
        ("                claim.update(earned=n,status='earned')","""                grant=plan['eligible'][ref]['grant']
                pack=d['recovery']
                check(grant==dict(holder='Buyer',issuer='Supplier',ref=ref,scope='use-copy-restore-maintain',
                     term='perpetual-paid-TEST',assignment='same-holder-only',material=hashlib.sha256(fmt(pack)).hexdigest()),'grant')
                check(pack==dict(reference=ref,licence='nonexclusive-offline-TEST-v1',
                     program=['prefix-sum','first-difference'],format=1),'recovery content')
                claim.update(earned=n,status='earned')"""))
    files['capability.py']=(ROOT/'capability.py').read_bytes()
    files['derivation.py']=(ROOT/'assemble.py').read_bytes()
    # Distinct candidate ID, deterministic inputs, unchanged inherited public C1.
    manifest=json.dumps({k:sha(v) for k,v in sorted(files.items())},indent=2).encode()+b'\n'
    files['MANIFEST.json']=manifest
    out.mkdir()
    for p,v in files.items():
        f=out/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(v)
    print('Derived TEST identity',sha(manifest),flush=True)
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
