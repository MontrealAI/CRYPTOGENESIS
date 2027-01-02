"""Verify the bounded recent receipt cache through exact certified-height replay."""
from pathlib import Path
from contextlib import closing
import argparse,json
from cryptogenesis import ledger as L,wallet,sdk
from cryptogenesis.codec import digest
from qualification.unified_network import StandardCrypto
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
from sovereign_compute import native_sdk as N
p=argparse.ArgumentParser()
p.add_argument("directory",type=Path)
a=p.parse_args();r=a.directory
g=wallet.read_json(r/'genesis.json')
pin=wallet.read_json(r/'pin.json')
summary=wallet.read_json(r/'summary.json')
rows=wallet.read_json(r/'results.json')
by_height={x['height']:x for x in rows}
assert len(rows)==len(by_height)==36
def read(h):return wallet.read_json(r/'seals'/f'{h:08d}.json')
count=0
with closing(NativeHistory(g,pin['chain_id'],read,backend=StandardCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3'))) as hist:
 for height in range(1,pin['height']+1):
  seal=read(height); body=seal['native_block']['body']
  chain,_=hist.advance(height,L.block_id(body))
  assert chain.state_commitment()==body['state_root']
  assert sdk.native_supply(chain)['total']==summary['supply']
  if height in by_height:
   row=by_height[height];txid=row['txid']
   receipt=N.verify_record_proof(N.record_proof(chain,'receipts',txid),chain.state_commitment(),'receipts',txid)
   assert digest('contract-test-receipt',receipt)==row['receipt_sha']
   count+=1
 assert state_head(chain)==pin and count==36
 print(json.dumps({'height':pin['height'],'per_height_receipts':count,'terminal_root_match':True,'supply_match_every_height':True,'recent_receipt_count':len(chain.state['compute']['receipts']),'scope':'fresh isolated native TEST replay of exact signed H43; common implementation and administration'},sort_keys=True))
