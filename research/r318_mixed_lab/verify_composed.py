"""Detached acceptance verifier plus negative fixtures; no modification of signed history."""
import argparse
from copy import deepcopy
from pathlib import Path
from cryptogenesis import codec, ledger as L
from research.operational_sovereignty.engine import exercise as e
import composed_lab as c

def refuse(label,call,expected):
    try: call()
    except (ValueError,L.LedgerError) as exc:
        c.need(expected in str(exc),f'{label}: unexpected error {exc}')
    else: raise ValueError(f'{label}: unexpected acceptance')
    print('REFUSED',label,flush=True)

def verify(args):
    ledger=c.replay(args.root,args.source,args.origin,args.tip,args.height,args.roster_pin)
    records=[]
    for f in args.root.glob('fresh-accepted-*.json'):
        record=e.read(f)
        c.need(f.name==f"fresh-accepted-{record['nonce']}.json",'FRESHNESS_FILENAME')
        c.need(0<record['claim']['height']<=args.height,'FRESHNESS_HEIGHT_RANGE')
        records.append(record)
    c.need(len(records)==2 and records[0]['claim']==records[1]['claim'],'SAME_HEIGHT_CLAIM')
    # Recreate the actual state at the challenge height for independent negative checks.
    env=e.read(args.root/'origin')
    hledger=c.ComposedLab(env,args.origin,e.manifest(args.source))
    for h in range(1,records[0]['claim']['height']+1):
        hledger.commit(e.read(args.root/str(h))['block'])
    for record in records: c.verify_fresh(hledger,record,record['nonce'])
    first,second=records
    refuse('altered request nonce',lambda:c.verify_fresh(hledger,first,second['nonce']),'FRESHNESS_NONCE_MISMATCH')
    partial=deepcopy(first)
    partial['proof']=dict(list(partial['proof'].items())[:1])
    refuse('single challenge signer',lambda:c.verify_fresh(hledger,partial,first['nonce']),'FRESHNESS_QUORUM')
    wrong=deepcopy(first); wrong['claim']['state']='wrong'
    refuse('altered state commitment',lambda:c.verify_fresh(hledger,wrong,first['nonce']),'FRESHNESS_HEAD_MISMATCH')
    historical=e.read(args.root/f"witness-{first['claim']['height']}")
    wrong=deepcopy(first); wrong['proof']=historical['proof']
    refuse('historical checkpoint signature cannot answer challenge',lambda:c.verify_fresh(hledger,wrong,first['nonce']),'signature')
    tampered=deepcopy(env); tampered['instrument']['checkpoint_policies']['checkpoint1']=deepcopy(tampered['instrument']['checkpoint_policies']['checkpoint2'])
    refuse('altered consensus checkpoint policy',lambda:c.ComposedLab(tampered,args.origin,e.manifest(args.source)),'UNTRUSTED_COMPOSED_LAB')
    print('DETACHED COMPOSED REPLAY VERIFIED',ledger.height,'native certified blocks; same-height challenge pair; 5 negative fixtures',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    p.add_argument('--origin',required=True);p.add_argument('--tip',required=True);p.add_argument('--height',type=int,required=True);p.add_argument('--roster-pin',required=True)
    verify(p.parse_args())
