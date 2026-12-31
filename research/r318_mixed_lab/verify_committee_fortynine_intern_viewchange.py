"""Detached verification of retained same-origin persistent 49-peer H66 first-proposer-loss evidence."""
import argparse,json
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from cryptogenesis import codec,ledger as L,wallet
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import leader
from registry_group_native_lab import RegistryBound
from verify_registry_group_native_frames import read,verify
from committee_framed_transport import read_persisted,packet_snapshot
from committee_packet_channels import ChannelReceiver,read_index,publish,channel
from committee_packet_delta import get_group
from committee_seal_frames import pack,unpack
from qualification.distributed_peer import check_packet
from qualification.round_transcript import _Rules
from verify_native_round import need,wire,digest,verify_bundle,ROUND,PACE
def main(root):
    s=wallet.read_json(root/'summary.json');marker=wallet.read_json(root/'prepared.json')
    native=verify(root,limit=66);need(native['eligible']==52 and native['operator_labels']==49 and native['height']==66 and [x['next_count'] for x in native['transitions']]==[7,49],'NATIVE_SCOPE')
    l=RegistryBound(read(root/'bound.json'))
    for h in range(1,66):l.commit(read(root/str(h))['block'])
    ids=tuple(sorted(l.state['validators']));need(l.quorum==33 and len(ids)==49 and l.tip==marker['prefix_tip'] and l.chain_id==marker['origin'],'PREFIX')
    offline=tuple(marker['offline']);online=tuple(n for n in ids if n not in offline)
    need(len(offline)==16 and len(online)==33 and leader(ids,0,66)==marker['initial_proposer'] in offline and leader(ids,1,66)==marker['successor_proposer'] in online,'FIRST_LEADER_LOST')
    raw=(root/'intents/66.json').read_bytes();cmd=codec.loads(raw)
    need(sha256(raw).hexdigest()==marker['command_sha256']==s['command_sha256'] and cmd['parent']==l.tip and cmd['height']==66,'EXACT_COMMAND')
    proposal=l.prepare_block([cmd['intent']],timestamp=cmd['timestamp'])
    _,chosen=read_persisted(root/'framed-seal-66');native_block=chosen['native_block'];need(native_block['body']==proposal,'EXACT_NATIVE_BODY')
    before=l;after=verify_seal(l,chosen,[proposal]);need(after.tip==native['tip']==s['tip'] and after.state==read(root/'66')['state'],'FINAL_NATIVE')
    ev=root/'peer-round-evidence';runs=[]
    for p in sorted(ev.glob('run-*-boot.json')):
        run=int(p.name.split('-')[1]);start=wallet.read_json(ev/f'run-{run}-start.json');b=wallet.read_json(p);rows=b['statuses']
        need(start['command_sha256']==s['command_sha256'] and start['prefix_tip']==before.tip and len(rows)==49 and {x['identity'] for x in rows}==set(ids) and len({x['pid'] for x in rows})==49,'RUN_BOOTSTRAPS')
        for v in rows:
            need(v['initial_height']==65 and v['height']==v['store_height'] and v['height'] in (65,66),'STORE_HEIGHT')
            state=before if v['height']==65 else after
            need(v['tip']==state.tip and v['state_root']==state.state_commitment(),'STORE_STATE')
        runs.append(dict(run=run,bootstrap_only=start['bootstrap_only'],milliseconds=b['milliseconds'],boot_heights=sorted(set(v['height'] for v in rows)),distinct_pids=len({v['pid'] for v in rows})))
    need(runs and runs[-1]['run']==s['run'],'FINAL_RUN')
    bootlast=wallet.read_json(ev/f"run-{s['run']}-boot.json")['statuses'];bootpids={x['identity']:x['pid'] for x in bootlast}
    stop=wallet.read_json(ev/f"run-{s['run']}-offline.json")
    need(set(stop['stopped_pids'])==set(offline) and all(bootpids[n]==pid for n,pid in stop['stopped_pids'].items()) and set(stop['online'])==set(online) and stop['initial_proposer']==marker['initial_proposer'] and stop['successor_proposer']==marker['successor_proposer'],'ACTUAL_STOPPED_PROPOSER')
    final=wallet.read_json(ev/f"run-{s['run']}-final.json");need(len(final)==33 and {x['identity'] for x in final}==set(online) and len({x['pid'] for x in final})==33,'FINAL_STATUSES')
    captured=0;packet_counts=[];packet_bytes=[];packet_rejections=0;transport_stats=[]
    rules=_Rules.from_certified_parent(before,[proposal]);known={rules.proposals[0]:proposal}
    for v in final:
        n=v['identity'];need(v['height']==v['store_height']==66 and v['tip']==after.tip and v['state_root']==after.state_commitment(),'FINAL_STATE')
        rootseal=ev/f'66-{n}';source,seal=read_persisted(rootseal);need(source==v['sources']['66'],'ACTUAL_SEAL_READBACK')
        adv=verify_seal(before,seal,[proposal]);need(adv.tip==after.tip and adv.state==after.state,'ALL_PEER_SEALS')
        need(v['pid']==bootpids[n],'SAME_PROCESS')
        transport_stats.append(wallet.read_json(rootseal/'transport.json'))
        pdir=rootseal/'packets'
        if pdir.exists():
            raw=(pdir/'index.json').read_bytes();rows=read_index(raw);parts={}
            for row in rows:
                name=row['channel'];parts[name]={}
                for d in row['manifest']['packets']:
                    h=d['sha256'];p=pdir/(name+'-'+h+'.json')
                    with p.open('rb') as file:parts[name][h]=file.read(d['bytes']+1)
            def fetch(path,n):
                name,_,p=path.removeprefix('/channels/').partition('/')
                return get_group(parts[name],'/'+p)
            packets=ChannelReceiver().read(raw,fetch)
            need(len(packets)>100,'ACTUAL_OVER_100')
            for p in packets:check_packet(rules,p,known)
            try:packet_snapshot(packets)
            except ValueError:pass
            else:raise ValueError('LEGACY_LOGICAL_COUNT_REFUSAL')
            captured+=1;packet_counts.append(len(packets));packet_bytes.append(sum(len(b) for group in parts.values() for b in group.values()))
            for mutate in ('truncated','altered','empty'):
                def bad(path,n):
                    b=fetch(path,n)
                    return b[:-1] if mutate=='truncated' else b'!'+b[1:] if mutate=='altered' else None
                try:ChannelReceiver().read(raw,bad)
                except ValueError:packet_rejections+=1
                else:raise ValueError('MUTATED_PACKET_CHANNEL_ACCEPTED')
    need(len(transport_stats)==33,'ACTUAL_TRANSPORT_STATS')
    measured={k:sum(v[k] for v in transport_stats) for k in ('packet_body_bytes','packet_requests','unchanged_manifest_polls','unique_cached_packet_bytes','shared_hits','native_authorized_cache_bytes')}
    measured['intern_sweeps']=sum(v['intern_sweeps'] for v in transport_stats)
    measured['interned_references']=sum(v['interned_references'] for v in transport_stats)
    measured['approved_unchanged_checks']=sum(v['approved_unchanged_checks'] for v in transport_stats)
    for v in transport_stats:
        need(v['approved_unchanged_checks']==v['intern_sweeps'] and v['peak_unique_raw_bytes_before_sweep']>=v['peak_unique_raw_bytes_after_sweep']>=0 and 0<=v['max_single_sweep_saved_raw_bytes']<=v['peak_unique_raw_bytes_before_sweep'],'INTERN_COUNTER_SCOPE')
    measured['max_peer_peak_before_sweep_raw_bytes']=max(v['peak_unique_raw_bytes_before_sweep'] for v in transport_stats)
    measured['max_peer_peak_after_sweep_raw_bytes']=max(v['peak_unique_raw_bytes_after_sweep'] for v in transport_stats)
    measured['max_actual_single_peer_sweep_saved_raw_bytes']=max(v['max_single_sweep_saved_raw_bytes'] for v in transport_stats)
    need(measured['intern_sweeps']>0 and measured['interned_references']>0 and measured['max_actual_single_peer_sweep_saved_raw_bytes']>0,'INTERN_ONLY_ACTUALLY_USED')
    measured['max_packet_count']=max(v['max_packet_count'] for v in transport_stats)
    measured['max_channel_count']=max(v['max_channel_count'] for v in transport_stats)
    need(measured['shared_hits']>0 and measured['native_authorized_cache_bytes']>0,'ACTUAL_SHARED_CACHE_USED')
    a=chosen['anchor'];p=chosen['proposal'];n=p['round'];bid=digest('block',proposal);roster=before.state['validators'];count=0
    need(n==1 and p['prior']==-1 and p['validator']==leader(ids,n,66)==marker['successor_proposer'] and p['proposal']==bid and len(chosen['timeouts'])==1 and set(native_block['certificate'])==set(online),'EXACT_SIGNED_VIEW_CHANGE')
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        def packet(x,kind):
            nonlocal count
            need(x['kind']==kind and x['validator'] in roster,'PACKET')
            count+=verify_bundle(roster[x['validator']],x['signatures'],PACE+wire({**a,**{k:v for k,v in x.items() if k!='signatures'}}),d)
        packet(p,'proposal')
        for packets in chosen['timeouts']:
            need(len(packets)==33 and {x['validator'] for x in packets}==set(online),'TIMEOUT_QUORUM')
            for x in packets:need(x['round']==0,'TIMEOUT_ROUND0');packet(x,'timeout')
        def phase(proof,kind):
            nonlocal count
            need(proof['phase']==kind and proof['proposal']==bid and len(proof['signatures'])==33,'PHASE')
            for name,sig in proof['signatures'].items():count+=verify_bundle(roster[name],sig,ROUND+wire({**a,'round':proof['round'],'phase':kind,'proposal':bid}),d)
        if p['prior']!=-1:phase(chosen['prior_prevotes'],'prevote')
        phase(chosen['prevotes'],'prevote');phase(chosen['precommits'],'precommit')
    rejected=0
    for label in ('anchor','phase','native_quorum','missing_timeout','timeout_round','wrong_proposer'):
        changed=deepcopy(chosen)
        if label=='anchor':changed['anchor']['height']+=1
        elif label=='phase':changed['prevotes']['phase']='precommit'
        elif label=='native_quorum':changed['native_block']['certificate'].pop(next(iter(native_block['certificate'])))
        elif label=='missing_timeout':changed['timeouts'][0].pop()
        elif label=='timeout_round':changed['timeouts'][0][0]['round']=1
        else:changed['proposal']['validator']=marker['initial_proposer']
        try:verify_seal(before,changed)
        except (ValueError,L.LedgerError):rejected+=1
        else:raise ValueError('MUTATION_ACCEPTED')
    try:after.prepare_block([cmd['intent']])
    except (ValueError,L.LedgerError):rejected+=1
    else:raise ValueError('DUPLICATE_INTENT_ACCEPTED')
    try:codec.canonical(chosen)
    except codec.CodecError as ex:need('byte limit' in str(ex),'LEGACY_REFUSAL')
    else:raise ValueError('LEGACY_OVERSIZE_EXPECTED')
    manifest,parts=pack(chosen)
    need(unpack(manifest,lambda name,n:parts[name])==chosen and len(manifest)+sum(map(len,parts.values()))==s['framed_bytes'],'FRAME_RECONSTRUCTION')
    # Rehashed semantic mutation still must fail native signature verification.
    frame_rejected=0
    for k in parts:
        def corrupt(name,n):return parts[name][:-1] if name==k else parts[name]
        try:unpack(manifest,corrupt)
        except ValueError:frame_rejected+=1
        else:raise ValueError('TRUNCATED_FRAME_ACCEPTED')
    print(json.dumps(dict(legacy_codec_refusal=s['legacy_refusal'],framed_bytes=s['framed_bytes'],max_component_bytes=s['max_component_bytes'],frame_extra_refusals=frame_rejected,captured_actual_over100_channel_snapshots=captured,packet_counts=packet_counts,packet_bytes=packet_bytes,packet_frame_refusals=packet_rejections,actual_controller_transport_counters=measured,scope=s['scope'],native=native,actual_bootstrap_runs=runs,final_actual_peer_seals=33,final_active_peers=33,native_quorum=len(native_block['certificate']),round=n,initial_proposer=marker['initial_proposer'],successor_proposer=marker['successor_proposer'],stopped_processes=list(offline),timeout_signature_pairs=len(chosen['timeouts'][0]),native_semantic_seal_bytes_unbounded_measurement=len(wire(chosen)),round_signature_components_verified=count,total_authentic_signatures=native['signatures_verified']+count,total_one_bit_mutations_refused=native['one_bit_mutations_refused']+count,extra_rejections=rejected,signed_command_sha256=s['command_sha256'],supply_atoms=s['supply_atoms']),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
