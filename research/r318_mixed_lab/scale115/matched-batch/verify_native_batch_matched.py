"""Detached, keyless readback of every original signed instruction and native certificate."""
import sys,base64,json
from pathlib import Path
from cryptogenesis import codec,crypto,ledger as L
from cryptogenesis.submission import transaction_id
from committee_large_native_frames import FramedLedger,derived_bounds,need
def verify(root,c,cli):
 gen=codec.loads((root/'genesis.json').read_bytes());a=FramedLedger(gen,c)
 summary=codec.loads((root/'summary.json').read_bytes());bound=derived_bounds(a)['block'];seen={};original=altered=cli_count=bytes_=0
 def inspect(sigs,policy,msg,spot=False):
  nonlocal original,altered,cli_count
  need(set(sigs)==set(L.PQ_ONLY_ALGORITHMS),'dual family')
  for alg,sig in sigs.items():
   key=policy['keys'][alg];need(c.verify(alg,key,sig,msg),'authentic')
   b=bytearray(base64.b64decode(sig));b[-1]^=1;bad=base64.b64encode(b).decode()
   need(not c.verify(alg,key,bad,msg),'altered')
   original+=1;altered+=1
   if spot:
    need(cli.verify(alg,key,sig,msg) and not cli.verify(alg,key,bad,msg),'CLI differential')
    cli_count+=1
 for i,p in enumerate(sorted(root.glob('block-*.json')),1):
  raw=p.read_bytes();bytes_+=len(raw);block=codec.loads(raw,max_bytes=bound);need(codec.canonical(block,max_bytes=bound)==raw,'canonical')
  body=block['body'];need(body['height']==i,'height')
  for j,tx in enumerate(body['transactions']):
   b=tx['body'];tid=transaction_id(tx);need(tid not in seen,'duplicate')
   seen[tid]=i;inspect(tx['signatures'],a.state['accounts'][b['actor']]['policy'],L.tx_message(b),j==0)
  msg=a.finality_message(body)
  for j,(n,sigs) in enumerate(block['certificate'].items()):inspect(sigs,a.state['validators'][n],msg,j==0)
  a.commit(block)
 balances={n:r['balance'] for n,r in a.state['accounts'].items()}
 need(seen==summary['recovered'] and balances==summary['balances'] and bytes_==summary['block_bytes'] and a.tip==summary['tip'],'replay mismatch')
 need(original==summary['application_components']+summary['sender_components'],'component count')
 return dict(mode=summary['mode'],blocks=a.height,transactions=len(seen),authentic=original,altered_refused=altered,cli_authentic=cli_count,cli_altered_refused=cli_count,block_bytes=bytes_,balances=balances,tip=a.tip,receipt_count=len(seen))
def main(root,out):
 c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3');cli=crypto.OpenSSLCrypto(binary='openssl')
 a=verify(root/'individual',c,cli);b=verify(root/'greedy',c,cli);need(a['balances']==b['balances'],'logical balance')
 r=dict(scope='separate keyless replay of each block and every component; memory OpenSSL for all and CLI samples each block, no peer latency claim',individual=a,greedy=b,matched=True)
 out.write_bytes(codec.canonical(r));print(json.dumps(r),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
