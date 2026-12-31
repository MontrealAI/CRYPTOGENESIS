"""Detached replay of fresh direct prefix and actual 32-seat local peer round suffix."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from cryptogenesis import ledger as L
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import leader
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import verify,read
from verify_native_round import need,wire,digest,verify_bundle,ROUND,PACE

def main(root):
    s=read(root/'summary.json')
    need(s['prefix_height']==48 and s['height']==50 and s['bootstrap_peer_count']==32 and s['active_peer_count']==22,'SCOPE')
    # Detached native signatures, balances, group and exact selected rank replay
    # on all 50, without substituting a synthetic peer history.
    native=verify(root,limit=50)
    need(native['height']==s['height'] and native['origin']==s['origin'] and native['tip']==s['tip'],'EXACT_TERMINAL')
    need(native['eligible']==35 and native['operator_labels']==32 and [r['next_count'] for r in native['transitions']]==[7,32],'NATIVE_PREFIX')
    l=RegistryBound(read(root/'bound.json'));peer_seals_checked=0;durable_statuses_checked=0
    for h in range(1,49):
        x=read(root/str(h));need(l.commit(x['block'])==x['receipt'] and l.state==x['state'],'DIRECT_REPLAY')
    need(l.tip==s['prefix_tip'] and l.validator_count==32 and l.quorum==22,'PINNED_PREFIX')
    roster=l.state['validators'];ids=tuple(sorted(roster))
    for n in ids:
        b=read(root/f'bootstrap-{n}.json');need(b==dict(validator=n,received_blocks=48,tip=l.tip,native_store_height=48),'PEER_BOOTSTRAP')
    snap=root/'peer-round-evidence';bs=read(snap/'bootstrap-status.json')
    need(len(bs)==32 and {x['identity'] for x in bs}==set(ids) and len({x['pid'] for x in bs})==32,'BOOTSTRAP_STATUSES')
    pids={x['identity']:x['pid'] for x in bs}
    for v in bs:need(v['initial_height']==v['height']==v['store_height']==48 and v['tip']==l.tip and v['state_root']==l.state_commitment(),'BOOTSTRAP_STATE')
    durable_statuses_checked+=len(bs)
    c=0;refusals=0;rows=[]
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        for h in (49,50):
            seal=read(root/f'seal-{h}.json');a=seal['anchor'];block=seal['native_block'];body=block['body'];bid=digest('block',body);n=seal['proposal']['round']
            expected=dict(chain_id=l.chain_id,height=h,parent=l.tip,epoch=l.state['epoch'],roster=digest('research-round-roster-v1',dict(validators=roster,retired_families=l.state['retired_families'])))
            need(a==expected,'ROUND_CONTEXT')
            p=seal['proposal'];need(p['kind']=='proposal' and p['proposal']==bid and p['validator']==leader(ids,n,h),'LEADER')
            def packet(x,kind):
                nonlocal c
                need(x['kind']==kind and x['validator'] in roster,'PACKET')
                c+=verify_bundle(roster[x['validator']],x['signatures'],PACE+wire({**a,**{k:v for k,v in x.items() if k!='signatures'}}),d)
            packet(p,'proposal');need(len(seal['timeouts'])==n,'TIMEOUT_SEQUENCE')
            for index,packets in enumerate(seal['timeouts']):
                need(len(packets)==22 and len({x['validator'] for x in packets})==22,'TIMEOUT_QUORUM')
                for x in packets:need(x['round']==index,'TIMEOUT_POSITION');packet(x,'timeout')
            def phase(proof,phase,number):
                nonlocal c
                need(proof['round']==number and proof['phase']==phase and proof['proposal']==bid and len(proof['signatures'])==22 and set(proof['signatures'])<=set(roster),'PHASE_QUORUM')
                for who,sig in proof['signatures'].items():c+=verify_bundle(roster[who],sig,ROUND+wire({**a,'round':number,'phase':phase,'proposal':bid}),d)
            if p['prior']!=-1:phase(seal['prior_prevotes'],'prevote',p['prior'])
            else:need(seal['prior_prevotes'] is None,'UNREFERENCED')
            phase(seal['prevotes'],'prevote',n);phase(seal['precommits'],'precommit',n)
            for label in ('anchor','phase','native_quorum'):
                changed=deepcopy(seal)
                if label=='anchor':changed['anchor']['height']+=1
                elif label=='phase':changed['prevotes']['phase']='precommit'
                else:changed['native_block']['certificate'].pop(next(iter(block['certificate'])))
                try:verify_seal(l,changed)
                except (ValueError,L.LedgerError):refusals+=1
                else:raise ValueError('MUTATION_ACCEPTED')
            before=l;l=verify_seal(l,seal);saved=read(root/str(h));need(saved['block']==block and saved['state']==l.state,'PEER_NATIVE_REPLAY')
            peers=read(snap/f'status-{h}.json')
            names=set(ids) if h==49 else set(ids)-set(s['offline'])
            need(len(peers)==len(names) and {x['identity'] for x in peers}==names,'EXACT_PEER_STATUSES')
            for v in peers:
                name=v['identity'];need(v['pid']==pids[name] and v['initial_height']==48 and v['height']==v['store_height']==h and v['tip']==l.tip and v['state_root']==l.state_commitment(),'ACTUAL_STORE_READBACK')
                raw=(snap/f'{h}-{name}.json').read_bytes();z=json.loads(raw);need(wire(z)+b'\n'==raw,'EXACT_PEER_WRITER_NEWLINE');need(z['source']==v['sources'][str(h)] and z['source'] in ('local-quorum','peer-sync'),'SOURCE_READBACK')
                peer=verify_seal(before,z['seal']);need(peer.tip==l.tip and peer.state==l.state,'ALL_PEER_SEALS_MATCH')
                peer_seals_checked+=1;durable_statuses_checked+=1
            rows.append(dict(height=h,round=n,phase_quorum=22,native_quorum=len(block['certificate']),seal_bytes=len(wire(seal)),block_bytes=len(wire(block)),certifiers=sorted(block['certificate'])))
    need(l.tip==s['tip'] and len(s['final'])==22 and len({v['pid'] for v in s['final']})==22,'FINAL_PEERS')
    need(set(rows[-1]['certifiers'])==set(ids)-set(s['offline']),'EXACT_AVAILABLE_QUORUM')
    for v in s['final']:need(v['initial_height']==48 and v['height']==v['store_height']==50 and v['tip']==l.tip and v['state_root']==l.state_commitment(),'PEER_READBACK')
    print(json.dumps(dict(scope=s['scope'],prefix_height=48,peer_heights=[49,50],native=native,rounds=rows,round_signature_components_verified=c,round_bit_mutations_refused=c,extra_mutated_seals_refused=refusals,actual_peer_bootstraps=32,offline=10,final_active_peers=22,all_peer_seals_checked=peer_seals_checked,durable_statuses_checked=durable_statuses_checked,bootstrap_milliseconds=s['bootstrap_milliseconds'],total_authentic_signatures=native['signatures_verified']+c,total_one_bit_mutations_refused=native['one_bit_mutations_refused']+c,supply_atoms=10**18),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
