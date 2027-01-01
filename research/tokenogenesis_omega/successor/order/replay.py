"""Read archived order experiment without any signing input or producer import."""
import json,sys
from pathlib import Path
from hashlib import sha256
from cryptogenesis.codec import digest,canonical
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory,seal_reader

def replay(root,observed):
    assert observed['base']=='e182f87cda44834c68e74d972fd1a9135703f575'
    assert observed['plan']==sha256(Path(__file__).with_name('plan.md').read_bytes()).hexdigest()
    g=read_json(root/'genesis.json')
    assert g['native_asset']==dict(decimals=0,symbol='TEST') and 'financial_authority' not in g
    assert g['native_fees']==dict(transfer=3,registration=3,collector='fees')
    assert g['native_batch']==dict(max_transfers=3,collect_ms=0)
    assert len(g['validators'])==4 and len(observed['rows'])==6 and observed['heights']==12
    read=seal_reader(root/'seals')
    history=NativeHistory(g,observed['chain'],read)
    l,blocks=history.advance(12,observed['tip'])
    assert l.state_commitment()==observed['root'] and l.quorum==3
    users=['user-'+str(i) for i in range(6)]
    balances={n:120 for n in users}
    balances.update(receiver=0,fees=0)
    assert balances=={n:v['balance'] for n,v in g['accounts'].items()}
    accepted=set()
    by_size={}
    commits=[]
    for t,row in enumerate(observed['rows']):
        pair=blocks[2*t:2*t+2]
        txs=[]
        for j,block in enumerate(pair):
            assert len(block['certificate'])==3
            tx=block['body']['transactions']
            assert len(tx)==3
            m=row['measure'][j]
            assert m['seal_bytes']==len(canonical(read(2*t+j+1)))
            assert m['packet_bytes']==sum(len(canonical(e)) for e in tx)
            for e in tx:
                b=e['body']; n=b['actor']; i=users.index(n)
                assert b['kind']=='transfer' and b['chain_id']==l.chain_id
                amount=(1,4,10)[i//2]
                assert b['payload']==dict(to='receiver',amount=amount,fee=3)
                marker=(n,b['nonce'])
                assert marker not in accepted
                accepted.add(marker)
                balances[n]-=amount+3;balances['receiver']+=amount;balances['fees']+=3
                assert balances[n]>=0
                d=by_size.setdefault(amount,dict(count=0,bytes=0,first=0,fee=0))
                for k,v in zip(('count','bytes','first','fee'),(1,len(canonical(e)),int(j==0),3)):d[k]+=v
                txs.append(e)
        owners=[users.index(e['body']['actor']) for e in txs]
        assert sorted(owners)==list(range(6))
        order=sorted(range(6),key=lambda j:digest('unified-live-transfer-v1',txs[j]))
        expected=dict(native=[owners[i] for i in order[:3]],fifo=[0,1,2],
                      rotate=[i for i in range(6) if (i+t)%2==0])
        assert expected==row['choices']
        assert row['arm']==('native','fifo','rotate')[t%3] and owners[:3]==expected[row['arm']]
        assert owners[3:]==[owners[i] for i in order if i>=3]
        commits.append(owners)
    assert len(accepted)==36 and balances=={n:v['balance'] for n,v in l.state['accounts'].items()}
    assert sum(balances.values())==720 and balances['fees']==108 and balances['receiver']==180
    return dict(status='PASS',heights=len(blocks),transfers=len(accepted),by_size=by_size,
                balances=balances,orders=commits,chain=l.chain_id,tip=l.tip,root=l.state_commitment())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(replay(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes())),sort_keys=True,indent=2))
