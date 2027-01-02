"""Separate fresh direct native TEST of 4→7→20→4; exact existing group adapter.
No new production rules, no real operator independence, no full round transport.
"""
import argparse,secrets
from pathlib import Path
from copy import deepcopy
from cryptogenesis import codec,ledger as L
from research.operational_sovereignty.engine import exercise as e
from registry_group_native_lab import RegistryTrial,record_for,commitment,seed_of,pin_for_draw,WITNESSES
from century_lab import utc
from transport_lab import need
import group_counted_committee as grp

def main(root,source):
    t=RegistryTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.do('owner',dict(ref='group-twenty-initial-fund',recipient='provider',amount=10000000,fee=9))
    for name in ('registryvisitor','registryagent'):
        p=t.new(name);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=1000000,fee=14,policy=p)),name))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=888,fee=9))))
    first=e.read(root/str(t.ledger.height))['receipt']
    state=grp.build([r['member'] for r in t.pd['registry_control']['rows'].values()])
    for i in range(5,28):
        name='v'+str(i);p=t.new(name);record=record_for(name,p);edit=grp.edit_proof(state,record,True)
        d=dict(role=name,policy=p,member=record,prior=state[0].summary,proof=edit['global_path'],group_edit=edit)
        t.submit(t.registry_item('registry_admit',d));state=grp.apply_edit(state,edit)
        need(grp.root_of(state)==t.pd['registry_control']['group_root'] and t.ledger.validator_count==4,'INDUCTIVE_ROOT')
    combined=grp.root_of(state);need(combined['global_registry']['count']==27 and combined['group_registry']['count']==24,'ELIGIBLE_COUNTS')
    rows=[]
    for size in (7,20,4):
        epoch=t.pd['registry_control']['epoch']+1;parent=t.ledger.tip
        reveals={n:secrets.token_hex(32) for n in WITNESSES}
        data=dict(epoch=epoch,size=size,registry=combined,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in reveals.items()},sizing_evidence=codec.digest('group-twenty-sizing-experiment',[size,epoch]))
        t.refuse('more seats than authenticated labels',lambda:t.registry_item('registry_commit',dict(data,size=25)))
        t.submit(t.registry_item('registry_commit',data))
        t.refuse('no redraw',lambda:t.registry_item('registry_commit',data))
        pending=deepcopy(t.pd['registry_control']['pending'])
        t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=epoch,fee=9))))
        need(pending==t.pd['registry_control']['pending'],'PENDING_GROUP_CHANGED')
        withheld={n:t.keys.pop(n) for n in WITNESSES}
        try:
            item=t.registry_item('registry_reveal',dict(epoch=epoch,reveals=reveals))
            need(not set(item['signatures'])&set(WITNESSES),'OPENING_RELAY')
            t.submit(item)
        finally:t.keys.update(withheld)
        seed=seed_of(t.origin,parent,epoch,reveals);params=dict(size=size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        rr,proofs=grp.select(state,**params);members=grp.verify(rr,proofs,minimum_domains=size,**params)
        data=dict(epoch=epoch,proofs=codec.loads(grp.pack(proofs)))
        bad=deepcopy(data);bad['proofs']['rows'][0]['group_rank']+=1
        t.refuse('incorrect selected group rank',lambda:t.registry_item('registry_rotate',bad))
        item=t.registry_item('registry_rotate',data);old=set(t.ledger.state['validators']);oldq=t.ledger.quorum
        selected=set(item['body']['admission']['successor']);incoming=selected-old
        need(len({r['operator']for r in members})==size,'DISTINCT_LABELS')
        if incoming:t.refuse('missing selected entrant consent',lambda:t.ledger.prepare_block([t.registry_item('registry_rotate',data,(sorted(incoming)[0],))]))
        previous=deepcopy(t.ledger.state['accounts']);t.submit(item,interrupt=True);h=t.ledger.height
        need(t.ledger.state['accounts']==previous and set(t.ledger.state['validators'])==selected,'UNCHANGED_PROPERTY')
        rotate=e.read(root/str(h))['block'];need(len(rotate['certificate'])==oldq,'PREDECESSOR_QUORUM')
        t.submit(t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=size,fee=9))),interrupt=True)
        pay=e.read(root/str(t.ledger.height))['block'];need(len(pay['certificate'])==t.ledger.quorum,'PAYMENT_QUORUM')
        rows.append(dict(height=h,previous_active=len(old),prior_quorum=oldq,selected=size,successor_quorum=t.ledger.quorum,payment_height=t.ledger.height,rotation_wire_bytes=len(codec.canonical(rotate)),payment_wire_bytes=len(codec.canonical(pay)),payment_certificate_bytes=len(codec.canonical(pay['certificate'])),unique_operator_labels=len({r['operator']for r in members})))
    need(e.read(root/'8')['receipt']==first,'ORIGINAL_PAYMENT')
    t.replay()
    need(t.ledger.height==46 and [x['selected'] for x in rows]==[7,20,4],'TERMINAL_HEIGHT')
    result=dict(scope='fresh direct signed native R3.18 TEST; common administration; not field consensus round qualification',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,group_root=combined,transitions=rows,refusals=t.failures,supply_atoms=sum(a['balance']for a in t.ledger.state['accounts'].values()),original_receipt_unchanged=True)
    (root/'summary.json').write_bytes(codec.canonical(result));print('TWENTY_NATIVE_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
