"""Run original live selector and a narrow proposed byte-full bypass.
Actual signed fixture and actual native Store proposal validation; stub only
scheduler queue/clock/signing eligibility. No live process or consensus change."""
import sys,inspect,textwrap,json,tempfile
from pathlib import Path
from types import SimpleNamespace
from cryptogenesis import codec,crypto,ledger as L
from committee_large_native_frames import FramedStore,FramedLedger,derived_bounds,need,sha
from qualification import live_admission as LA

def run(root,out):
 c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
 gen=codec.loads((root/'genesis.json').read_bytes());base=FramedLedger(gen,c)
 intents=[]
 for p in sorted(root.glob('block-*.json')):
  block=codec.loads(p.read_bytes(),max_bytes=derived_bounds(base)['block']);intents.extend(block['body']['transactions'])
 original=textwrap.dedent(inspect.getsource(LA.LivePeer.choose_proposal))
 needle='transfers, size = [], 2'
 need(original.count(needle)==1,'select source')
 candidate=original.replace(needle,'transfers, size, byte_full = [], 2, False')
 needle='if size > MAX_NATIVE_BATCH_BYTES:\n                break'
 need(candidate.count(needle)==1,'bound source')
 candidate=candidate.replace(needle,'if size > MAX_NATIVE_BATCH_BYTES:\n                byte_full = True\n                break')
 needle='if len(transfers) < ledger.native_batch_limit and collecting:'
 need(candidate.count(needle)==1,'wait source')
 candidate=candidate.replace(needle,'if len(transfers) < ledger.native_batch_limit and collecting and not byte_full:')
 ns=dict(LA.LivePeer.choose_proposal.__globals__);exec(compile(candidate,'<isolated-byte-full-research>','exec'),ns)
 changed=ns['choose_proposal']; times=[];rows=[]
 with tempfile.TemporaryDirectory() as tmp:
  store=FramedStore(Path(tmp)/'store',gen,crypto=c)
  def select(fn,count,elapsed):
   accepted={}
   def add(body):
    store.ledger.validate_proposal(body);key=L.block_id(body);accepted[key]=body;return key
   s=SimpleNamespace(queue=SimpleNamespace(pending=lambda:list(intents[:count])),rules=SimpleNamespace(ledger=store.ledger,add=add,can_sign_proposal=lambda keys,k:k in accepted),store=store,keys={},started=100,proposals={})
   # Freeze scheduling-clock inputs; not a measured wall-time throughput.
   g=fn.__globals__;old=g['monotonic'];g['monotonic']=lambda:100+elapsed
   try:key=fn(s)
   finally:g['monotonic']=old
   return [] if key is None else [x['body']['actor'] for x in accepted[key]['transactions']]
  for count in (0,1,8,9,10,12):
   for ms in (0,500,999,1001):
    old=select(LA.LivePeer.choose_proposal,count,ms/1000);new=select(changed,count,ms/1000)
    need(old==new or (count>=10 and ms<1000 and old==[] and len(new)==9),'unexpected selection change')
    if count>=10 and ms<1000:need(not old and len(new)==9,'full wait')
    if count<=9 and ms<1000:need(old==new==[],'sparse wait')
    need(store.ledger.height==0,'no commit')
    rows.append(dict(pending=count,elapsed_ms=ms,original=old,candidate=new))
  store.close()
 result=dict(scope='actual stock LivePeer selection versus isolated narrow byte-full candidate; real transaction bytes and native Store proposal validation; simulated clock and signing eligibility, no protocol deployment',native_source_sha=sha(Path(LA.__file__).read_bytes()),source_sha=sha(original.encode()),candidate_sha=sha(candidate.encode()),cases=len(rows),changed=sum(r['original']!=r['candidate'] for r in rows),rows=rows)
 out.write_bytes(codec.canonical(result));out.with_suffix('.candidate.py').write_text(candidate);print(json.dumps({k:v for k,v in result.items() if k!='rows'}),flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
