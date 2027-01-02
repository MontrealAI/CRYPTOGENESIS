"""Detached native replay, direct OpenSSL, distinct registry and cash arithmetic."""
import argparse,json,hashlib
from copy import deepcopy
from qualification.chained_peer import verify_seal
from pathlib import Path
from tempfile import TemporaryDirectory
from cryptogenesis import ledger as L,validator_registry as vr
from integrated_economic_registry_lab import RegistryBound,WITNESSES,pin_for_draw
from verify_peer_registry import independent_draw
from verify_native_round import verify_bundle,wire,FINAL,PACE,ROUND,digest,need
from sovereign_compute import native
OS=b'OS/isolated-test/1\0';TX=b'CRYPTOGENESIS/transaction/v1\0';PROOF=b'CRYPTOGENESIS/possession/v1\0'
def read(p):
 b=p.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x
def verify(root):
 t=read(root/'summary.json');l=RegistryBound(read(root/'bound.json'));sig=0;round_count=0;round_refusals=0;escrows={};registry=vr.ValidatorRegistry();paid=[];effects=set();relay=0;rotations=0;reissues=0;bypasses=0
 for name,entry in sorted(l.state['operating']['registry_control']['rows'].items()):registry=registry.add(entry['member'])
 with TemporaryDirectory() as tmp:
  d=Path(tmp)
  for h in range(1,t['height']+1):
   row=read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state;pd=pre['operating'];reg=pd['registry_control'];want={n:v['balance'] for n,v in pre['accounts'].items()}
   need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'CHAIN')
   roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'PREDECESSOR_QUORUM')
   for who,sigs in cert.items():sig+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
   seal=read(root/f'seal-{h}.json');anchor=seal['anchor'];bid=digest('block',body)
   need(seal['native_block']==block and anchor==dict(chain_id=l.chain_id,epoch=body['epoch'],height=h,parent=l.tip,roster=digest('research-round-roster-v1',{'validators':roster,'retired_families':pre['retired_families']})),'ROUND_ANCHOR')
   proposer=seal['proposal'];n=proposer['round'];identities=sorted(roster)
   need(proposer['proposal']==bid and proposer['validator']==identities[(h-1+n)%len(roster)],'ROUND_LEADER')
   for packet in [proposer,*[p for group in seal['timeouts'] for p in group]]:
    who=packet['validator'];need(who in roster,'PACKET_SIGNER')
    round_count+=verify_bundle(roster[who],packet['signatures'],PACE+wire({**anchor,**{k:v for k,v in packet.items() if k!='signatures'}}),d)
   for label in ('prior_prevotes','prevotes','precommits'):
    proof=seal[label]
    if proof is None:need(label=='prior_prevotes','MISSING_PHASE');continue
    need(len(proof['signatures'])>=l.quorum and set(proof['signatures'])<=set(roster),'ROUND_QUORUM')
    for who,bundle in proof['signatures'].items():
     round_count+=verify_bundle(roster[who],bundle,ROUND+wire({**anchor,'round':proof['round'],'phase':proof['phase'],'proposal':proof['proposal']}),d)
   for label in ('anchor','phase','native-quorum'):
    changed=deepcopy(seal)
    if label=='anchor':changed['anchor']['height']+=1
    elif label=='phase':changed['prevotes']['phase']='precommit'
    else:changed['native_block']['certificate']={who:cert[who] for who in list(cert)[:l.quorum-1]}
    try:verify_seal(l,changed)
    except (L.LedgerError,ValueError):round_refusals+=1
    else:raise ValueError('ALTERED_ROUND_SEAL_ACCEPTED')
   advanced=verify_seal(l,seal)
   key=op.get('action',op['kind'])
   if op['kind']=='isolated-operating':
    data=op['data'];policies={n:v['policy'] for n,v in pre['accounts'].items()};policies.update(pd['roles']);policies.update(pd['seats']);policies.update(roster);policies.update(pd['checkpoints']);policies.update({n:x['policy'] for n,x in reg['rows'].items()})
    if 'policy' in data:policies['incoming']=data['policy']
    if key=='registry_admit':
     policies[data['role']]=data['policy'];need(data['prior']==registry.summary,'PRIOR_REGISTRY');registry=registry.add(data['member'])
    for who,sigs in item['signatures'].items():sig+=verify_bundle(policies[who],sigs,OS+wire([who,op]),d)
    if key=='owner':want['personal']-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee']
    if key=='registry_commit':
     need(set(WITNESSES)<=set(item['signatures']) and data['registry']==registry.summary,'ENTROPY_COMMIT')
    if key=='registry_reveal':
     p=reg['pending'];need(set(data['reveals'])==set(WITNESSES) and not set(WITNESSES)&set(item['signatures']),'RELAY')
     for who,value in data['reveals'].items():
      need(hashlib.sha256(b'R318/committee-contribution/1\0'+wire([l.chain_id,p['parent'],data['epoch'],who,value])).hexdigest()==p['commitments'][who],'OPENING')
     seed=hashlib.sha256(b'R318/committee-seed/1\0'+wire([l.chain_id,p['parent'],data['epoch'],data['reveals']])).hexdigest();relay+=1
    if key=='registry_rotate':
     p=reg['pending'];selected=independent_draw(registry.summary,p['size'],l.chain_id,p['parent'],pin_for_draw(),p['epoch'],p['seed'])
     need(selected==[x['ordinal']for x in data['proofs']],'RANKS')
     members=[registry.prove(k)['member']['role'] for k in selected]
     need(sorted(members)==op['admission']['successor'] and set(members)-set(roster)<=set(item['signatures']),'SELECTED_ENTRANT')
     need(pre['compute']['jobs']['earned-integrated']['escrow']==1000,'EARNED_ESCROW_AT_ROTATION')
     rotations+=1
    if key in ('settle','discharge'):
     ref=data['claim'];c=pd['claims'][ref];payer=c['payer'];need(data['effect'] not in effects and c['status']=='due','DUPLICATE_EFFECT');effects.add(data['effect'])
     q=pd['queue'][payer];need(ref in q and data['amount']==100 and data['fee']==9,'EXACT_EFFECT')
     if q[0]!=ref:
      need(ref=='later' and q==['earlier','later'] and not pd['grants'][pd['claims']['earlier']['order']['id']]['active'],'NO_UNAUTHORIZED_BYPASS');bypasses+=1
     want[payer]-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee'];paid.append(ref)
    if key=='reissue':
     old=pd['grants'][data['previous']];mandate=pd['mandates'][data['mandate']]
     need(old['active'] and old['used']==109 and old['terms']['cap']==218 and mandate['committed']==218 and mandate['terms']['ceiling']==327,'ORIGINAL_FUNDING');reissues+=1
   else:
    data=op['payload'];actor=op['actor'];sig+=verify_bundle(pre['accounts'][actor]['policy'],item['signatures'],TX+wire(op),d)
    if op['kind']=='sponsor_account':
     sig+=verify_bundle(data['policy'],item['proof'],PROOF+wire(op),d);want[data['account']]=data['amount'];want[actor]-=data['amount']+data['fee'];want['fees']+=data['fee']
    elif op['kind']=='compute':
     action=data['action'];p=data['input'];job=p['job'];want[actor]-=3;want['fees']+=3
     if action=='job_commission':
      need(job not in escrows,'DUPLICATE');escrows[job]=p['amount'];want[actor]-=p['amount']
     elif action=='job_settle':
      j=pre['compute']['jobs'][job];need(escrows[job]==1000 and h==t['job_payment_height'] and len(cert)==5,'PROTECTED_JOB_PAYMENT')
      want[j['worker']]+=escrows[job];escrows[job]=0
     else:need(action in ('job_submit','job_review'),'UNKNOWN_JOB')
    else:raise ValueError('UNKNOWN_NATIVE')
   receipt=l.commit(block);s=l.state;need(advanced.state==s and advanced.tip==l.tip,'PEER_REPLAY');need(receipt==row['receipt'] and s==row['state'] and want=={n:v['balance'] for n,v in s['accounts'].items()},'REPLAY_BALANCES')
   for n,amt in escrows.items():need(s['compute']['jobs'][n]['escrow']==amt,'INDEPENDENT_ESCROW')
   need(sum(want.values())+native.locked_supply(s)==10**18 and sum(want.values())+sum(escrows.values())==10**18,'INDEPENDENT_SUPPLY')
   need(s['operating']['registry_control']['summary']==registry.summary,'REGISTRY_ROOT')
   if key=='registry_reveal':need(s['operating']['registry_control']['pending']['seed']==seed,'SEED_REPLAY')
   if key=='registry_rotate':need(set(s['validators'])==set(members) and l.quorum==5 and s['compute']['jobs']['earned-integrated']==pre['compute']['jobs']['earned-integrated'],'UNCHANGED_EARNINGS')
   if key=='settle' and data['claim']=='later':need(s['operating']['claims']['earlier']==pd['claims']['earlier'],'EARLIER_OBLIGATION')
   if key=='reissue':need(s['operating']['claims']['retained']==pd['claims']['retained'] and s['operating']['mandates'][data['mandate']]['committed']==327,'RELEASE_ONLY_UNUSED')
 for who in ('v5','v6','v7'):
  boot=read(root/f'bootstrap-{who}.json')
  need(boot==dict(validator=who,height=t['rotation_height'],tip=digest('block',read(root/str(t['rotation_height']))['block']['body'])),'ENTRANT_BOOTSTRAP')
 need(l.tip==t['tip'] and l.height==t['height'],'TIP')
 need(relay==rotations==reissues==bypasses==1,'ALL_MECHANISMS')
 need(paid==['later','earlier','retained','new-one','new-two'] and all(c['status']=='paid' for c in l.state['operating']['claims'].values()),'TERMINAL_SETTLEMENTS')
 return dict(scope=t['scope'],height=l.height,tip=l.tip,origin=l.chain_id,native_authorization_signatures_verified=sig,round_signatures_verified=round_count,signatures_verified=sig+round_count,altered_signatures_refused=sig+round_count,altered_round_seals_refused=round_refusals,independent_balance_escrow_checks=l.height,relay_without_contributor_signatures=relay,job_payment_height=t['job_payment_height'],job_paid_atoms=1000,queue_bypasses=bypasses,reserve_claims_paid=paid,reissues=reissues,unused_released_atoms=109,supply_atoms=10**18)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(verify(a.root),indent=2))
