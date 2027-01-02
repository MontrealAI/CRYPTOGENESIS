"""Matched logical trace; isolated 115-seat native TEST, direct certificates.
Two independent disposable origins: one instruction/block versus greedy bounded
native transfer grouping. Not peer-round latency or a production batching gate."""
import json,sys,time,tempfile
from pathlib import Path
from copy import deepcopy
from cryptogenesis import ledger as L,crypto,codec,wallet
from cryptogenesis.submission import transaction_id
from committee_large_native_frames import FramedLedger,FramedStore,derived_bounds,need,sha,PREFIX
N=12
def run(root,grouped):
 root.mkdir();c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
 names=tuple(f'validator-{i:03}' for i in range(1,116)); gov=tuple(f'governor-{i}' for i in range(1,5));actors=tuple(f'sender-{i:02}' for i in range(1,N+1))
 keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in (*names,*gov,*actors,'receiver')}
 def pol(n):return L.make_policy(keys[n].values())
 roster={n:pol(n) for n in names};accounts={a:{'balance':10000,'policy':pol(a)} for a in actors};accounts['receiver']={'balance':1000000000-N*10000,'policy':pol('receiver')}
 gen=L.make_genesis(accounts,roster,PREFIX+sha(codec.canonical(roster)),pq_only=True,native_rounds=True,sustained_rounds=True,validator_replacement=True,governors={g:pol(g) for g in gov},native_asset={'symbol':'TEST','decimals':0},validator_capacity=L.COMPONENT_TEST_PROFILE,native_batch={'max_transfers':64,'collect_ms':1000})
 (root/'genesis.json').write_bytes(codec.canonical(gen))
 base=FramedLedger(gen,c);need(base.quorum==77,'QUORUM')
 intents=[]
 for i,a in enumerate(actors):
  b=base.transaction('transfer',a,{'to':'receiver','amount':101+i})
  intents.append(L.envelope(b,wallet.sign_message(c,keys[a],L.tx_message(b))))
 caps=[]; cap=0
 for n in range(1,N+1):
  try:base.prepare_block(intents[:n])
  except ValueError as e:caps.append(dict(count=n,accepted=False,bytes=len(codec.canonical(intents[:n])),reason=str(e)))
  else:cap=n;caps.append(dict(count=n,accepted=True,bytes=len(codec.canonical(intents[:n]))))
 need(1<cap<N,'MEASURED_BOUND')
 # Distinct-sender native policy, tampered intent and atomic proposal refusal.
 negative=[]
 def refuse(fn,label):
  before=(base.height,base.tip,base.state_commitment())
  try:fn()
  except (ValueError,KeyError,TypeError) as e:negative.append(dict(case=label,reason=str(e)))
  else:raise ValueError('unexpected '+label)
  need((base.height,base.tip,base.state_commitment())==before,'REFUSAL_STATE')
 refuse(lambda:base.prepare_block([intents[0],intents[0]]),'same sender / duplicate in batch')
 bad=deepcopy(intents[1]);bad['body']['payload']['amount']+=1
 refuse(lambda:base.prepare_block([intents[0],bad]),'altered instruction in batch')
 groups=[intents[i:i+(cap if grouped else 1)] for i in range(0,N,cap if grouped else 1)]
 bounds=derived_bounds(base);rows=[]
 with tempfile.TemporaryDirectory(prefix='native-batch-private-',dir=root.parent) as temp:
  store=FramedStore(Path(temp)/'keyless',gen,crypto=c)
  begin=time.monotonic()
  for g in groups:
   start=time.monotonic();body=base.prepare_block(g);proof=base.finality_message(body)
   cert={n:wallet.sign_message(c,keys[n],proof) for n in names[:77]}
   block={'body':body,'certificate':cert}
   if not rows:
    bad=deepcopy(block);bad['certificate'].pop(names[0]);refuse(lambda:base.commit(bad),'subquorum certificate')
   receipt=base.commit(block);store.commit(block)
   need(base.tip==store.ledger.tip and base.state==store.ledger.state,'STORE_STATE')
   raw=codec.canonical(block,max_bytes=bounds['block']);(root/f'block-{base.height:03}.json').write_bytes(raw)
   rows.append(dict(height=base.height,transactions=len(g),transaction_ids=[transaction_id(x) for x in g],body_bytes=len(codec.canonical(body)),application_certificate_bytes=len(codec.canonical(cert,max_bytes=bounds['block'])),block_bytes=len(raw),elapsed_ms=round((time.monotonic()-start)*1000)))
   print(root.name,base.height,len(g),len(raw),flush=True)
  need(len({x for r in rows for x in r['transaction_ids']})==N,'UNIQUE_IDS')
  refuse(lambda:base.prepare_block([intents[0]]),'stale sender nonce after commitment')
  store.close();store=FramedStore(Path(temp)/'keyless',gen,crypto=c)
  seen={}
  for i in range(1,base.height+1):
   for tx in store.block(i)['body']['transactions']:
    th=transaction_id(tx);need(th not in seen,'DUPLICATE_RECOVERY');seen[th]=i
  need(set(seen)=={transaction_id(x) for x in intents} and store.ledger.tip==base.tip,'COLD_RECEIPTS')
  balances={a:r['balance'] for a,r in store.ledger.state['accounts'].items()}
  need(sum(balances.values())==1000000000,'SUPPLY')
  expected={a:10000-101-i for i,a in enumerate(actors)};expected['receiver']=1000000000-N*10000+sum(101+i for i in range(N))
  need(balances==expected,'EXPECTED_LOGICAL_BALANCES')
  report=dict(scope='fixed 115-seat disposable native TEST; direct native certificates and cold Store replay, not full round or throughput',origin=base.chain_id,mode='greedy-peak' if grouped else 'individual',roster=115,quorum=77,policy_max=64,native_byte_budget=L.MAX_NATIVE_BATCH_BYTES,measured_max=cap,caps=caps,rows=rows,balances=balances,tip=base.tip,state=base.state_commitment(),recovered=seen,negative=negative,block_bytes=sum(r['block_bytes'] for r in rows),application_components=2*77*len(rows),sender_components=2*N,elapsed_ms=round((time.monotonic()-begin)*1000))
  store.close()
 (root/'summary.json').write_bytes(codec.canonical(report));return report
def main(root):
 root.mkdir()
 a=run(root/'individual',False);b=run(root/'greedy',True)
 need(a['balances']==b['balances'] and a['measured_max']==b['measured_max'],'MATCHED_OUTCOMES')
 x=dict(scope='same logical distinct-sender values; separate signed origins; all arrivals available in peak grouping; not a waiting-time/network-rate benchmark',transactions=N,individual_blocks=len(a['rows']),grouped_blocks=len(b['rows']),individual_bytes=a['block_bytes'],grouped_bytes=b['block_bytes'],individual_components=a['application_components']+a['sender_components'],grouped_components=b['application_components']+b['sender_components'],native_max=a['measured_max'],native_byte_budget=a['native_byte_budget'],balances_equal=True)
 (root/'comparison.json').write_bytes(codec.canonical(x));print(json.dumps(x),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
