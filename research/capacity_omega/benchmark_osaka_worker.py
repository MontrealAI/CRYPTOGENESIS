"""Isolated direct worker benchmark — intentionally NOT a ledger admission or full Ethereum transaction."""
from sovereign_compute import forks,evm
import hashlib,time,json,pathlib
from concurrent.futures import ThreadPoolExecutor
root=pathlib.Path(__file__).parent
chain=hashlib.sha256(b'SOVEREIGN CAPACITY OMEGA disposable worker benchmark chain').hexdigest()
tip=hashlib.sha256(b'SOVEREIGN CAPACITY OMEGA disposable worker benchmark tip').hexdigest()
origin=evm.native_address(1);target='1234567890abcdef1234567890abcdef12345678'
# Finite return path; saturation path consumes its supplied gas via JUMPDEST PUSH0 JUMP.
programs={'return-word':'602a60005260206000f3','gas-saturation':'5b5f56'}
def run(case,gas):
 code=programs[case];rows={origin:{'balance':1000000000,'nonce':0},target:{'balance':0,'nonce':1,'code':code,'storage':{}}};q={'actor':1,'chain':chain,'tip':tip,'height':1,'static':False,'message':{'to':target,'value':0,'gas':gas,'data':'','code':evm.code_commitment(code)}}
 t=time.perf_counter();s={'case':case,'message_gas':gas,'profile':forks.OSAKA,'scope':'direct isolated worker; no ledger admission; not full tx gas; old block environment'}
 try:
  result,reads=forks._exchange(forks.OSAKA,q,lambda a:rows.get(a));s.update(result=result,reads=len(reads),ms=round((time.perf_counter()-t)*1000))
 except Exception as e:s.update(error=type(e).__name__,message=str(e),ms=round((time.perf_counter()-t)*1000))
 print(json.dumps(s),flush=True);return s
# Run serial for conservative matched single worker measurement. Actual nested state/memory benchmark remains distinct.
results=[]
for c in programs:
 for g in [2_000_000,8_000_000,16_777_216]:
  results.append(run(c,g));(root/'osaka-worker-benchmark.json').write_text(json.dumps(results,indent=2)+'\n')
