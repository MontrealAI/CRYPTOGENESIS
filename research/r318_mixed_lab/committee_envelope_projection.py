"""Encoding-only projection from genuine H37 seal, not signed evidence for other rosters."""
import argparse, json, copy, hashlib
from pathlib import Path
from cryptogenesis import codec
def main(path):
 raw=path.read_bytes();source=codec.loads(raw);assert codec.canonical(source)==raw
 base=copy.deepcopy(source)
 examples=[base['native_block']['certificate'],base['prevotes']['signatures'],base['precommits']['signatures']]
 assert len({len(x) for x in examples})==1
 # Shape only: use actual signature value lengths, no claim these certify any projected seal.
 rows=[]
 for n in [4,7,20,24,28,32,35,36,37,38,39,40,49,64,128]:
  q=2*n//3+1
  seal=copy.deepcopy(source)
  names=['v'+str(i+1) for i in range(q)]
  if n==20:
   seal=source
  else:
   for dest,ex in zip([seal['native_block']['certificate'], seal['prevotes']['signatures'],seal['precommits']['signatures']],examples):
    sample=next(iter(ex.values()));dest.clear();dest.update({name:sample for name in names})
  size=len(json.dumps(seal,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii'))
  try:
   encoded=codec.canonical(seal);assert len(encoded)==size;accepted=True
  except codec.CodecError:accepted=False
  # For round-zero seals, the optional prior prevote and timeout proofs are absent.
  # Add one same-shape quorum proof separately as a size-only prior component.
  previous=copy.deepcopy(seal);previous['prior_prevotes']=copy.deepcopy(seal['prevotes'])
  prior_size=len(json.dumps(previous,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii'))
  rows.append(dict(roster=n,quorum=q,round_zero_bytes=size,headroom=codec.MAX_BYTES-size,native_codec_accepts_shape=accepted,with_prior_prevote_shape_bytes=prior_size))
 print(json.dumps(dict(scope='actual baseline H37 seal; other rows encoding-only, reused signature values NOT valid or independently certified; no timeout packet or bulk transport projection; variable body and identifiers matter',source_sha256=hashlib.sha256(raw).hexdigest(),codec_max_bytes=codec.MAX_BYTES,codec_max_items=codec.MAX_ITEMS,codec_max_string=codec.MAX_STRING,codec_max_depth=codec.MAX_DEPTH,pq_signature_text_lengths={k:len(v) for k,v in next(iter(examples[0].values())).items()},rows=rows),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('seal',type=Path);main(p.parse_args().seal)
