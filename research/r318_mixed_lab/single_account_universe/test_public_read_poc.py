"""Exact archive fixture controls, not public networking or enrollment proof."""
from copy import deepcopy
from pathlib import Path
from public_read_poc import *
import base64,sys,json
root=Path('history')
pins=read(Path('role-run-v3-prefix-verification.json'))
edition=e.manifest(Path('R3.18-source-commitments.json'))
profile,records=fixture(root,edition)
kwargs=dict(origin_pin=pins['origin'],roster_pin=pins['roster_pin'],head_pin=pins['tip'],height_pin=pins['height'],edition=edition)
def make(p=profile,r=records,**k): return VerifiedView(p,r,**(kwargs|k))
def refuse(label,p=profile,r=records,**k):
    try: make(p,r,**k)
    except (ValueError,KeyError,TypeError) as err: print('PASS reject',label,type(err).__name__,str(err)[:100],flush=True)
    else: raise AssertionError('accepted '+label)
v=make()
assert v.head['height']==16
first=read(root/'first.json')
s,response=v.route('GET','/v1/receipt/'+first['id'])
assert s==200 and response['match']==read(root/'day-one.json')['match']
assert response['match']['body']['payload']['amount']==888
assert response['proof']['checkpoint']['claim']['height']==4
assert response['origin']==pins['origin']
assert v.route('GET','/v1/receipt/'+'0'*64)[0]==404
assert v.route('GET','/v1/receipt/not-an-id')[0]==404
assert v.route('GET','/v1/block/17')[0]==404
assert v.route('POST','/v1/submit')[0]==405
assert v.route('GET','/v1/profile')[1]['public_admission'] is False
assert v.route('GET','/v1/head')[1]['claim']['tip']==pins['tip']
print('PASS authentic H1-H16 native replay, witnessed original H4 receipt 888 atoms; routes and refusal controls',flush=True)
refuse('wrong origin pin',origin_pin='0'*193)
refuse('wrong roster pin',roster_pin='0'*193)
p=deepcopy(profile);p['bound']['envelope']['instrument']['profile']='another'
refuse('altered constitutional instrument',p=p)
r=deepcopy(records);r[0]['checkpoint']['claim']['tip']='wrong'
refuse('altered checkpoint claim',r=r)
r=deepcopy(records);r[0]['checkpoint']['proof'].pop(next(iter(r[0]['checkpoint']['proof'])))
refuse('single witness',r=r)
r=deepcopy(records);r[0]['row']['receipt']['height']=2
refuse('altered native receipt',r=r)
r=deepcopy(records);r[0]['row']['block']['certificate'].pop(next(iter(r[0]['row']['block']['certificate'])))
refuse('two-validator certificate',r=r)
r=deepcopy(records);sig=next(iter(r[0]['checkpoint']['proof'].values()));alg=next(iter(sig));b=bytearray(base64.b64decode(sig[alg]));b[0]^=1;sig[alg]=base64.b64encode(b).decode()
refuse('bit-flipped native witness signature',r=r)
refuse('truncated prefix',r=records[:-1])
print('PASS all controls; HOLD public opening, new signed submission, actual browser wallet, real return',flush=True)

