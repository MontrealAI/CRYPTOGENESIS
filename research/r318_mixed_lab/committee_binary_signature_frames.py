"""Research only: lossless native seal signature text/binary transport.

This is not a change to signature, block or consensus formats. Native canonical
seal acceptance remains obligatory. Only complete dual-family signature maps of
the measured native lengths are substituted. All reconstructed bytes must pass
the original native codec and existing semantic/cryptographic verifier.
"""
from base64 import b64decode,b64encode
from hashlib import sha256
from cryptogenesis import codec,ledger as L
from qualification.chained_peer import verify_seal
ALG=('ml-dsa-65','slh-dsa-sha2-128f')
LENGTHS=(3309,17088)
MARK='$signature-binary-v1'
FORMAT='cryptogenesis.round-seal-binary-research.v1'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def hx(b):return sha256(b).hexdigest()
def strict(s,n):
 need(type(s) is str,'SIGNATURE_TYPE')
 b=b64decode(s,validate=True)
 need(len(b)==n and b64encode(b).decode('ascii')==s,'SIGNATURE_CANONICAL')
 return b
def pack(seal):
 original=codec.canonical(seal);parts=[]
 def traverse(x):
  if type(x) is dict:
   need(MARK not in x,'RESERVED_MARKER')
   if set(x)==set(ALG) and all(type(x[a]) is str for a in ALG) and tuple(len(x[a]) for a in ALG)==(4412,22784):
    b=[strict(x[a],n) for a,n in zip(ALG,LENGTHS,strict=True)]
    i=len(parts);parts.extend(b)
    return {MARK:i}
   return {k:traverse(x[k]) for k in sorted(x)}
  if type(x) is list:return [traverse(v) for v in x]
  return x
 skeleton=traverse(seal);chunks=[];buf=b''
 for b in parts:
  if len(buf)+len(b)>codec.MAX_BYTES:chunks.append(buf);buf=b''
  buf+=b
 if buf:chunks.append(buf)
 meta=dict(format=FORMAT,source_sha256=hx(original),source_bytes=len(original),pairs=len(parts)//2,skeleton=skeleton,parts=[dict(bytes=len(b),sha256=hx(b)) for b in chunks])
 return codec.canonical(meta),chunks
def unpack(manifest,fetch):
 d=codec.loads(manifest);need(codec.canonical(d)==manifest,'MANIFEST_CANONICAL')
 L._object(d,{'format','source_sha256','source_bytes','pairs','skeleton','parts'},'binary signature frame')
 need(d['format']==FORMAT,'FORMAT')
 count=L._integer(d['pairs'],0,codec.MAX_ITEMS//2,'signature pair count')
 expected=count*sum(LENGTHS);source_len=L._integer(d['source_bytes'],1,codec.MAX_BYTES,'original native seal byte length')
 need(expected<=source_len,'RAW_SIGNATURE_BOUNDS')
 parts=d['parts'];need(type(parts) is list,'PARTS')
 sizes=[];offsets=[];buf=b''
 for _ in range(count):
  for n in LENGTHS:
   if len(buf)+n>codec.MAX_BYTES:sizes.append(len(buf));buf=b''
   buf+=b'\0'*n
 if buf:sizes.append(len(buf))
 need(len(parts)==len(sizes),'DETERMINISTIC_PART_COUNT')
 for i,(r,n) in enumerate(zip(parts,sizes,strict=True)):
  L._object(r,{'bytes','sha256'},'binary part');need(type(r['bytes']) is int and r['bytes']==n,'PART_SIZE')
  h=r['sha256'];need(type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h),'PART_HASH')
  b=fetch(i,n);need(type(b) is bytes and len(b)==n and hx(b)==h,'PART_INTEGRITY')
  offsets.append(b)
 sigs=b''.join(offsets);pair=0;pos=0
 def reconstruct(x):
  nonlocal pair,pos
  if type(x) is dict:
   if MARK in x:
    need(set(x)=={MARK} and type(x[MARK]) is int and x[MARK]==pair*2 and pair<count,'MARKER_SEQUENCE')
    out={}
    for a,n in zip(ALG,LENGTHS,strict=True):
     b=sigs[pos:pos+n];need(len(b)==n,'SIGNATURE_BOUNDARY');pos+=n;out[a]=b64encode(b).decode('ascii')
    pair+=1;return out
   return {k:reconstruct(x[k]) for k in sorted(x)}
  if type(x) is list:return [reconstruct(v) for v in x]
  return x
 seal=reconstruct(d['skeleton']);need(pair==count and pos==len(sigs),'UNUSED_SIGNATURES')
 raw=codec.canonical(seal);need(len(raw)==source_len and hx(raw)==d['source_sha256'],'EXACT_ORIGINAL')
 return seal
def authenticate(parent,manifest,fetch):
 return verify_seal(parent,unpack(manifest,fetch))
