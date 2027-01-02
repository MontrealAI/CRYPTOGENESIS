"""Detached replay and local continuity evidence audit; no field claims."""
import argparse, json
from pathlib import Path
from cryptogenesis.wallet import read_json
from verify_native_round import verify as verify_native

def need(ok,msg):
    if not ok:raise ValueError(msg)

def verify(root):
    result=verify_native(root)
    report=read_json(root/'summary.json')
    need(result['origin']==report['origin'] and result['tip']==report['tip'] and result['height']==report['height']==11,'SUMMARY_TIP')
    need(report['first_governor']==report['founding_retired']==10,'GOVERNANCE_HANDOFF')
    events=report['events']
    need([x['height'] for x in events]==list(range(1,12)),'EVENT_SEQUENCE')
    need(all(a['tip']==b['tip'] and a['kind']==b['kind'] and a['round']==b['round']
             for a,b in zip(result['results'],events)),'EVENT_CERTIFICATE_MISMATCH')
    need(events[0]['round']>=1 and events[3]['round']>=1,'VIEW_CHANGE_MISSING')
    stable=set(report['uninterrupted_peers'])
    need(len(stable)==2 and all(len({e['pids'][n] for e in events})==1 for n in stable),'CONTINUITY_PID')
    final={s['identity']:s for s in report['final_statuses']}
    sync=report['initial_peer_sync'];rec=report['cold_recovery_peer']
    need(final[sync]['sources']['1']=='peer-sync' and final[sync]['initial_height']==0,'INITIAL_JOIN')
    need(final[rec]['sources']['4']=='peer-sync' and final[rec]['initial_height']==3,'COLD_REJOIN')
    need(len(final)==4 and all(x['height']==x['store_height']==11 and x['tip']==result['tip'] for x in final.values()),'FINAL_AGREEMENT')
    need(len({x['state_root'] for x in final.values()})==1,'FINAL_STATE')
    # The signed prior/predecessor ledgers record the exact governance boundary.
    handoff=read_json(root/'10')['state']['operating']
    need(handoff['first']==handoff['retired']==10 and len(handoff['seats'])==4,'NATIVE_FIRST_G')
    last=read_json(root/'11')['block']['body']['transactions'][0]['body']
    need(last['kind']=='transfer' and last['actor']=='sustainvisitor' and last['payload']['amount']==99,'POST_HANDOFF_TRANSFER')
    need(result['supply_atoms']==report['supply_atoms']==10**18,'CONSERVATION')
    result.update(first_governor=10,founding_retired=10,post_handoff_payment_atoms=99,
                  uninterrupted_local_peer_processes=sorted(stable),initial_sync=sync,cold_recovery=rec,
                  final_peer_agreement=True,local_observation_only=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args()
    print(json.dumps(verify(a.root),indent=2))
