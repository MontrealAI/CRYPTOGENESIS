"""Detached verification of retained same-origin persistent 32-peer H49 first-proposer-loss evidence."""
import argparse,json
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from cryptogenesis import codec,ledger as L,wallet
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import leader
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import read,verify
from committee_framed_transport import read_persisted,decode_snapshot,packet_snapshot
from committee_seal_frames import pack,unpack
from qualification.distributed_peer import check_packet
from qualification.round_transcript import _Rules
from verify_native_round import need,wire,digest,verify_bundle,ROUND,PACE
def main(root):
    s=wallet.read_json(root/'summary.json');marker=wallet.read_json(root/'prepared.json')
    native=verify(root,limit=49);need(native['eligible']==35 and native['operator_labels']==32 and native['height']==49 and [x['next_count'] for x in native['transitions']]==[7,32],'NATIVE_SCOPE')
    l=RegistryBound(read(root/'bound.json'))
    for h in range(1,49):l.commit(read(root/str(h))['block'])
    ids=tuple(sorted(l.state['validators']));need(l.quorum==22 and len(ids)==32 and l.tip==marker['prefix_tip'] and l.chain_id==marker['origin'],'PREFIX')
    offline=tuple(marker['offline']);online=tuple(n for n in ids if n not in offline)
    need(len(offline)==10 and len(online)==22 and leader(ids,0,49)==marker['initial_proposer'] in offline and leader(ids,1,49)==marker['successor_proposer'] in online,'FIRST_LEADER_LOST')
    raw=(root/'intents/49.json').read_bytes();cmd=codec.loads(raw)
    need(sha256(raw).hexdigest()==marker['command_sha256']==s['command_sha256'] and cmd['parent']==l.tip and cmd['height']==49,'EXACT_COMMAND')
    proposal=l.prepare_block([cmd['intent']],timestamp=cmd['timestamp'])
    _,chosen=read_persisted(root/'framed-seal-49');native_block=chosen['native_block'];need(native_block['body']==proposal,'EXACT_NATIVE_BODY')
    before=l;after=verify_seal(l,chosen,[proposal]);need(after.tip==native['tip']==s['tip'] and after.state==read(root/'49')['state'],'FINAL_NATIVE')
    ev=root/'peer-round-evidence';runs=[]
    for p in sorted(ev.glob('run-*-boot.json')):
        run=int(p.name.split('-')[1]);start=wallet.read_json(ev/f'run-{run}-start.json');b=wallet.read_json(p);rows=b['statuses']
        need(start['command_sha256']==s['command_sha256'] and start['prefix_tip']==before.tip and len(rows)==32 and {x['identity'] for x in rows}==set(ids) and len({x['pid'] for x in rows})==32,'RUN_BOOTSTRAPS')
        for v in rows:
            need(v['initial_height']==48 and v['height']==v['store_height'] and v['height'] in (48,49),'STORE_HEIGHT')
            state=before if v['height']==48 else after
            need(v['tip']==state.tip and v['state_root']==state.state_commitment(),'STORE_STATE')
        runs.append(dict(run=run,bootstrap_only=start['bootstrap_only'],milliseconds=b['milliseconds'],boot_heights=sorted(set(v['height'] for v in rows)),distinct_pids=len({v['pid'] for v in rows})))
    need(runs and runs[-1]['run']==s['run'],'FINAL_RUN')
    bootlast=wallet.read_json(ev/f"run-{s['run']}-boot.json")['statuses'];bootpids={x['identity']:x['pid'] for x in bootlast}
    stop=wallet.read_json(ev/f"run-{s['run']}-offline.json")
    need(set(stop['stopped_pids'])==set(offline) and all(bootpids[n]==pid for n,pid in stop['stopped_pids'].items()) and set(stop['online'])==set(online) and stop['initial_proposer']==marker['initial_proposer'] and stop['successor_proposer']==marker['successor_proposer'],'ACTUAL_STOPPED_PROPOSER')
    final=wallet.read_json(ev/f"run-{s['run']}-final.json");need(len(final)==22 and {x['identity'] for x in final}==set(online) and len({x['pid'] for x in final})==22,'FINAL_STATUSES')
    captured=0;packet_counts=[];packet_bytes=[];packet_rejections=0
    rules=_Rules.from_certified_parent(before,[proposal]);known={rules.proposals[0]:proposal}
    for v in final:
        n=v['identity'];need(v['height']==v['store_height']==49 and v['tip']==after.tip and v['state_root']==after.state_commitment(),'FINAL_STATE')
        rootseal=ev/f'49-{n}';source,seal=read_persisted(rootseal);need(source==v['sources']['49'],'ACTUAL_SEAL_READBACK')
        adv=verify_seal(before,seal,[proposal]);need(adv.tip==after.tip and adv.state==after.state,'ALL_PEER_SEALS')
        need(v['pid']==bootpids[n],'SAME_PROCESS')
        pdir=rootseal/'packets'
        if pdir.exists():
            raw=(pdir/'manifest.json').read_bytes()
            def fetch(h,n):
                with (pdir/(h+'.json')).open('rb') as f:return f.read(n+1)
            packets=decode_snapshot(raw,fetch);desc=codec.loads(raw)
            need(len(desc['batches'])>1,'MULTI_BATCH')
            for p in packets:check_packet(rules,p,known)
            try:codec.canonical(packets)
            except codec.CodecError:pass
            else:raise ValueError('LEGACY_PACKET_OVERFLOW_NOT_REPRODUCED')
            captured+=1;packet_counts.append(len(packets));packet_bytes.append(sum(x['bytes'] for x in desc['batches']))
            for mutate in ('truncated','altered','wrong_count'):
                altered=codec.canonical(dict(desc,count=desc['count']-1)) if mutate=='wrong_count' else raw
                def bad(h,n):
                    b=fetch(h,n)
                    return b[:-1] if mutate=='truncated' else b'!'+b[1:] if mutate=='altered' else b
                try:decode_snapshot(altered,bad)
                except ValueError:packet_rejections+=1
                else:raise ValueError('MUTATED_PACKET_FRAME_ACCEPTED')
    a=chosen['anchor'];p=chosen['proposal'];n=p['round'];bid=digest('block',proposal);roster=before.state['validators'];count=0
    need(n==1 and p['prior']==-1 and p['validator']==leader(ids,n,49)==marker['successor_proposer'] and p['proposal']==bid and len(chosen['timeouts'])==1 and set(native_block['certificate'])==set(online),'EXACT_SIGNED_VIEW_CHANGE')
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        def packet(x,kind):
            nonlocal count
            need(x['kind']==kind and x['validator'] in roster,'PACKET')
            count+=verify_bundle(roster[x['validator']],x['signatures'],PACE+wire({**a,**{k:v for k,v in x.items() if k!='signatures'}}),d)
        packet(p,'proposal')
        for packets in chosen['timeouts']:
            need(len(packets)==22 and {x['validator'] for x in packets}==set(online),'TIMEOUT_QUORUM')
            for x in packets:need(x['round']==0,'TIMEOUT_ROUND0');packet(x,'timeout')
        def phase(proof,kind):
            nonlocal count
            need(proof['phase']==kind and proof['proposal']==bid and len(proof['signatures'])==22,'PHASE')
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
    print(json.dumps(dict(legacy_codec_refusal=s['legacy_refusal'],framed_bytes=s['framed_bytes'],max_component_bytes=s['max_component_bytes'],frame_extra_refusals=frame_rejected,captured_multibatch_snapshots=captured,packet_counts=packet_counts,packet_bytes=packet_bytes,packet_frame_refusals=packet_rejections,scope=s['scope'],native=native,actual_bootstrap_runs=runs,final_actual_peer_seals=22,final_active_peers=22,native_quorum=len(native_block['certificate']),round=n,initial_proposer=marker['initial_proposer'],successor_proposer=marker['successor_proposer'],stopped_processes=list(offline),timeout_signature_pairs=len(chosen['timeouts'][0]),native_semantic_seal_bytes_unbounded_measurement=len(wire(chosen)),round_signature_components_verified=count,total_authentic_signatures=native['signatures_verified']+count,total_one_bit_mutations_refused=native['one_bit_mutations_refused']+count,extra_rejections=rejected,signed_command_sha256=s['command_sha256'],supply_atoms=s['supply_atoms']),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
