"""Detached replay of fresh direct prefix and actual 20-seat local peer round suffix."""
import argparse,json,ast,re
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
    # Exact preserved signed records and producer log; summary serialization failed.
    # Reconstruct only values directly observed, never invent final PID/state files.
    log=(root.parent/'native-twenty-peer-v2.log').read_text()
    m=re.search(r'^DIRECT_PREFIX_CERTIFIED 36 (\S+)$',log,re.M);need(m is not None,'PREFIX_LOG')
    boot=re.search(r'^PEER_BOOTSTRAP_COMPLETE 20 ([0-9.]+)$',log,re.M);need(boot is not None,'BOOTSTRAP_LOG')
    events={}
    for h,n,roles in re.findall(r'^SUSTAINED_CERTIFIED (37|38) transfer round (\d+) (\([^\n]+\))$',log,re.M):
        need(int(h) not in events,'DUPLICATE_EVENT')
        events[int(h)]=dict(round=int(n),participants=ast.literal_eval(roles))
    need(set(events)=={37,38} and len(set(events[37]['participants']))==20 and len(set(events[38]['participants']))==14,'ACTUAL_CONTROLLER_LOG')
    need('CodecError: unsupported JSON value type' in log and not (root/'summary.json').exists(),'ORIGINAL_PACKAGING_FAILURE')
    s=dict(prefix_height=36,height=38,bootstrap_peer_count=20,active_peer_count=14,prefix_tip=m.group(1),bootstrap_seconds_reported=boot.group(1),origin=read(root/'bound.json')['origin'],tip=digest('block',read(root/'38')['block']['body']),offline=sorted(set(events[37]['participants'])-set(events[38]['participants'])),scope='fresh direct native prefix H1-H36; actual 20 local peer processes H37 and 14 H38; common administration. Final controller summary failed JSON float encoding; signed blocks, seals, bootstrap records and observed participant log preserved, final per-peer status/PID summary not retained')
    # Detached native signatures, balances, group and exact selected rank replay
    # on all 38, without substituting a synthetic peer history.
    native=verify(root,limit=38)
    need(native['height']==s['height'] and native['origin']==s['origin'] and native['tip']==s['tip'],'EXACT_TERMINAL')
    need(native['eligible']==23 and native['operator_labels']==20 and [r['next_count'] for r in native['transitions']]==[7,20],'NATIVE_PREFIX')
    l=RegistryBound(read(root/'bound.json'))
    for h in range(1,37):
        x=read(root/str(h));need(l.commit(x['block'])==x['receipt'] and l.state==x['state'],'DIRECT_REPLAY')
    need(l.tip==s['prefix_tip'] and l.validator_count==20 and l.quorum==14,'PINNED_PREFIX')
    roster=l.state['validators'];ids=tuple(sorted(roster))
    for n in ids:
        b=read(root/f'bootstrap-{n}.json');need(b==dict(validator=n,received_blocks=36,tip=l.tip,native_store_height=36),'PEER_BOOTSTRAP')
    c=0;refusals=0;rows=[]
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        for h in (37,38):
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
                need(len(packets)==14 and len({x['validator'] for x in packets})==14,'TIMEOUT_QUORUM')
                for x in packets:need(x['round']==index,'TIMEOUT_POSITION');packet(x,'timeout')
            def phase(proof,phase,number):
                nonlocal c
                need(proof['round']==number and proof['phase']==phase and proof['proposal']==bid and len(proof['signatures'])==14 and set(proof['signatures'])<=set(roster),'PHASE_QUORUM')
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
            l=verify_seal(l,seal);saved=read(root/str(h));need(saved['block']==block and saved['state']==l.state,'PEER_NATIVE_REPLAY')
            rows.append(dict(height=h,round=n,phase_quorum=14,native_quorum=len(block['certificate']),seal_bytes=len(wire(seal)),block_bytes=len(wire(block)),certifiers=sorted(block['certificate'])))
    need(l.tip==s['tip'] and set(events[37]['participants'])==set(ids) and set(events[38]['participants'])<=set(ids),'CONTROLLER_PARTICIPANTS')
    need(set(rows[-1]['certifiers'])==set(ids)-set(s['offline']),'EXACT_AVAILABLE_QUORUM')
    need(set(rows[-1]['certifiers'])==set(events[38]['participants']),'CERTIFIER_LOG_AGREEMENT')
    print(json.dumps(dict(scope=s['scope'],prefix_height=36,peer_heights=[37,38],native=native,rounds=rows,round_signature_components_verified=c,round_bit_mutations_refused=c,extra_mutated_seals_refused=refusals,actual_peer_bootstraps=20,offline=6,logged_final_active_peers=14,bootstrap_seconds_reported=s['bootstrap_seconds_reported'],original_summary_serialization_failed=True,final_pid_and_state_report_retained=False,total_authentic_signatures=native['signatures_verified']+c,total_one_bit_mutations_refused=native['one_bit_mutations_refused']+c,supply_atoms=10**18),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
