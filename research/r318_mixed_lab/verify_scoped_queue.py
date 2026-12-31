"""Detached native replay and cash/priority check, no private keys."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from membership_lab import BoundLedger
from scoped_queue_lab import ScopedQueueBound
from verify_native_round import verify_bundle,wire,FINAL,need
from sovereign_compute import native
OS=b'OS/isolated-test/1\0'
def read(p):
 b=p.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x
def verify(root,candidate):
 t=read(root/'summary.json');l=(ScopedQueueBound if candidate else BoundLedger)(read(root/'bound.json'));sig=0;paid=[];effects=set();bypasses=[]
 with TemporaryDirectory() as temp:
  d=Path(temp)
  for h in range(1,t['height']+1):
   row=read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state;want={n:v['balance'] for n,v in pre['accounts'].items()}
   need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'CHAIN')
   roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'QUORUM')
   for who,sigs in cert.items():sig+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
   need(op['kind']=='isolated-operating','UNEXPECTED_KIND')
   key=op['action'];data=op['data'];pd=pre['operating'];policies={n:v['policy'] for n,v in pre['accounts'].items()};policies.update(pd['roles']);policies.update(pd['seats']);policies.update(roster)
   if 'policy' in data:policies['incoming']=data['policy']
   for who,sigs in item['signatures'].items():sig+=verify_bundle(policies[who],sigs,OS+wire([who,op]),d)
   ref=None
   if key in ('settle','discharge'):
    ref=data['claim'];c=pd['claims'][ref];payer=c['payer'];need(data['effect'] not in effects,'DUPLICATE_EFFECT');effects.add(data['effect'])
    need(c['status']=='due' and data['amount']==100 and data['fee']==9,'EXACT_EARNED_EFFECT')
    want[payer]-=109;want[data['recipient']]+=100;want['fees']+=9
    queue=pd['queue'][payer];need(ref in queue,'NOT_QUEUED')
    if queue[0]!=ref:
     need(candidate and key=='settle' and ref=='later' and queue==['earlier','later'],'UNEXPECTED_BYPASS')
     older=pd['claims']['earlier'];g=pd['grants'][older['order']['id']];target=pd['grants'][c['order']['id']]
     need(older['status']=='due' and not g['active'] and target['active'] and target['terms']['independence'] and pd['absent']==['gov1','gov2'],'PRIOR_BARRIER_AND_PRESERVED_AUTHORITY')
     bypasses.append(h)
    paid.append(ref)
   receipt=l.commit(block);s=l.state;need(receipt==row['receipt'] and s==row['state'] and want=={n:v['balance'] for n,v in s['accounts'].items()},'REPLAY_BALANCES')
   need(sum(want.values())+native.locked_supply(s)==10**18,'SUPPLY')
   if ref is not None and bypasses and bypasses[-1]==h:
    need(s['operating']['claims']['earlier']==pd['claims']['earlier'] and s['operating']['queue']['security']==['earlier'],'EARLIER_LIABILITY_CHANGED')
    obligations=sum(c['principalDue']+c['feeRoom'] for c in s['operating']['claims'].values() if c['payer']=='security' and c['status']=='due')
    remaining=sum(v['terms']['cap']-v['used'] for v in s['operating']['grants'].values() if v['active'] and v['terms']['payer']=='security')
    need(obligations==109 and obligations+remaining<=want['security'],'REMAINING_RESERVATION')
 need(l.tip==t['tip'] and l.height==t['height'],'TIP')
 need(paid==(['later','earlier'] if candidate else ['earlier','later']) and len(bypasses)==int(candidate),'PAYMENT_ORDER')
 need(not l.state['operating']['queue']['security'] and all(v['status']=='paid' for v in l.state['operating']['claims'].values()),'TERMINAL')
 return dict(scope=t['scope'],origin=l.chain_id,tip=l.tip,height=l.height,actual_signatures_verified=sig,altered_signatures_refused=sig,independent_balance_checks=l.height,payment_order=paid,bypasses=bypasses,total_supply_atoms=10**18)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--candidate',action='store_true');a=p.parse_args();print(json.dumps(verify(a.root,a.candidate),indent=2))
