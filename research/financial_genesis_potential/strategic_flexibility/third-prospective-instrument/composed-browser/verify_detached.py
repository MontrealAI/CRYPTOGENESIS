"""Separate keyless verification process for composed browser evidence."""
from pathlib import Path
from hashlib import sha256
import sys,json
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here/'source'))
from cryptogenesis import history,archive,sdk,submission,ledger
from cryptogenesis.codec import loads,canonical
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from sovereign_compute import capacity_v7_renewal as Y
p=Path(sys.argv[1]);read=lambda n:loads((p/n).read_bytes())
x=read('browser-result.json');profile=read('profile.json');b=read('checkpoint.json');settle=read('settlement.json');receipt=read('receipt.json');reg=read('registration.json');g=profile['genesis'];c=StandardCrypto()
stamp=b['statement']['issued_at'];l,anchor=history.verify_history(p/'archive.jsonl',profile['witness_policy'],profile['witness_pin'],b,at_unix=stamp,backend=c)
assert l.height==x['height']==receipt['included_height']==reg['included_height']+1
h=NativeHistory(g,l.chain_id,lambda n:read(f'rounds/{n:08d}.json'),backend=c)
r,_=h.advance(l.height,l.tip,checkpoint={'chain_id':l.chain_id,'height':l.height,'block_id':l.tip,'state_root':l.state_commitment()})
assert r.state_commitment()==l.state_commitment()
assert sdk.native_supply(r)==x['native_supply']
assert len(r.state['governors'])==3
assert (Y.active(r.state) if x['first_height']==31 else not Y.active(r.state))
assert submission.browser_settlement(r,b,lambda n:read(f'rounds/{n:08d}.json')['native_block']['body'],receipt['id'])==settle
count=sum(submission.transaction_id(tx)==receipt['id'] for n in range(1,l.height+1) for tx in read(f'rounds/{n:08d}.json')['native_block']['body']['transactions'])
assert count==1
item=next(tx for tx in read(f"rounds/{receipt['included_height']:08d}.json")["native_block"]["body"]["transactions"] if submission.transaction_id(tx)==receipt['id'])
account=item['body']['actor'];assert r.state['accounts'][account]['balance']==68 and r.state['accounts'][account]['nonce']==1 and item['body']['payload']['amount']==31
print(json.dumps({'height':r.height,'chain':r.chain_id,'tip':r.tip,'native_rounds':r.height,'payment_exactly_once':count,'registration':reg['id'],'payment':receipt['id'],'amount_atoms':31,'fee_atoms':1,'balance_atoms':68,'nonce':1,'supply':sdk.native_supply(r),'v7':x['first_height']==31,'archive_sha256':sha256((p/'archive.jsonl').read_bytes()).hexdigest(),'detached_native_and_witnessed_replay':True},indent=2))
