"""Detached verification of retained same-origin persistent 32-peer H49 evidence."""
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
from verify_native_round import need,wire,digest,verify_bundle,ROUND,PACE
def main(root):
    s=wallet.read_json(root/'summary.json');marker=wallet.read_json(root/'prepared.json')
    native=verify(root,limit=49);need(native['eligible']==35 and native['operator_labels']==32 and native['height']==49 and [x['next_count'] for x in native['transitions']]==[7,32],'NATIVE_SCOPE')
    l=RegistryBound(read(root/'bound.json'))
    for h in range(1,49):l.commit(read(root/str(h))['block'])
    ids=tuple(sorted(l.state['validators']));need(l.quorum==22 and len(ids)==32 and l.tip==marker['prefix_tip'] and l.chain_id==marker['origin'],'PREFIX')
    raw=(root/'intents/49.json').read_bytes();cmd=codec.loads(raw)
    need(sha256(raw).hexdigest()==marker['command_sha256']==s['command_sha256'] and cmd['parent']==l.tip and cmd['height']==49,'EXACT_COMMAND')
    proposal=l.prepare_block([cmd['intent']],timestamp=cmd['timestamp'])
    chosen=read(root/'seal-49.json');native_block=chosen['native_block'];need(native_block['body']==proposal,'EXACT_NATIVE_BODY')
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
    final=wallet.read_json(ev/f"run-{s['run']}-final.json");need(len(final)==32 and {x['identity'] for x in final}==set(ids) and len({x['pid'] for x in final})==32,'FINAL_STATUSES')
    for v in final:
        n=v['identity'];need(v['height']==v['store_height']==49 and v['tip']==after.tip and v['state_root']==after.state_commitment(),'FINAL_STATE')
        z=(ev/f'49-{n}.json').read_bytes();x=codec.loads(z);need(wire(x)+b'\n'==z and x['source']==v['sources']['49'],'ACTUAL_SEAL_READBACK')
        adv=verify_seal(before,x['seal'],[proposal]);need(adv.tip==after.tip and adv.state==after.state,'ALL_PEER_SEALS')
    a=chosen['anchor'];p=chosen['proposal'];n=p['round'];bid=digest('block',proposal);roster=before.state['validators'];count=0
    need(p['validator']==leader(ids,n,49) and p['proposal']==bid,'SIGNED_LEADER')
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        def packet(x,kind):
            nonlocal count
            need(x['kind']==kind and x['validator'] in roster,'PACKET')
            count+=verify_bundle(roster[x['validator']],x['signatures'],PACE+wire({**a,**{k:v for k,v in x.items() if k!='signatures'}}),d)
        packet(p,'proposal')
        for packets in chosen['timeouts']:
            need(len(packets)==22 and len({x['validator'] for x in packets})==22,'TIMEOUT_QUORUM')
            for x in packets:packet(x,'timeout')
        def phase(proof,kind):
            nonlocal count
            need(proof['phase']==kind and proof['proposal']==bid and len(proof['signatures'])==22,'PHASE')
            for name,sig in proof['signatures'].items():count+=verify_bundle(roster[name],sig,ROUND+wire({**a,'round':proof['round'],'phase':kind,'proposal':bid}),d)
        if p['prior']!=-1:phase(chosen['prior_prevotes'],'prevote')
        phase(chosen['prevotes'],'prevote');phase(chosen['precommits'],'precommit')
    rejected=0
    for label in ('anchor','phase','native_quorum'):
        changed=deepcopy(chosen)
        if label=='anchor':changed['anchor']['height']+=1
        elif label=='phase':changed['prevotes']['phase']='precommit'
        else:changed['native_block']['certificate'].pop(next(iter(native_block['certificate'])))
        try:verify_seal(before,changed)
        except (ValueError,L.LedgerError):rejected+=1
        else:raise ValueError('MUTATION_ACCEPTED')
    try:after.prepare_block([cmd['intent']])
    except (ValueError,L.LedgerError):rejected+=1
    else:raise ValueError('DUPLICATE_INTENT_ACCEPTED')
    print(json.dumps(dict(scope=s['scope'],native=native,actual_bootstrap_runs=runs,final_actual_peer_seals=32,final_active_peers=32,native_quorum=len(native_block['certificate']),round=n,seal_bytes=len(wire(chosen)),round_signature_components_verified=count,total_authentic_signatures=native['signatures_verified']+count,total_one_bit_mutations_refused=native['one_bit_mutations_refused']+count,extra_rejections=rejected,signed_command_sha256=s['command_sha256'],supply_atoms=s['supply_atoms']),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
