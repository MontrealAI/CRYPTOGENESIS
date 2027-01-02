"""Detached Millennium verification: native replay, varied UTC/amount/authority-signature checks."""
import argparse,json
from pathlib import Path
from datetime import datetime,timezone
from tempfile import TemporaryDirectory
from collections import Counter
from cryptogenesis import codec
from membership_lab import BoundLedger
from verify_native_round import verify_bundle,wire,digest,FINAL,need
from research.operational_sovereignty.engine import exercise as e, model as m
OS=b'OS/isolated-test/1\0'
TX=b'CRYPTOGENESIS/transaction/v1\0'
PROOF=b'CRYPTOGENESIS/possession/v1\0'

def read(path):
    b=path.read_bytes();x=json.loads(b);need(wire(x)==b,'NONCANONICAL');return x

def verify(root, horizon):
    bound=read(root/'bound.json');r=read(root/('summary.json' if horizon==1000 else f'checkpoint-{horizon}.json'));l=BoundLedger(bound)
    need(r['origin']==bound['origin'] and r['years']==horizon,'ORIGIN_OR_HORIZON')
    need(r['start']==2027 and r['end']==2027+horizon,'YEAR_RANGE')
    from millennium_lab import schedule
    work={str(y):v for y,v in sorted(schedule().items())}
    need(read(root/'schedule.json')==work,'REGISTERED_ORDER')
    planned={kind:sum(kind in kinds for y,kinds in work.items() if int(y)<=horizon) for kind in ('obligation','replacement','restoration')}
    seals=0;sig=0;monetary=0;years={};prevclock=0
    receipts=set();history=[];founder_actions=Counter();action_counts=Counter();old_payment=None
    with TemporaryDirectory() as tmp:
      d=Path(tmp)
      for h in range(1,r['height']+1):
        row=read(root/str(h));block=row['block'];body=block['body'];item,=body['transactions'];op=item['body'];pre=l.state
        old={k:v['balance'] for k,v in pre['accounts'].items()};want=old.copy()
        need(body['height']==h and body['parent_hash']==l.tip and body['chain_id']==l.chain_id,'NATIVE_CHAIN')
        roster=pre['validators'];cert=block['certificate'];need(len(cert)>=l.quorum and set(cert)<=set(roster),'NATIVE_QUORUM')
        for who,sigs in cert.items():sig+=verify_bundle(roster[who],sigs,FINAL+wire(body),d)
        if op['kind']=='isolated-operating':
            key=op['action'];data=op['data'];pd=pre['operating'];now=op['utc']
            if 'founder' in item['signatures']:founder_actions[key]+=1
            need(type(now) is int and now>=prevclock,'CLOCK_ROLLBACK')
            policies={k:v['policy'] for k,v in pre['accounts'].items()}
            policies.update(pd['roles']);policies.update(pd['seats']);policies.update(roster)
            if 'policy' in data:policies['incoming']=data['policy']
            if key=='renew':policies.update({'next-'+n:p for n,p in data['backups'].items()})
            for who,sigs in item['signatures'].items():
                sig+=verify_bundle(policies[who],sigs,OS+wire([who,op]),d)
            if key=='observe':
                date=datetime.fromtimestamp(now,tz=timezone.utc)
                need(date.month==date.day==1 and date.hour==date.minute==date.second==0,'NONANNUAL_CLOCK')
                need(date.year not in years,'DUPLICATE_ANNUAL_OBSERVATION')
                years[date.year]=dict(year=date.year,height=h,tip=digest('block',body),utc=now)
            if key in ('owner','delegated','settle','discharge'):
                if key in ('owner','delegated'):payer='personal';identity=data['ref']
                else:payer=pd['claims'][data['claim']]['payer'];identity=data['effect']
                need(identity not in receipts,'DUPLICATE_PAYMENT_EFFECT');receipts.add(identity)
                want[payer]-=data['amount']+data['fee'];want[data['recipient']]+=data['amount'];want['fees']+=data['fee']
            elif key=='validatorhandoff':
                need(pre['operating']['retired'] is not None and data['outgoing'] in roster and data['incoming'] not in roster,'AUTHORITY_OR_MEMBERSHIP')
                history.append((h,data['outgoing'],data['incoming']))
        else:
            key=op['kind'];data=op['payload'];actor=op['actor']
            sig+=verify_bundle(pre['accounts'][actor]['policy'],item['signatures'],TX+wire(op),d)
            need(not item['approvals'],'UNEXPECTED_APPROVALS')
            if key=='sponsor_account':
                need(data['account'] not in want,'DUPLICATE_ENROLLMENT')
                sig+=verify_bundle(data['policy'],item['proof'],PROOF+wire(op),d);want[data['account']]=data['amount']
                recipient=None
            elif key=='transfer':
                need(not item['proof'],'UNEXPECTED_POSSESSION')
                if h==8:
                    need(actor=='centuryvisitor' and data['to']=='centuryagent' and data['amount']==888,'ORIGINAL_PAYMENT')
                    old_payment=dict(height=h,block_id=digest('block',body),transaction=item)
                recipient=data['to'];want[recipient]+=data['amount']
            else:raise ValueError('UNMODELED_NATIVE_ACTION')
            want[actor]-=data['amount']+data['fee'];want['fees']+=data['fee']
        receipt=l.commit(block);state=l.state
        need(receipt==row['receipt'] and l.state_commitment()==row['state_root'] and want==row['balances'],'NATIVE_REPLAY_DIVERGENCE')
        need(want=={k:v['balance'] for k,v in state['accounts'].items()},'INDEPENDENT_BALANCE_DELTA')
        need(sum(want.values())==10**18,'SUPPLY')
        now=state['operating']['clock'];need(now>=prevclock,'POST_STATE_CLOCK');prevclock=now
        if key=='validatorhandoff':
            want_roster=(set(roster)-{data['outgoing']})|{data['incoming']}
            need(set(state['validators'])==want_roster and data['outgoing'] in state['retired_validators'],'POST_MEMBERSHIP')
        if h>r['first']:need(state['operating']['first']==state['operating']['retired']==r['first'],'FOUNDING_REVIVAL')
        seals+=1;monetary+=1;action_counts[key]+=1
    need(l.tip==r['tip'] and l.height==r['height'],'TERMINAL')
    need(set(years)==set(range(2028,r['end']+1)) and list(years.values())==r['annual'],'ANNUAL_COVERAGE')
    need(l.state['operating']['coverage']-1==r['recovery_generations']==planned['restoration'],'RECOVERY_COUNT')
    need(len(history)==r['validator_replacements']==planned['replacement'],'VALIDATOR_SUCCESSION_COUNT')
    need(sum(c['status']=='paid' for c in l.state['operating']['claims'].values())==r['settled_claims']==planned['obligation'],'OBLIGATION_COUNT')
    # Check every claim's admission and settlement against the independently replayed history.
    need(len(r['claims'])==planned['obligation'] and len(r['retirements'])==planned['replacement'] and len(r['restorations'])==planned['restoration'],'ACTION_ROSTER')
    by_claim={q['claim']:q for q in r['claims']}
    need(len(by_claim)==len(r['claims']),'DUPLICATE_CLAIM')
    for ref,claim in l.state['operating']['claims'].items():
        rec=by_claim[ref];need(claim['paid']==rec['paid'] and claim['payer']==rec['payer'],'CLAIM_RECONCILIATION')
    need(old_payment is not None and old_payment['block_id']==r['initial_payment_tip'],'ORIGINAL_RECEIPT')
    # An independent reader can authenticate the original block, receipt, amount and ownership without any wallet.
    original_receipt=read(root/'8')['receipt'];need(original_receipt['block_hash']==old_payment['block_id'],'RECEIPT_HASH')
    return dict(scope=r['scope'],origin=l.chain_id,tip=l.tip,years=r['years'],height=seals,
        yearly_modeled_observations=len(years),independent_balance_delta_checks=monetary,
        original_post_genesis_signatures_verified=sig,modified_signatures_refused=sig,validator_replacements=len(history),
        recovery_generations=r['recovery_generations'],settled_claims=r['settled_claims'],independent_settlement_claims=sum(c['independent'] for c in r['claims']),dependent_held_claims=sum(not c['independent'] for c in r['claims']),supply_atoms=10**18,founder_signed_actions=dict(founder_actions),
        action_counts=dict(action_counts),original_888_atom_payment_height=8,original_payment_block_id=old_payment['block_id'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('horizon',type=int);a=p.parse_args();print(json.dumps(verify(a.root,a.horizon),indent=2))
