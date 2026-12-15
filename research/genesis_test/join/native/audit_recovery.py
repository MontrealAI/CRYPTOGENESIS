"""Signer-free historical audit. Authenticate the source and kit digest separately."""
from pathlib import Path
from commission import read, encode, app, sha, check
from check_kit import blocks
from port import replay, archive

def payment(history,rows):
    check(len(rows)==3 and len(rows[-1]['certificate'])>=3)
    a,b,c=rows
    check(a['fees']==9 and b['fees']==14 and c['fees']==9)
    check(len(c['ids'])==len(c['settlements'])==1)
    check(sum(r['ids'].count(c['ids'][0]) for r in rows)==1)
    check(all(sum(x[0] for x in r['accounts'].values())==10000 for r in rows))
    body=history['seals'][-1]['native_block']['body']['transactions'][0]['body']
    sender=body['actor']
    check(body['kind']=='transfer' and sender.startswith('guest-'))
    check(body['payload']==dict(amount=11,fee=9,to='bob'))
    expected={n:list(value) for n,value in b['accounts'].items()}
    check(expected[sender]==[100,0])
    expected[sender]=[80,1]
    expected['bob'][0]+=11
    expected['fees'][0]+=9
    check(c['accounts']==expected)
    prefix={k:(v[:1] if k in ('seals','receipts','checkpoints') else v) for k,v in history.items()}
    return dict(chain=history['chain'],genesis_sha256=sha(encode(history['genesis'])),
        authority=history['pin'],checkpoint_sha256=sha(encode(history['checkpoints'][0])),
        first_cid=blocks(prefix),first_id=a['ids'][0],first_receipt=a['settlements'][0],
        last_cid=blocks(history),last_id=c['ids'][0],last_receipt=c['settlements'][0],
        signatures=len(c['certificate']),debit=20,fee=9,credit=11,nonce_delta=1,settlements=1)

def audit():
    report=read('interruption.json')
    check(app()==report['build'])
    for path,digest in report['sha256'].items():
        check(sha(Path(path).read_bytes())==digest)
    evidence=Path('evidence')
    parity=read(evidence/'parity.json')
    check(set(parity)=={n+'.json' for n in ('native','six','old-browser','browser','transport','terminated')})
    for name,row in parity.items():
        raw=(evidence/name).read_bytes()
        check(row['input_sha256']==sha(raw) and row['match'])
        history=archive(raw)
        result=replay(history)
        check(result==row['result'])
        print(name,len(result['rows']),'certified blocks,',len(result['refusals']),'refusals')
        if name in ['terminated.json','transport.json']:
            actual=payment(history,result['rows'])
            check(actual==report[name[:-5]]['payment'])
            print('One settlement',actual['last_receipt'])
    retry=read(evidence/'retry.json')
    check(retry['initial']==retry['reopened']==report['terminated']['payment']['last_id'])
    halt=read(evidence/'halt.json')
    check(halt['journalRows']>=1 and all(halt[k] for k in ['idle','changed','refused','stopped','noTransport']))
    p=read(evidence/'peers.json')
    check(p['root']['cid']==report['transport']['payment']['last_cid'])
    check(p['cold']['ipfs']>0 and p['isolated']['ipfs']==0)
    check(all(p[k]['settlement']==report['transport']['payment']['last_receipt'] for k in ('initial','isolated','cold')))
    end,start=p['after'],p['after_setup']
    check(end['chunkRx']-start['chunkRx']==p['cold']['ipfs'])
    check(end['selected'][0]['path']=='direct' and end['selected'][0]['received']>start['selected'][0]['received'])
    check(end['signalTx']==start['signalTx'] and end['signalRx']==start['signalRx'])
    print('Offline agreement. Telemetry and operator independence require separate observation.')

if __name__=='__main__':
    audit()
