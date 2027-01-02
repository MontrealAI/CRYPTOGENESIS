"""Upstream leanPQ v0.28.0 only, distinct disposable keys and claims."""
from pathlib import Path
import json, hashlib, time, sys
import py_lean_pq as p
def sha(x):return hashlib.sha256(x).hexdigest()
def seed(n,i,f):return hashlib.sha256(f'SOVEREIGN-OMEGA/LEANVM-SCALING/{n}/{i}/{f}'.encode()).digest()
def trial(n):
 out=Path('scaling')/str(n);out.mkdir(parents=True,exist_ok=False)
 a=[];b=[];start=time.perf_counter()
 for i in range(n):
  m=hashlib.shake_256(b'SOVEREIGN-OMEGA/EXPERIMENT/SCALE/'+seed(n,i,'message')).digest(40)
  k=p.XmssSecretKey.from_seed_pruned(seed(n,i,'xmss'),5);s=p.SphincsSecretKey.from_seed(seed(n,i,'sphincs'))
  a.append((k.public_key,m,k.sign(m,7))); b.append((s.public_key,m,s.sign(m)))
 sign_s=time.perf_counter()-start
 start=time.perf_counter()
 for k,m,s in a:p.xmss_verify(k,m,s)
 for k,m,s in b:p.sphincs_verify(k,m,s)
 raw_verify_s=time.perf_counter()-start
 x=[(k,m) for k,m,_ in a]; y=[(k,m) for k,m,_ in b]
 start=time.perf_counter();proof=p.aggregate(xmss=a,sphincs=b,log_inv_rate=1).to_bytes();prove_s=time.perf_counter()-start
 start=time.perf_counter();p.Aggregate.from_bytes(proof,xmss_claims=x,sphincs_claims=y);proof_verify_s=time.perf_counter()-start
 try:p.Aggregate.from_bytes(proof,xmss_claims=x[:-1],sphincs_claims=y)
 except (p.LeanPqError,ValueError):negative='REFUSED'
 else:raise AssertionError('missing claim accepted')
 raw=sum(len(s) for _,_,s in a+b)
 (out/'proof.bin').write_bytes(proof)
 (out/'claims.json').write_text(json.dumps({'xmss':[[k.hex(),m.hex()] for k,m in x],'sphincs':[[k.hex(),m.hex()] for k,m in y]}))
 result={'pairs':n,'claims':2*n,'proof_bytes':len(proof),'raw_signature_bytes':raw,'ratio_proof_raw':len(proof)/raw,'keygen_and_sign_s':sign_s,'raw_verify_s':raw_verify_s,'prove_s':prove_s,'proof_verify_s':proof_verify_s,'missing_claim':negative,'proof_sha256':sha(proof),'scope':'upstream experimental leanXMSS + leanSPHINCS only; not native FIPS dual signatures'}
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result),flush=True)
for n in map(int,sys.argv[1:] or ('8','32','128')):trial(n)
