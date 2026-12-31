"""Check exact binary/native round trip and failures on authentic 20/32 peer seals."""
import argparse,json
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from cryptogenesis import codec,ledger as L
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import read
from committee_binary_signature_frames import pack,unpack,authenticate,hx,MARK
from qualification.chained_peer import verify_seal
def need(ok,msg):
 if not ok:raise ValueError(msg)
def main(roots):
 rows=[];failures=0
 for root in roots:
  bound=read(root/'bound.json');l=RegistryBound(bound)
  heights=sorted(int(p.stem.split('-')[1]) for p in root.glob('seal-*.json'))
  for h in range(1,heights[0]):l.commit(read(root/str(h))['block'])
  for h in heights:
   p=root/f'seal-{h}.json';raw=p.read_bytes();seal=codec.loads(raw)
   d,parts=pack(seal);m=codec.loads(d);fetch=lambda i,n:parts[i]
   rebuilt=unpack(d,fetch);need(codec.canonical(rebuilt)==raw,'ROUNDTRIP')
   direct=verify_seal(l,seal);advanced=authenticate(l,d,fetch);need(advanced.tip==direct.tip and advanced.state==direct.state,'NATIVE_STATE')
   need(advanced.state==read(root/str(h))['state'],'ACTUAL_STATE')
   denied=[]
   def refuse(label,fn):
    nonlocal failures
    try:fn()
    except (ValueError,TypeError,KeyError,L.LedgerError):failures+=1;denied.append(label)
    else:raise ValueError('ACCEPTED '+label)
   for label in ('bad_hash','bad_source_hash','wrong_count','wrong_size','duplicate_part','extra_field','wrong_marker'):
    x=deepcopy(m)
    if label=='bad_hash':x['parts'][0]['sha256']='0'*64
    elif label=='bad_source_hash':x['source_sha256']='0'*64
    elif label=='wrong_count':x['pairs']+=1
    elif label=='wrong_size':x['parts'][0]['bytes']+=1
    elif label=='duplicate_part':x['parts'].append(x['parts'][0])
    elif label=='extra_field':x['unexpected']='bad'
    elif label=='wrong_marker':
     def change(y):
      if type(y) is dict:
       if MARK in y:y[MARK]+=2;return True
       return any(change(v) for v in y.values())
      return type(y) is list and any(change(v) for v in y)
     need(change(x['skeleton']),'NO_MARKER')
    refuse(label,lambda:authenticate(l,codec.canonical(x),fetch))
   refuse('missing_part',lambda:authenticate(l,d,lambda i,n:b''))
   refuse('trailing_byte',lambda:authenticate(l,d,lambda i,n:parts[i]+b'x'))
   refuse('noncanonical_manifest',lambda:authenticate(l,d+b'\n',fetch))
   # Rehashed malicious native contents do not gain authority.
   for label in ('wrong_parent','subquorum','altered_signature','wrong_phase'):
    x=deepcopy(seal)
    if label=='wrong_parent':x['anchor']['height']+=1
    elif label=='subquorum':x['native_block']['certificate'].pop(next(iter(x['native_block']['certificate'])))
    elif label=='wrong_phase':x['precommits']['phase']='prevote'
    else:
     sig=next(iter(x['precommits']['signatures'].values()));a=next(iter(sig));v=sig[a];sig[a]=('A' if v[0]!='A' else 'B')+v[1:]
    dd,pp=pack(x);refuse('rehash_'+label,lambda:authenticate(l,dd,lambda i,n:pp[i]))
   total=len(d)+sum(map(len,parts))
   rows.append(dict(history=root.name,height=h,round=seal["proposal"]["round"],timeout_proofs=len(seal["timeouts"]),original_bytes=len(raw),source_sha256=sha256(raw).hexdigest(),signature_pairs=m['pairs'],manifest_bytes=len(d),binary_bytes=sum(map(len,parts)),total_bytes=total,savings_bytes=len(raw)-total,parts=len(parts),mutations_refused=denied,tip=advanced.tip))
   l=advanced
 print(json.dumps(dict(scope='actual native peer-produced seals, including authenticated nonzero rounds when present; exact binary carrier roundtrips and unchanged native verifier, not deployed protocol or oversized native seal support',valid_exact_roundtrips=len(rows),mutations_refused=failures,rows=rows),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('roots',nargs='+',type=Path);main(p.parse_args().roots)
