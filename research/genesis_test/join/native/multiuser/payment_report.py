"""Signer-free review of an arbitrary account or transfer on a pinned JOIN-1 TEST history.
Only certified history is evidence. A missing ID means unknown at this head.
"""
import argparse, json, re
from pathlib import Path
import port
from inspect_chain import raw_cid, require
from qualification.unified_rules import StandardNativeLedger

def report(directory,root,anchor,*,account=None,txid=None,tip=None,budget=64<<20):
    require(0<budget<=256<<20,'invalid local byte budget')
    require(txid is None or re.fullmatch('[a-f0-9]{64}',txid),'invalid transaction ID')
    seen=set()
    def get(k):
        nonlocal budget
        require(type(k) is str and re.fullmatch('bafkrei[a-z2-7]{52}',k),'invalid block reference')
        with (directory/k).open('rb') as f:
            raw=f.read(min(1048577,budget+1))
        require(0<len(raw)<=min(1048576,budget) and raw_cid(raw)==k,'bad or over-budget raw block')
        budget-=len(raw)
        seen.add(k)
        return raw.decode('utf-8')
    m=json.loads(get(root))
    require(m['schema']=='join-native-history-1','manifest schema')
    fields=['seals','checkpoints','receipts']
    require(all(type(m[k])==list for k in fields),'bad manifest lists')
    height=len(m['seals'])
    require(1<=anchor['height']<=height and all(len(m[k])==height for k in fields),'missing history')
    parts={'profile':get(m['profile'])}
    for k in fields:parts[k]=[get(c) for c in m[k]]
    data=port.decode_parts(parts)
    g=data['genesis']
    require(g['native_asset']['symbol']=='TEST' and g['launch_profile']=='pq-only-valueless-v1' and
            g['round_protocol']=='standard-dual-pq-rounds-v2','unexpected TEST profile')
    require(data['chain']==anchor['chain'] and data['pin']==anchor['pin'],'chain or authority mismatch')
    h=anchor['height']-1
    require(port.digest(data['checkpoints'][h])==anchor['head'],'untrusted checkpoint')
    ledger,_,rows=port.replay(data,False,recover=True)
    require(rows[h]['receipt']['block_hash']==anchor['tip'] and len(rows)==height,'incorrect branch')
    require(tip is None or ledger.tip==tip,'wrong requested head')
    if account is not None:require(account in rows[-1]['accounts'],'account absent at supplied head')
    initial=StandardNativeLedger(g,port.c)
    before={name:[row['balance'],row['nonce']]for name,row in initial.state['accounts'].items()}
    activity=[]
    for i,row in enumerate(rows):
        block=data['seals'][i]['native_block']
        body=block['body']
        for j,entry in enumerate(body['transactions']):
            t=entry['body']
            if t['kind'] not in ('transfer','sponsor_account'):continue
            p=t['payload']
            sender=t['actor']
            dest=p['account'] if t['kind']=='sponsor_account' else p['to']
            marker=row['ids'][j]
            if txid is not None and marker!=txid:continue
            if account is not None and account not in (sender,dest):continue
            activity.append(dict(height=i+1,kind=t['kind'],id=marker,nonce=t['nonce'],amount=p['amount'],
                fee=p['fee'],sender=sender,recipient=dest,signatures=len(row['certificate']),
                receiptCID=m['receipts'][i],settlement=row['settlements'][j],status='Finalized',
                senderBeforeBlock=before.get(sender),senderAfterBlock=row['accounts'].get(sender),
                recipientBeforeBlock=before.get(dest),recipientAfterBlock=row['accounts'].get(dest)))
        before=row['accounts']
    if txid is not None and activity:
        require(len(activity)==1,'ambiguous transaction')
        if activity[0]['kind']=='transfer' and anchor['height']==1:
            proof=port.payment_receipt(parts,anchor,txid)
            require(proof['settlement']==activity[0]['settlement'],'different transfer receipt')
    return dict(chain=ledger.chain_id,tip=ledger.tip,height=height,root=root,rawBlocks=len(seen),
                account=account,balanceAndNonce=before.get(account),activity=activity,
                observed='verified history' if txid is None else ('Finalized' if activity else 'unknown at supplied head'),
                liveQuorum='unobserved')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('root')
    ap.add_argument('trusted_anchor',type=Path)
    ap.add_argument('--account')
    ap.add_argument('--transaction')
    ap.add_argument('--trusted-tip')
    ap.add_argument('--budget-mib',type=int,default=64)
    args=ap.parse_args()
    print(json.dumps(report(args.directory,args.root,json.loads(args.trusted_anchor.read_bytes()),
                            account=args.account,txid=args.transaction,tip=args.trusted_tip,budget=args.budget_mib<<20),indent=2))
