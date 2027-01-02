import pathlib,sys,time,hashlib,json,importlib.metadata
import py_lean_pq as p
out=pathlib.Path(sys.argv[1]); h=lambda x:hashlib.sha256(x).hexdigest(); now=time.perf_counter
m=hashlib.shake_256(b'SOVEREIGN-OMEGA/EXPERIMENT/LEANVM-ONLY/v1').digest(40); bad=bytes([m[0]^1])+m[1:]
start=now(); k=p.XmssSecretKey.from_seed_pruned(bytes([1])*32,5); s=p.SphincsSecretKey.from_seed(bytes([2])*32); ks=time.perf_counter()-start
start=now(); x=k.sign(m,7); y=s.sign(m); st=now()-start; a,b=k.public_key,s.public_key
assert len(x)==2264 and len(y)==6772 and len(a)==len(b)==len(m)==40 and int.from_bytes(x[:4],'big')==7
start=now(); p.xmss_verify(a,m,x); p.sphincs_verify(b,m,y); raw=now()-start
start=now(); leaf=p.aggregate(xmss=[(a,m,x)],sphincs=[(b,m,y)],log_inv_rate=1); proof=leaf.to_bytes(); pt=now()-start
start=now(); p.Aggregate.from_bytes(proof,xmss_claims=[(a,m)],sphincs_claims=[(b,m)]); vt=now()-start
checks={}
def refuse(label,call):
 try: call()
 except (p.LeanPqError,ValueError) as e: checks[label]=type(e).__name__
 else: raise AssertionError('accepted '+label)
refuse('raw-xmss-wrong-message',lambda:p.xmss_verify(a,bad,x)); refuse('raw-sphincs-wrong-message',lambda:p.sphincs_verify(b,bad,y)); refuse('aggregate-wrong-message',lambda:p.Aggregate.from_bytes(proof,xmss_claims=[(a,bad)],sphincs_claims=[(b,m)])); refuse('aggregate-missing-family',lambda:p.Aggregate.from_bytes(proof,xmss_claims=[(a,m)])); refuse('aggregate-extra-claim',lambda:p.Aggregate.from_bytes(proof,xmss_claims=[(a,m),(a,bad)],sphincs_claims=[(b,m)])); i=len(proof)//2; corrupted=proof[:i]+bytes([proof[i]^1])+proof[i+1:]; refuse('aggregate-bitflip',lambda:p.Aggregate.from_bytes(corrupted,xmss_claims=[(a,m)],sphincs_claims=[(b,m)])); refuse('aggregate-truncated',lambda:p.Aggregate.from_bytes(proof[:-1],xmss_claims=[(a,m)],sphincs_claims=[(b,m)])); refuse('aggregate-raw-invalid',lambda:p.aggregate(xmss=[(a,bad,x)],sphincs=[(b,m,y)],log_inv_rate=1))
for name,data in {'leaf.proof':proof,'xmss.pk':a,'sphincs.pk':b,'xmss.sig':x,'sphincs.sig':y,'message.bin':m}.items(): (out/name).write_bytes(data)
rep={'scope':'experimental upstream leanXMSS+leanSPHINCS ONLY, deterministic public TEST seeds; not native SOV or FIPS205/ML-DSA proof','version':importlib.metadata.version('py-lean-pq'),'protocol_release':26,'proof_bytes':len(proof),'raw_signature_bytes':len(x)+len(y),'proof_sha256':h(proof),'claims_sha256':h(a+m+b+m),'keygen_s':ks,'sign_s':st,'raw_verify_s':raw,'prove_s':pt,'proof_verify_s':vt,'negative_controls':checks}; (out/'report.json').write_text(json.dumps(rep,indent=2)); print(json.dumps(rep,indent=2))
