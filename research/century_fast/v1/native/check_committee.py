"""Audit the retained 49-process command, chain, process overlap and transport counters."""
from pathlib import Path
import json, hashlib, sys
from check_history import check, wire, digest
def audit(root):
    def load(name):return json.loads((root/name).read_bytes())
    s=load('summary.json')
    history=root/'peer-round-evidence'
    prior=load('bound.json')
    roster=set(prior['envelope']['instrument']['genesis']['validators'])
    parent=s['origin']
    check(prior['origin']==parent,'origin')
    sizes=[];post=0
    for h in range(1,67):
        raw=root/str(h)
        if raw.is_dir():
            b=load(f'{h}/block.json'); state=load(f'{h}/state.json'); receipt=load(f'{h}/receipt.json')
        else:
            row=load(str(h));b=row['block'];state=row['state'];receipt=row['receipt']
        body=b['body']
        check(body['chain_id']==s['origin'] and body['height']==h and body['parent_hash']==parent,'ancestry')
        parent=digest('block',body)
        check(receipt['block_hash']==parent and receipt['state_root']==body['state_root'],'receipt')
        check(set(b['certificate'])<=roster and len(b['certificate'])==2*len(roster)//3+1,'quorum')
        check(sum(a['balance'] for a in state['accounts'].values())==10**18,'supply')
        if len(roster)!=len(state['validators']):post=h+1
        if h==post:sizes.append([h,len(roster),len(b['certificate']),len(wire(b['certificate']))])
        roster=set(state['validators'])
    check(parent==s['tip'] and len(roster)==49,'terminal')
    command=root/'intents/66.json'
    check(hashlib.sha256(command.read_bytes()).hexdigest()==s['command_sha256'],'original command')
    check(json.loads(command.read_bytes())['intent']==body['transactions'][0],'intent')
    boot=load('peer-round-evidence/run-1-boot.json')['statuses']
    final=load('peer-round-evidence/run-1-final.json')
    pids={v['identity']:v['pid'] for v in boot}
    check(len(set(pids.values()))==49 and set(pids)==roster,'boot')
    check(len(final)==33 and {v['identity'] for v in final}==roster-set(s['offline']),'online')
    traffic=0
    for v in final:
        who=v['identity'];folder=history/f'66-{who}'
        check(pids[who]==v['pid'] and v['height']==v['store_height']==66 and v['tip']==parent and v['state_root']==body['state_root'],'status')
        proof=json.loads((folder/'native_block.json').read_bytes())
        check(proof['body']==body and set(proof['certificate'])==set(b['certificate']),'same command')
        traffic+=json.loads((folder/'transport.json').read_bytes())['packet_body_bytes']
    return dict(scope='Structural reconstruction of retained local 49-process run, not an independent custody test.',
                origin=s['origin'],tip=parent,blocks=h,boot_pids=len(pids),active=len(final),
                inactive=len(s['offline']),first_proposer_offline=s['initial_proposer'] in s['offline'],
                command_sha256=s['command_sha256'],payment_certificate_samples=sizes,
                final_packet_body_bytes=traffic)
if __name__=='__main__':print(json.dumps(audit(Path(sys.argv[1])),indent=2))
