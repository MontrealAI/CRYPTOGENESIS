"""Detached signed native job replay plus independently calculated cash/escrow deltas."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from membership_lab import BoundLedger
from security_service_lab import DOMAIN
from verify_native_round import verify_bundle,wire,digest,FINAL,need
from sovereign_compute import native
OS=b'OS/isolated-test/1\0';TX=b'CRYPTOGENESIS/transaction/v1\0';PROOF=b'CRYPTOGENESIS/possession/v1\0'
def read(p):
 b=p.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x
def verify(root):
 t=read(root/'summary.json');l=BoundLedger(read(root/'bound.json'));sig=0;escrows={};service_sig=0;proofs=read(root/'service-proofs.json');plan=read(root/'plan.json');anchor_roster=None;paid=[];refund=0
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
     elif action in ('job_settle','job_refund'):
      j=pre['compute']['jobs'][job];need(escrows[job]>0,'DOUBLE_RESOLUTION')
      payee=j['worker'] if action=='job_settle' else j['sponsor'];want[payee]+=escrows[job]
      if action=='job_settle':paid.append((job,j['worker'],escrows[job]))
      else:refund+=escrows[job]
      escrows[job]=0
     else:need(action in ('job_submit','job_review','job_dispute','job_accept'),'UNKNOWN_JOB_ACTION')
    else:raise ValueError('UNKNOWN_NATIVE')
   receipt=l.commit(block);s=l.state;need(receipt==row['receipt'] and s==row['state'] and want=={n:v['balance'] for n,v in s['accounts'].items()},'REPLAY_BALANCES')
   for name,v in escrows.items():need(s['compute']['jobs'][name]['escrow']==v,'INDEPENDENT_ESCROW')
   need(sum(want.values())+sum(escrows.values())==10**18,'SUPPLY')
   if h==t['anchor_height']:
    need(l.tip==t['anchor'],'SERVICE_ANCHOR')
    anchor_roster=s['validators']
   if op['kind']=='compute' and data['action']=='job_submit' and p['job'] in proofs:
    q=proofs[p['job']];req=q['request']
    need(anchor_roster is not None and req['origin']==l.chain_id and req['anchor']==t['anchor'] and req['height']==t['anchor_height'] and req['payee']==actor,'SERVICE_REQUEST_BINDING')
    need(p['evidence']==q['evidence']==digest('r318-security-service-proof',dict(request=req,proof=q['proof'])),'SERVICE_EVIDENCE')
    need(p['spec']==q['spec']==digest('r318-signed-security-service',req),'SERVICE_SPEC')
    need(req['plan']==digest('security-plan',plan) and q['amount']==req['bonus'],'PLAN_PIN')
    service_sig+=verify_bundle(anchor_roster[req['validator']],q['proof'],DOMAIN+wire(req),d)
 need(l.tip==t['tip'] and l.height==t['height'],'TIP')
 jobs=l.state['compute']['jobs']
 need(len(proofs)==4 and len({q['request']['validator'] for q in proofs.values()})==4 and len({q['request']['nonce'] for q in proofs.values()})==4,'UNIQUE_SERVICES')
 need(sorted(a for _,_,a in paid)==[74,82,90,98] and refund==30,'PRINCIPALS')
 need(jobs['service-absent']['status']=='refunded' and all(jobs[n]['status']=='settled' and jobs[n]['evidence']==q['evidence'] for n,q in proofs.items()),'TERMINAL')
 return dict(scope=t['scope'],height=l.height,origin=l.chain_id,tip=l.tip,actual_signatures_verified=sig,altered_signatures_refused=sig,independent_balance_escrow_checks=l.height,total_supply_atoms=10**18,independent_service_signatures_verified=service_sig,altered_service_signatures_refused=service_sig,paid=paid,refunded=refund,terminal_jobs={n:{k:v[k] for k in ('status','amount','escrow','reason')}for n,v in jobs.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(verify(a.root),indent=2))
