from copy import deepcopy
from pathlib import Path
import tempfile,base64
from public_read_poc import *
from native_intake_poc import NativeIntake
from cryptogenesis.submission import transaction_id
from cryptogenesis.codec import canonical
root=Path('history')
pins=read(Path('role-run-v3-prefix-verification.json'))
edition=e.manifest(Path('R3.18-source-commitments.json'))
profile,records=fixture(root,edition)
l=BoundLedger(profile['bound'])
assert verify_roster(l,profile['roster'])==pins['roster_pin']
m.opening.compare_prior(profile['bound']['envelope'],profile['opening_prior'])
blocks=[]
def commit(h):
 r=records[h-1]; row=r['row']; assert l.commit(row['block'])==row['receipt']; assert l.state==row['state']
 verify_checkpoint(l,r['checkpoint'],profile['roster'],pins['roster_pin']);blocks.append(row['block'])
def tx(h): return records[h-1]['row']['block']['body']['transactions'][0]
def refuse(label,f):
 try:f()
 except (ValueError,KeyError,TypeError) as ex: print('PASS reject',label,type(ex).__name__,str(ex)[:120],flush=True)
 else: raise AssertionError('accepted '+label)
with tempfile.TemporaryDirectory(dir='tmp') as d:
 i=NativeIntake(Path(d),pins['origin'],'provider')
 commit(1);i.reconcile(l,blocks)
 refuse('public funding envelope',lambda:i.participant(canonical(tx(2)),l))
 refuse('wrong funding account',lambda:i.funding_internal(canonical(tx(2)),l,approved_account='agentvisitor',approved_amount=900000))
 s=i.funding_internal(canonical(tx(2)),l,approved_account='visitor1',approved_amount=900000);assert s['state']=='queued'
 commit(2);i.reconcile(l,blocks);assert i.status(transaction_id(tx(2)))['state']=='certified'
 s=i.funding_internal(canonical(tx(3)),l,approved_account='agentvisitor',approved_amount=900000);assert s['state']=='queued'
 commit(3);i.reconcile(l,blocks);assert i.status(transaction_id(tx(3)))['state']=='certified'
 t=tx(4);raw=canonical(t)
 t2=deepcopy(t);t2['body']['chain_id']='other'
 refuse('cross-origin transfer',lambda:i.participant(canonical(t2),l))
 t2=deepcopy(t);t2['body']['payload']['amount']=999
 refuse('tampered transfer amount',lambda:i.participant(canonical(t2),l))
 t2=deepcopy(t);sig=t2['signatures'];alg=next(iter(sig));b=bytearray(base64.b64decode(sig[alg]));b[0]^=1;sig[alg]=base64.b64encode(b).decode()
 refuse('tampered transfer signature',lambda:i.participant(canonical(t2),l))
 s=i.participant(raw,l);assert s['state']=='queued';assert i.participant(raw,l)==s
 i=NativeIntake(Path(d),pins['origin'],'provider');assert i.participant(raw,l)==s
 commit(4);i.reconcile(l,blocks)
 certified=i.participant(raw,l);assert certified['state']=='certified' and certified['included_height']==4
 assert certified['included_block']==l.tip
 i=NativeIntake(Path(d),pins['origin'],'provider');assert i.participant(raw,l)==certified
 assert l.state['accounts']['agentvisitor']['balance']==900888
 print('PASS authentic human + AI enrollment historical signed grants, native transfer intake, queued retry, restart, witnessed certification and identical repeated receipt; no new signatures or payment',flush=True)

