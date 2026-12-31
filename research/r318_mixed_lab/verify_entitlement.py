"""Detached signed native job replay plus independently calculated cash/escrow deltas."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from growth_lab import GrowthBound
from entitlement_lab import EntitlementBound
from verify_native_round import verify_bundle,wire,digest,FINAL,need
from sovereign_compute import native
from hashlib import sha256
from base64 import b32encode
OS=b'OS/isolated-test/1\0';TX=b'CRYPTOGENESIS/transaction/v1\0';PROOF=b'CRYPTOGENESIS/possession/v1\0'
def read(p):
 b=p.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x
def verify(root,protected):
 t=read(root/'summary.json');l=(EntitlementBound if protected else GrowthBound)(read(root/'bound.json'));sig=0;escrows={};funded=set();paid=[];sponsor='job-sponsor';charter=read(root/'bound.json')['envelope']['instrument']['membership_terms'].get('events',{})
 with TemporaryDirectory() as temp:
  d=Path(temp)
  for h in range(1,t['height']+1):
   row=read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state;want={n:v['balance'] for n,v in pre['accounts'].items()}
   need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'CHAIN')
   roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'QUORUM')
   for who,sigs in cert.items():sig+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
   if op['kind']=='isolated-operating':
    key=op['action'];data=op['data'];pd=pre['operating'];policies={n:v['policy'] for n,v in pre['accounts'].items()};policies.update(pd['roles']);policies.update(pd['seats']);policies.update(roster)
    if 'policy' in data:policies['incoming']=data['policy']
    for who,sigs in item['signatures'].items():sig+=verify_bundle(policies[who],sigs,OS+wire([who,op]),d)
    if key=='owner':want['personal']-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee']
   else:
    actor=op['actor'];data=op['payload'];sig+=verify_bundle(pre['accounts'][actor]['policy'],item['signatures'],TX+wire(op),d)
    if op['kind']=='sponsor_account':
     sig+=verify_bundle(data['policy'],item['proof'],PROOF+wire(op),d);want[data['account']]=data['amount'];want[actor]-=data['amount']+data['fee'];want['fees']+=data['fee']
    elif op['kind']=='compute':
     action=data['action'];p=data['input'];job=p['job'];want[actor]-=3;want['fees']+=3
     if action=='job_commission':
      need(job not in escrows,'DUPLICATE');escrows[job]=p['amount'];want[actor]-=p['amount']
      if protected and actor==sponsor:
       matches=[(name,event) for name,event in charter.items() if sha256(wire(['r318-fixed-entitlement/v1',l.chain_id,sponsor,event['event']])).hexdigest()==p['capture_slot']]
       need(len(matches)==1,'UNGRANTED_SLOT')
       name,event=matches[0];need(name not in funded and p['amount']==event['amount'] and p['worker']==event['worker'],'ENTITLEMENT_DUPLICATE_OR_MISMATCH')
       raw=sha256(wire(['sovereign-sponsor-bound-job-v1',sponsor,p['capture_slot']])).digest()
       need(job=='@fc.'+b32encode(raw).decode('ascii').rstrip('=').lower(),'NATIVE_BOUND_ID')
       need(p['spec']==digest('r318-fixed-entitlement-terms',dict(origin=l.chain_id,sponsor=sponsor,event=event)),'GRANT_TERMS')
       funded.add(name)
     elif action in ('job_settle','job_refund'):
      j=pre['compute']['jobs'][job];need(escrows[job]>0,'DOUBLE_RESOLUTION')
      payee=j['worker'] if action=='job_settle' else j['sponsor'];want[payee]+=escrows[job];paid.append((j['sponsor'],j['worker'],escrows[job],j['evidence']));escrows[job]=0
     else:need(action in ('job_submit','job_review','job_dispute','job_accept'),'UNKNOWN_JOB_ACTION')
    else:raise ValueError('UNKNOWN_NATIVE')
   receipt=l.commit(block);s=l.state;need(receipt==row['receipt'] and s==row['state'] and want=={n:v['balance'] for n,v in s['accounts'].items()},'REPLAY_BALANCES')
   for name,v in escrows.items():need(s['compute']['jobs'][name]['escrow']==v,'INDEPENDENT_ESCROW')
   need(sum(want.values())+sum(escrows.values())==10**18,'SUPPLY')
 need(l.tip==t['tip'] and l.height==t['height'],'TIP')
 jobs=l.state['compute']['jobs']
 need(all(j['status']=='settled' and j['escrow']==0 for j in jobs.values()),'TERMINAL')
 need(len(set(x[3] for x in paid))==1,'SAME_EVIDENCE')
 if protected:
  need(funded==set(charter)=={'delivery','licence','maintenance'},'ALL_THREE_DISTINCT')
  need(sorted((worker,amount) for x,worker,amount,ev in paid if x==sponsor)==[('job-maintainer',400),('job-worker',600),('job-worker',1000)],'SCOPED_PAYMENTS')
  need([(worker,amount) for x,worker,amount,ev in paid if x=='other-sponsor']==[('job-worker',600)],'UNRELATED_PAYER')
 else:
  need(sorted((worker,amount) for x,worker,amount,ev in paid if x==sponsor)==[('job-worker',1000),('job-worker',1000)],'REPRODUCED_DOUBLE_PAYMENT')
 return dict(scope=t['scope'],height=l.height,origin=l.chain_id,tip=l.tip,actual_signatures_verified=sig,altered_signatures_refused=sig,independent_balance_escrow_checks=l.height,total_supply_atoms=10**18,paid=paid,independent_entitlements=sorted(funded),terminal_jobs={n:{k:v[k] for k in ('status','amount','escrow','reason')}for n,v in jobs.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--protected',action='store_true');a=p.parse_args();print(json.dumps(verify(a.root,a.protected),indent=2))
