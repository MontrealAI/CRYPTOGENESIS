"""Fresh direct H65 prefix for exact existing 49-seat native component TEST profile."""
from committee_thirtytwo_peer_v2 import *
import secrets
from copy import deepcopy
import group_counted_committee as grp
def prefix(root,source):
    t=RegistryTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.do('owner',dict(ref='fresh-peer-fortynine-fund',recipient='provider',amount=10000000,fee=9))
    for name in ('registryvisitor','registryagent'):
        p=t.new(name);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=1000000,fee=14,policy=p)),name))
    for i in range(1,5):e.add(t,i,ready=i==4)
    t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=888,fee=9))))
    state=grp.build([r['member'] for r in t.pd['registry_control']['rows'].values()])
    for i in range(5,53):
        name='v'+str(i);p=t.new(name);record=record_for(name,p);edit=grp.edit_proof(state,record,True)
        t.submit(t.registry_item('registry_admit',dict(role=name,policy=p,member=record,prior=state[0].summary,proof=edit['global_path'],group_edit=edit)))
        state=grp.apply_edit(state,edit)
    combined=grp.root_of(state);need(combined['global_registry']['count']==52 and combined['group_registry']['count']==49,'REGISTRY_COUNTS')
    for size in (7,49):
        epoch=t.pd['registry_control']['epoch']+1;parent=t.ledger.tip
        reveals={n:secrets.token_hex(32) for n in WITNESSES}
        t.submit(t.registry_item('registry_commit',dict(epoch=epoch,size=size,registry=combined,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in reveals.items()},sizing_evidence=codec.digest('peer-fortynine-candidate',[size,epoch]))))
        pending=deepcopy(t.pd['registry_control']['pending'])
        t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=epoch,fee=9))))
        need(t.pd['registry_control']['pending']==pending,'PENDING_MUTATED')
        withheld={n:t.keys.pop(n) for n in WITNESSES}
        try:t.submit(t.registry_item('registry_reveal',dict(epoch=epoch,reveals=reveals)))
        finally:t.keys.update(withheld)
        seed=seed_of(t.origin,parent,epoch,reveals)
        params=dict(size=size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        rr,proofs=grp.select(state,**params);need(len(grp.verify(rr,proofs,minimum_domains=size,**params))==size,'GROUP_SELECTION')
        t.submit(t.registry_item('registry_rotate',dict(epoch=epoch,proofs=codec.loads(grp.pack(proofs)))),interrupt=True)
        if size==7:t.submit(t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=7,fee=9))),interrupt=True)
    need(t.ledger.height==65 and t.ledger.validator_count==49,'PREFIX_EXPECTED_HEIGHT')
    t.replay();print('DIRECT_PREFIX_CERTIFIED',t.ledger.height,t.ledger.tip,flush=True)
    return t
