"""Independently test exact framing and adversarial mutations of actual signed seals."""
import argparse,json
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from cryptogenesis import codec,ledger as L
from qualification.chained_peer import verify_seal
from registry_group_native_lab import RegistryBound
from committee_seal_frames import pack,unpack,authenticate
from verify_registry_group_native import read
from verify_native_round import need,wire

def main(roots):
 rows=[];rejected=0;valid=0
 for root in roots:
  l=RegistryBound(read(root/'bound.json'))
  s=read(root/'summary.json');prefix=s['prefix_height']
  for h in range(1,prefix+1):l.commit(read(root/str(h))['block'])
  prior=None
  for h in range(prefix+1,s['height']+1):
   seal=read(root/f'seal-{h}.json');d,frames=pack(seal)
   def fetch(k,n):return frames[k]
   rebuilt=unpack(d,fetch);need(wire(rebuilt)==wire(seal),'EXACT_FULL_NATIVE_SEAL')
   direct=verify_seal(l,seal);advanced=authenticate(l,d,fetch)
   need(advanced.tip==direct.tip and advanced.state==direct.state,'STATE_MISMATCH')
   need(advanced.state==read(root/str(h))['state'],'ACTUAL_STATE_MISMATCH')
   failures=[]
   def refused(label,fn):
    nonlocal rejected
    try: fn()
    except (ValueError,KeyError,TypeError,L.LedgerError):rejected+=1;failures.append(label)
    else:raise ValueError('ALTERATION_ACCEPTED '+label)
   m=codec.loads(d)
   for label in ('omit','duplicate','reorder','extra','wrong_length','wrong_hash','oversize','timeout_overflow'):
    x=deepcopy(m)
    if label=='omit':x['components'].pop()
    elif label=='duplicate':x['components'][1]=x['components'][0]
    elif label=='reorder':x['components'][0],x['components'][1]=x['components'][1],x['components'][0]
    elif label=='extra':x['unexpected']=True
    elif label=='wrong_length':x['components'][1]['bytes']+=1
    elif label=='wrong_hash':x['components'][1]['sha256']='0'*64
    elif label=='oversize':x['components'][1]['bytes']=codec.MAX_BYTES+1
    elif label=='timeout_overflow':x['timeout_count']=1000
    refused(label,lambda:authenticate(l,codec.canonical(x),fetch))
   refused('noncanonical_manifest',lambda:authenticate(l,d+b'\n',fetch))
   refused('missing_frame',lambda:authenticate(l,d,lambda k,n:b'' if k=='prevotes' else fetch(k,n)))
   refused('trailing_frame',lambda:authenticate(l,d,lambda k,n:fetch(k,n)+(b'\n' if k=='prevotes' else b'')))
   # Fully recomputed manifests are untrusted, not a source of authority.
   for label in ('anchor','phase','subquorum','one_bit','unreferenced_prior'):
    x=deepcopy(seal)
    if label=='anchor':x['anchor']['height']+=1
    elif label=='phase':x['prevotes']['phase']='precommit'
    elif label=='subquorum':x['native_block']['certificate'].pop(next(iter(x['native_block']['certificate'])))
    elif label=='one_bit':
     sig=next(iter(x['precommits']['signatures'].values()));alg=next(iter(sig));a=sig[alg];sig[alg]=('A' if a[0]!='A' else 'B')+a[1:]
    elif label=='unreferenced_prior':x['prior_prevotes']=x['prevotes']
    dd,ff=pack(x);refused('rehash_'+label,lambda:authenticate(l,dd,lambda k,n:ff[k]))
   if prior is not None:
    x=deepcopy(seal);x['prevotes']=prior['prevotes'];dd,ff=pack(x)
    refused('rehash_cross_height',lambda:authenticate(l,dd,lambda k,n:ff[k]))
   rows.append(dict(history=root.name,height=h,source_sha256=sha256(wire(seal)).hexdigest(),original_bytes=len(wire(seal)),manifest_bytes=len(d),component_bytes=sum(map(len,frames.values())),max_component_bytes=max(map(len,frames.values())),refused=failures,final_tip=advanced.tip))
   valid+=1;prior=seal;l=advanced
 print(json.dumps(dict(scope='actual 20-peer sealed-round fixtures, lossless bounded framing and native semantic verification only; no authenticated oversized seal or live transport change',valid_exact_roundtrips=valid,mutations_refused=rejected,rows=rows),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('roots',nargs='+',type=Path);main(p.parse_args().roots)
