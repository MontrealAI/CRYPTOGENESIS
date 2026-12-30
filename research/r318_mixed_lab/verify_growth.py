"""Independent exact historical-policy replay of the separate additive R3.18 research origin."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from cryptogenesis import ledger as L
from growth_lab import GrowthBound
from verify_native_round import verify_bundle,wire,digest,FINAL,need
from research.operational_sovereignty.engine import exercise as e
from sovereign_compute import native
OS=b'OS/isolated-test/1\0';TX=b'CRYPTOGENESIS/transaction/v1\0';PROOF=b'CRYPTOGENESIS/possession/v1\0'

def verify(root):
    t=e.read(root/'summary.json');l=GrowthBound(e.read(root/'bound.json'));sig=0;negative=0;joins=[]
    with TemporaryDirectory() as tmp:
      d=Path(tmp)
      for h in range(1,t['height']+1):
        row=e.read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state
        old={k:v['balance'] for k,v in pre['accounts'].items()};want=old.copy()
        need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'CHAIN')
        roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'PREDECESSOR_QUORUM')
        for who,sigs in cert.items():sig+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
        if op['kind']=='isolated-operating':
            key=op['action'];data=op['data'];pd=pre['operating']
            policies={k:v['policy'] for k,v in pre['accounts'].items()}
            policies.update(pd['roles']);policies.update(pd['seats']);policies.update(roster)
            if 'policy' in data:policies['incoming']=data['policy']
            if key=='validatorjoin':
                incoming=data['incoming'];policies['incoming']=data['policy']
                need(incoming not in roster and incoming not in cert and pd['first']==pd['retired']==7,'ADMISSION_ORIGIN')
                before=l.state; prior=l.quorum
                # Each missing mandatory authority, fabricated predecessor quorum
                # and unsupported field-independence assertion fails atomically.
                fixtures=[]
                for role in ('founder','operator','incoming'):
                    bad=deepcopy(item);bad['signatures'].pop(role);fixtures.append(lambda bad=bad:l.prepare_block([bad]))
                bad=deepcopy(item);bad['body']['data']['facts']['control']='independently-verified-field';fixtures.append(lambda bad=bad:l.prepare_block([bad]))
                bad=deepcopy(block);bad['certificate'][incoming]=bad['certificate'].pop(next(iter(cert)));fixtures.append(lambda bad=bad:l.commit(bad))
                for fail in fixtures:
                    try:fail()
                    except L.LedgerError:negative+=1;need(l.state==before and l.height==h-1,'FAILED_ATOMICITY')
                    else:raise ValueError('UNEXPECTED_ACCEPTANCE')
                joins.append(dict(height=h,prior=len(roster),successor=len(roster)+1,prior_quorum=prior,successor_quorum=2*(len(roster)+1)//3+1))
            for who,sigs in item['signatures'].items():sig+=verify_bundle(policies[who],sigs,OS+wire([who,op]),d)
            if key=='owner':want['personal']-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee']
        else:
            key=op['kind'];data=op['payload'];actor=op['actor']
            sig+=verify_bundle(pre['accounts'][actor]['policy'],item['signatures'],TX+wire(op),d)
            need(not item['approvals'],'UNEXPECTED_LEGACY_APPROVALS')
            if key=='sponsor_account':
                sig+=verify_bundle(data['policy'],item['proof'],PROOF+wire(op),d)
                need(data['account'] not in want,'DUPLICATE');want[data['account']]=data['amount']
            elif key=='transfer':
                want[data['to']]+=data['amount']
                if h==8:need(data['amount']==888 and digest('block',body)==t['original_payment'],'ORIGINAL_PAYMENT')
            else:raise ValueError('UNKNOWN_OPERATION')
            want[actor]-=data['amount']+data['fee'];want['fees']+=data['fee']
        receipt=l.commit(block);state=l.state
        need(receipt==row['receipt'] and state==row['state'] and want=={k:v['balance'] for k,v in state['accounts'].items()},'REPLAY_OR_BALANCE')
        need(sum(want.values())+native.locked_supply(state)==10**18,'SUPPLY')
        if key=='validatorjoin':need(state['validators']==(roster|{incoming:data['policy']}) and l.quorum==joins[-1]['successor_quorum'],'SUCCESSOR_ROSTER')
    need(l.tip==t['tip'] and l.height==t['height'] and l.validator_count==7 and len(joins)==3 and l.quorum==5,'TERMINAL')
    return dict(scope=t['scope'],height=l.height,validators=l.validator_count,quorum=l.quorum,joins=joins,original_signatures_verified=sig,
      one_bit_signature_mutations_refused=sig,detached_membership_mutations_refused=negative,producer_refusals=len(t['refusals']),independent_balance_delta_checks=l.height,
      supply_atoms=10**18,original_payment_height=8)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(verify(a.root),indent=2))
