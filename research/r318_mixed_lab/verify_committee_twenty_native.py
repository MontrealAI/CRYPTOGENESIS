"""Detached verifier for the distinct 46-block native 20-seat TEST history."""
import argparse,json
from pathlib import Path
from verify_registry_group_native import verify,read
from verify_native_round import need,wire
def main(root):
    s=read(root/'summary.json');r=verify(root,limit=s['height'])
    need(s['height']==r['height']==46 and s['tip']==r['tip'] and s['origin']==r['origin'],'terminal exact history')
    need(r['eligible']==27 and r['operator_labels']==24 and [x['next_count'] for x in r['transitions']]==[7,20,4],'exact cohort')
    need([x['prior_q'] for x in r['transitions']]==[3,5,14] and [x['next_q'] for x in r['transitions']]==[5,14,3],'exact quorum')
    for expected,observed in zip(s['transitions'],r['transitions'],strict=True):
        need(expected['height']==observed['height'] and expected['rotation_wire_bytes']==observed['wire_bytes'] and expected['payment_certificate_bytes']==observed['payment_certificate_bytes'],'wire evidence')
        pay=read(root/str(expected['payment_height']))['block'];need(len(pay['certificate'])==observed['next_q'] and len(wire(pay))==expected['payment_wire_bytes'],'exact payment wire')
    block=read(root/'8')['block'];tx=block['body']['transactions'][0]['body']
    need(tx['kind']=='transfer' and tx['actor']=='registryvisitor' and tx['payload']['to']=='registryagent' and tx['payload']['amount']==888,'original signed payment')
    need(r['supply_atoms']==s['supply_atoms']==10**18,'conservation')
    r['scope']='fresh direct signed native 20-validator TEST ceremony, independently verified; common administration, no field consensus round or real operators'
    r['original_payment_atoms']=888; r['native_original_payment_height']=8
    print(json.dumps(r,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
