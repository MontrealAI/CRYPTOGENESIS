"""Detached original H66 rejoin verification; only public signed native artifacts."""
import argparse,json
from pathlib import Path
from hashlib import sha256
from cryptogenesis import codec,wallet
from qualification.chained_peer import verify_seal
from registry_group_native_lab import RegistryBound
from committee_record_frames import read_record as read
from committee_framed_transport import read_persisted,need,hashof

def main(root):
    marker=wallet.read_json(root/'prepared.json');r=root/'framed-rejoin-evidence'
    start=wallet.read_json(r/'start.json');boot=wallet.read_json(r/'boot.json');final=wallet.read_json(r/'final.json');summary=wallet.read_json(r/'summary.json')
    b=RegistryBound(read(root/'bound.json'))
    for h in range(1,66):b.commit(read(root/str(h))['block'])
    _,original=read_persisted(root/'framed-seal-66');s=verify_seal(b,original)
    need(s.state==read(root/'66')['state'] and start['origin']==b.chain_id==summary['origin'] and start['prefix_tip']==b.tip and start['final_tip']==s.tip==summary['tip'],'EXACT_HISTORY')
    need(hashof((root/'intents/66.json').read_bytes())==start['original_command_sha256']==marker['command_sha256']==summary['original_command_sha256'],'EXACT_COMMAND')
    ids=set(b.state['validators']);offline=set(marker['offline']);online=ids-offline
    need(len(offline)==16 and len(online)==33,'ROSTER')
    rows={x['identity']:x for x in boot['statuses']};after={x['identity']:x for x in final}
    need(len(boot['statuses'])==len(final)==len(rows)==len(after)==49 and set(rows)==set(after)==ids and len({x['pid'] for x in rows.values()})==49,'ACTUAL_STORE_READBACKS')
    sources={}
    for n in sorted(ids):
        x=rows[n];y=after[n];before=b if n in offline else s
        need(x['height']==x['store_height']==before.height and x['tip']==before.tip and x['state_root']==before.state_commitment(),'COLD_BOOT')
        need(y['height']==y['store_height']==66 and y['tip']==s.tip and y['state_root']==s.state_commitment() and x['pid']==y['pid'],'FINAL_STATE')
        p=(r if n in offline else root/'peer-round-evidence')/f'66-{n}'
        source,seal=read_persisted(p);need(source==('peer-sync' if n in offline else 'local-quorum')==y['sources']['66'],'EXACT_SOURCE')
        restored=verify_seal(b,seal);need(restored.state==s.state and restored.tip==s.tip and seal['native_block']==original['native_block'],'EXACT_ORIGINAL_NATIVE_BLOCK')
        if n in online:
            need({f.name:hashof(f.read_bytes()) for f in p.glob('*.json') if f.name!='transport.json'}==start['original_seal_hashes'][n],'UNCHANGED_ORIGINAL_SEAL')
        sources[source]=sources.get(source,0)+1
    try:s.prepare_block([codec.loads((root/'intents/66.json').read_bytes())['intent']])
    except ValueError:duplicate_refused=True
    else:raise ValueError('DUPLICATE_ACCEPTED')
    need(summary['new_round_journals']==0 and summary['actual_peer_sync']==16 and summary['unchanged_original_seals']==33,'CONTROLLER_OBSERVATIONS')
    print(json.dumps(dict(scope='detached replay of actual restart and sixteen framed peer-sync readbacks; common administration',origin=b.chain_id,tip=s.tip,bootstrap_milliseconds=boot['milliseconds'],cold_reopened_h66=33,cold_reopened_h65=16,final_store_readbacks=49,source_counts=sources,independently_verified_exact_native_block=49,original_seal_hashes_checked=33,duplicate_original_intent_refused=duplicate_refused,controller_reported_new_round_journals=0,supply_atoms=sum(v['balance'] for v in s.state['accounts'].values())),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
