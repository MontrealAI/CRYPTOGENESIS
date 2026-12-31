"""Detached CLI verification, independent registry and balance arithmetic."""
import argparse,json,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from cryptogenesis import ledger as L, validator_registry as vr, codec
from registry_committee_relay_lab import RegistryBound, pin_for_draw, WITNESSES, ACTIONS
from verify_native_round import verify_bundle,wire,digest,FINAL,PACE,ROUND,need
from qualification.chained_peer import verify_seal
OS=b'OS/isolated-test/1\0';TX=b'CRYPTOGENESIS/transaction/v1\0';PROOF=b'CRYPTOGENESIS/possession/v1\0'
def read(p):
 b=p.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x
def independent_draw(summary,n,chain,parent,policy,epoch,seed):
 scope=b'CRYPTOGENESIS/validator-registry-draw/v1\0'+wire(dict(chain_id=chain,parent=parent,policy=policy,epoch=epoch,seed=seed,registry=summary,size=n))+b'\0'
 selected=set();max_value=1<<256
 for i,boundary in enumerate(range(summary['count']-n,summary['count'])):
  bound=boundary+1;upper=max_value-max_value%bound
  for attempt in range(8):
   value=int.from_bytes(hashlib.sha3_256(scope+i.to_bytes(2,'big')+attempt.to_bytes(1,'big')).digest(),'big')
   if value<upper:
    v=value%bound;selected.add(boundary if v in selected else v);break
  else:raise ValueError('DRAW_REJECTION_BOUND')
 return sorted(selected)
def verify(root,limit=None):
 bound=read(root/'bound.json');l=RegistryBound(bound);report=read(root/'summary.json') if limit is None else None;count=0;relay_count=0;round_count=0;round_refusals=0;refusals=0;rows=[];registry=vr.ValidatorRegistry()
 for name,r in sorted(l.state['operating']['registry_control']['rows'].items()):registry=registry.add(r['member'])
 need(registry.summary==l.state['operating']['registry_control']['summary'],'INITIAL_REGISTRY')
 with TemporaryDirectory() as tmp:
  d=Path(tmp)
  for h in range(1,(report['height'] if report else limit)+1):
   row=read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state;pd=pre['operating'];r=pd['registry_control'];old={n:v['balance'] for n,v in pre['accounts'].items()};want=old.copy()
   need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'CHAIN');roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'PREDECESSOR_QUORUM')
   for who,sigs in cert.items():count+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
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
   if op['kind']=='isolated-operating':
    key=op['action'];data=op['data'];policies={n:v['policy'] for n,v in pre['accounts'].items()};policies.update(pd['roles']);policies.update(pd['seats']);policies.update(pd['checkpoints']);policies.update(roster);policies.update({n:v['policy'] for n,v in r['rows'].items()})
    if 'policy' in data:policies['incoming']=data['policy']
    if key=='renew':policies.update({'next-'+n:p for n,p in data['backups'].items()})
    if key=='registry_admit':
     name=data['role'];policies[name]=data['policy'];need(name not in r['rows'] and name not in roster and data['prior']==registry.summary,'ADMISSION')
     expected=registry.add(data['member']);need(vr.update_commitment(registry.summary,data['proof'],role=name,previous=None,record=data['member'])==expected.summary,'RANK_MUTATION')
     registry=expected
    for who,sig in item['signatures'].items():count+=verify_bundle(policies[who],sig,OS+wire([who,op]),d)
    if key=='owner':
     want['personal']-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee']
    if key=='registry_commit':need(r['pending'] is None and data['registry']==registry.summary and data['epoch']==r['epoch']+1 and set(WITNESSES)<=set(item['signatures']),'CONSENT_BOUND_SEED_COMMIT')
    if key=='registry_reveal':
     p=r['pending'];need(p['seed'] is None and set(data['reveals'])==set(WITNESSES) and not set(WITNESSES)&set(item['signatures']) and {'founder','operator'}<=set(item['signatures']),'CONSENT_BOUND_OPENING_RELAY');relay_count+=1
     altered=deepcopy(item); altered['body']['data']['reveals'][WITNESSES[0]]='0'*64
     try:l.prepare_block([altered])
     except L.LedgerError:refusals+=1;need(l.state==pre and l.height==h-1,'ATOMIC_REFUSAL')
     else:raise ValueError('ALTERED_OPENING_ACCEPTED')
     for who,value in data['reveals'].items():
      need(hashlib.sha256(b'R318/committee-contribution/1\0'+wire([l.chain_id,p['parent'],data['epoch'],who,value])).hexdigest()==p['commitments'][who],'REVEAL_HASH')
     expected_seed=hashlib.sha256(b'R318/committee-seed/1\0'+wire([l.chain_id,p['parent'],data['epoch'],data['reveals']])).hexdigest()
    if key=='registry_rotate':
     p=r['pending'];selected=independent_draw(registry.summary,p['size'],l.chain_id,p['parent'],pin_for_draw(),p['epoch'],p['seed']);need(selected==[x['ordinal']for x in data['proofs']],'RANK_SELECTION')
     members=[registry.prove(k)['member']['role'] for k in selected];need(sorted(members)==op['admission']['successor'],'MEMBERS')
     incoming=set(members)-set(roster);need(incoming<=set(item['signatures']),'INCOMING_AUTHORITY')
     for scenario in ('invalid_rank','missing_founder','missing_operator','subquorum'):
      altered=deepcopy(item);alteredblock=deepcopy(block)
      if scenario=='invalid_rank':altered['body']['data']['proofs'][0]['ordinal']+=1
      elif scenario=='missing_founder':altered['signatures'].pop('founder')
      elif scenario=='missing_operator':altered['signatures'].pop('operator')
      else:alteredblock['certificate']={who:cert[who] for who in list(cert)[:l.quorum-1]}
      try:l.commit(alteredblock) if scenario=='subquorum' else l.prepare_block([altered])
      except L.LedgerError:refusals+=1;need(l.state==pre and l.height==h-1,'ATOMIC_REFUSAL')
      else:raise ValueError('ALTERED_ACCEPTED')
     rows.append(dict(height=h,prev_count=len(roster),next_count=len(members),prior_q=l.quorum,next_q=2*len(members)//3+1,eligible=registry.summary['count'],incoming=len(incoming),wire_bytes=len(wire(block))))
   else:
    key=op['kind'];data=op['payload'];actor=op['actor'];count+=verify_bundle(pre['accounts'][actor]['policy'],item['signatures'],TX+wire(op),d);need(not item['approvals'],'LEGACY_APPROVAL')
    if key=='sponsor_account':count+=verify_bundle(data['policy'],item['proof'],PROOF+wire(op),d);want[data['account']]=data['amount']
    elif key=='transfer':want[data['to']]+=data['amount']
    else:raise ValueError('UNKNOWN_NATIVE')
    want[actor]-=data['amount']+data['fee'];want['fees']+=data['fee']
   receipt=l.commit(block);state=l.state;need(receipt==row['receipt'] and state==row['state'],'REPLAY')
   need(advanced.state==state and advanced.tip==l.tip,'PEER_REPLAY')
   need(want=={n:v['balance'] for n,v in state['accounts'].items()} and sum(want.values())==10**18,'INDEPENDENT_BALANCE')
   need(registry.summary==state['operating']['registry_control']['summary'],'REGISTRY_ROOT')
   if key=='registry_reveal':need(state['operating']['registry_control']['pending']['seed']==expected_seed,'SEED_REPLAY')
   if key=='registry_rotate':need(set(state['validators'])==set(members) and l.quorum==rows[-1]['next_q'],'SUCCESSOR')
   if h==13:need(key=='transfer' and r['pending'] is not None and r['pending']['seed'] is None and state['operating']['registry_control']['pending']==r['pending'],'WITHHELD_PAYMENT')
   if rows and h==rows[-1]['height']+1:need(key=='transfer' and len(cert)>=l.quorum,'SUCCESSOR_PAYMENT');rows[-1]['payment_certificate_bytes']=len(wire(cert))
 if report:need(l.tip==report['tip'] and l.height==24 and [r['next_count']for r in rows]==[7,4,7] and registry.summary['count']==7,'TERMINAL')
 return dict(scope='detached native dual-PQ, distinct source-bound R3.18 registry TEST, synthetic common administration; no field or production claim',height=l.height,tip=l.tip,origin=l.chain_id,relay_without_contributor_signatures=relay_count,eligible=registry.summary['count'],transitions=rows,native_and_authorization_signatures_verified=count,round_signatures_verified=round_count,signatures_verified=count+round_count,one_bit_mutations_refused=count+round_count,extra_tampered_transitions_refused=refusals,altered_round_seals_refused=round_refusals,independent_balance_checks=l.height,supply_atoms=10**18)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--limit',type=int);a=p.parse_args();print(json.dumps(verify(a.root,a.limit),indent=2))
