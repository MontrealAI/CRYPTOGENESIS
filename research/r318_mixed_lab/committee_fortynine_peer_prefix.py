"""Fresh direct H65 prefix for exact existing 49-seat native component TEST profile."""
from committee_thirtytwo_peer_v2 import *
import secrets
from copy import deepcopy
import group_counted_committee as grp
from committee_record_frames import read_record,write_record
from century_lab import date_of
from sovereign_compute import native
class FramedRegistryTrial(RegistryTrial):
    def submit(self,item,interrupt=False,**kw):
        h=self.ledger.height+1;body=self.ledger.prepare_block([item])
        roster=sorted(self.ledger.state['validators'])
        cert={n:wallet.sign_message(self.crypto,self.keys[n],self.ledger.finality_message(body)) for n in roster[:self.ledger.quorum]}
        if interrupt:
            short=dict(body=body,certificate=dict(list(cert.items())[:-1]))
            self.refuse('native subquorum rejected',lambda:self.ledger.commit(short))
        block=dict(body=body,certificate=cert);codec.canonical(block)
        receipt=self.ledger.commit(block);state=self.ledger.state
        need(sum(a['balance'] for a in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
        need(state['operating']['first'] is None or state['operating']['retired'] is not None,'FOUNDING_NOT_RETIRED')
        record=dict(block=block,receipt=receipt,state=state)
        write_record(self.root/str(h),record)
        self.events.append(dict(height=h,utc=state['operating']['clock'],action=item['body'].get('action',item['body']['kind']),certifiers=list(cert),tip=self.ledger.tip,revision=state['operating']['revision'],roster=sorted(state['validators']),recovery=state['operating']['coverage']))
        print('CERTIFIED_COMPONENT_RECORD',h,date_of(state['operating']['clock']),self.events[-1]['action'],flush=True)
        return receipt
    def replay(self):
        from registry_group_native_lab import RegistryBound
        l=RegistryBound(self.bound)
        for h in range(1,self.ledger.height+1):
            row=read_record(self.root/str(h));receipt=l.commit(row['block'])
            need(receipt==row['receipt'] and l.state==row['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def prefix(root,source):
    t=FramedRegistryTrial(root,e.manifest(source));t.utc=utc(2027)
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
