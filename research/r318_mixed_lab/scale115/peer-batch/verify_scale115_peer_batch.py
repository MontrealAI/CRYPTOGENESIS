"""Detached exact multi-height round and sender-signature verification."""
import json,sys,base64,time
from pathlib import Path
from cryptogenesis import codec,crypto,ledger as L
from cryptogenesis.submission import transaction_id
from qualification.round_transcript import _Rules,DOMAIN
from qualification.distributed_peer import signed_message
from committee_large_native_frames import FramedLedger,unpack,authenticate,need,sha

def main(root,out):
 c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3');cli=crypto.OpenSSLCrypto(binary='openssl')
 base=FramedLedger(codec.loads((root/'genesis.json').read_bytes()),c);allids={};rows=[]
 for h in (1,2):
  dest=root/f'height-{h}';deadline=time.monotonic()+600
  while not (dest/'summary.json').is_file():
   need(time.monotonic()<deadline,'SECOND_HEIGHT_UNAVAILABLE');time.sleep(2)
  manifest=(dest/'seal-manifest.json').read_bytes()
  def fetch(i,n):return (dest/f'frame-{i:03}.bin').read_bytes()
  decoded=unpack(base,manifest,fetch);verified=authenticate(base,manifest,fetch);need(verified.height==h,'HEIGHT')
  block=decoded['native_block'];body=block['body'];rules=_Rules.from_certified_parent(base,[body]);components=[]
  def append(v,sigs,msg,label,policy=None):
   policy=policy or base.state['validators'][v]
   for alg,sig in sigs.items():components.append((alg,policy['keys'][alg],sig,msg,label))
  for tx in body['transactions']:
   b=tx['body'];key=transaction_id(tx);need(key not in allids,'DUPLICATE');allids[key]=h
   append(b['actor'],tx['signatures'],L.tx_message(b),'sender',base.state['accounts'][b['actor']]['policy'])
  append(decoded['proposal']['validator'],decoded['proposal']['signatures'],signed_message(rules,decoded['proposal']),'proposal')
  for row in decoded['timeouts']:
   for p in row:append(p['validator'],p['signatures'],signed_message(rules,p),'timeout')
  for phase in ('prevotes','precommits'):
   p=decoded[phase];msg=DOMAIN+codec.canonical(rules.body(p['round'],p['phase'],p['proposal']))
   for v,sigs in p['signatures'].items():append(v,sigs,msg,phase)
  for v,sigs in block['certificate'].items():append(v,sigs,base.finality_message(body),'application')
  counts={}
  for alg,key,sig,msg,label in components:
   need(cli.verify(alg,key,sig,msg),'AUTHENTIC_COMPONENT')
   a=bytearray(base64.b64decode(sig));a[-1]^=1
   need(not cli.verify(alg,key,base64.b64encode(a).decode(),msg),'ALTERED_COMPONENT')
   counts[label]=counts.get(label,0)+1
  summary=codec.loads((dest/'summary.json').read_bytes());peers=summary['peers']
  need(len(peers)==len({p['pid'] for p in peers})==77 and all(p['receipt_ids']==allids and p['tip']==verified.tip and p['state']==verified.state_commitment() and p['seal_manifest']==sha(manifest) for p in peers),'PEER_READBACK')
  balances={k:v['balance'] for k,v in verified.state['accounts'].items()}
  need(all(p['balances']==balances for p in peers) and sum(balances.values())==1000000000,'SUPPLY')
  rows.append(dict(height=h,round=decoded['precommits']['round'],transactions=len(body['transactions']),receipt_count=len(allids),authentic=len(components),altered_refused=len(components),component_counts=counts,frames=[p['bytes'] for p in codec.loads(manifest)['frames']],tip=verified.tip,state=verified.state_commitment()))
  print('VERIFIED HEIGHT',h,len(components),flush=True);base=verified
 need(len(allids)==12 and rows[0]['transactions']==9 and rows[1]['transactions']==3,'ALL_RECEIPTS')
 result=dict(scope='separate keyless native round replay and CLI OpenSSL verification of every sender and round/application component',rows=rows,authentic=sum(x['authentic'] for x in rows),altered_refused=sum(x['altered_refused'] for x in rows),receipt_ids=allids,final_balances=balances,total_supply=1000000000)
 out.write_bytes(codec.canonical(result));print(json.dumps(result),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
