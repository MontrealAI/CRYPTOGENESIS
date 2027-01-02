"""Finite TEST grant. No execution of downloaded code. No provision of actual IP rights."""
import hashlib,json
def wire(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def material(ref):
    return dict(reference=ref,licence='nonexclusive-offline-TEST-v1',program=['prefix-sum','first-difference'],format=1)
def offer(ref):
    return dict(holder='Buyer',issuer='Supplier',ref=ref,scope='use-copy-restore-maintain',
                term='perpetual-paid-TEST',assignment='same-holder-only',material=hashlib.sha256(wire(material(ref))).hexdigest())
def execute(pack,source):
    if wire(pack)!=wire(material(pack['reference'])) or not all(type(n) is int for n in source):raise ValueError('unknown material')
    out=[];total=0
    for n in source:
        total+=n;out.append(total)
    return out,[b-a for a,b in zip([0]+out,out)]
def validate(grant,pack,source,result):
    if wire(grant)!=wire(offer(grant['ref'])) or hashlib.sha256(wire(pack)).hexdigest()!=grant['material']:raise ValueError('terms')
    if execute(pack,source)!=(result,source):raise ValueError('performance')
