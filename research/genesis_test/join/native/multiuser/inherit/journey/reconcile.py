"""Native replay and balance equation per checkpoint, using only public blocks."""
from pathlib import Path
import base64,hashlib,json,sys
from port import replay,verify_certified,StandardNativeLedger,c,digest,canonical,loads
from sovereign_compute import native_sdk
from importlib.metadata import version


def cid(raw):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(raw).digest()).decode().lower().rstrip('=')


def reconstruct(folder):
    run=json.loads((folder/'run.json').read_bytes())
    pins=json.loads((folder/'anchor.json').read_bytes())
    seen=set()
    def read(key):
        assert len(key)==59 and key.isalnum()
        raw=(folder/'blocks'/key).read_bytes()
        assert cid(raw)==key and len(raw)<=1048576
        seen.add(key)
        return loads(raw)
    m=read(run['blocks'][-1]['cid'])
    doc=read(m['profile'])
    assert (doc['chain'],doc['pin'])==(pins['chain'],pins['pin'])
    for k in ('seals','receipts','checkpoints'):
        doc[k]=[read(v) for v in m[k]]
        assert len(doc[k])==len(run['blocks'])
    for h,row in enumerate(run['blocks'],1):
        old=read(row['cid'])
        assert old=={k:v[:h] if isinstance(v,list) else v for k,v in m.items()}
        assert row['chain']==pins['chain'] and row['height']==h
    assert pins['head']==digest(doc['checkpoints'][0]) and pins['cid']==run['blocks'][0]['cid']
    return run,doc,len(seen)


def inspect(folder):
    assert version('wasmtime')=='51.0.0'
    run,doc,n=reconstruct(folder)
    assert run['before']==run['after'] and run['before']['balance']==84 and run['before']['nonce']==1
    end,_,rows=replay(doc,True,recover=True)
    chain=StandardNativeLedger(doc['genesis'],c)
    events=[]
    grants=set()
    supply=sum(a['balance'] for a in chain.state['accounts'].values())
    assert end.height==27 and supply==10000 and n==109
    for h,(seal,row,record) in enumerate(zip(doc['seals'],rows,run['blocks'],strict=True),1):
        following=verify_certified(chain,seal)
        item,=seal['native_block']['body']['transactions']
        body=item['body']
        p=body['payload']
        action=p.get('action',body['kind'])
        accounts=following.state['accounts']
        jobs=following.state.get('compute',{}).get('jobs',{})
        obligations={k:j['escrow'] for k,j in jobs.items() if j['escrow']}
        assert sum(x['balance'] for x in accounts.values())+sum(obligations.values())==supply
        assert row['ids']==record['ids'] and len(row['certificate'])>=3
        assert sorted(record['voters'])==sorted(row['certificate'])
        assert following.state_commitment()==row['receipt']['state_root']
        assert following.tip==doc['checkpoints'][h-1]['statement']['block_id']
        delta={k:a['balance']-chain.state['accounts'].get(k,{'balance':0})['balance'] for k,a in accounts.items()}
        assert sum(delta.values())==sum(events[-1]['escrow'].values() if events else [])-sum(obligations.values())
        assert delta['fees']==row['fees']
        if action=='sponsor_account':
            assert p['account'] not in grants and p['amount']==100
            grants.add(p['account'])
        if action=='job_commission':
            job=jobs[p['input']['job']]
            assert len({job[k] for k in ('sponsor','worker','reviewer','arbiter')})==4
            assert delta[job['sponsor']]==-job['amount']-row['fees']
        if action=='job_settle':
            job=jobs[p['input']['job']]
            assert delta[job['worker']]==job['amount']-row['fees'] and job['status']=='settled'
        if action=='job_cancel':
            job=jobs[p['input']['job']]
            assert job['status']=='refunded' and delta[job['sponsor']]==job['amount']
        if h==4:
            a=run['before']
            assert [a['balance'],a['nonce']]==row['accounts'][a['address']] and following.tip==a['tip']
        if 5<=h<=10:
            assert set(row['certificate'])=={'seat-a','seat-b','seat-c'}
        events.append(dict(height=h,action=action,fee=row['fees'],deltas={k:v for k,v in delta.items() if v},
                          escrow=obligations,receipt=row['settlements'][0],state=row['receipt']['state_root']))
        chain=following
    assert len(grants)==2 and not obligations and end.tip==chain.tip
    assert [e['height'] for e in events if e['action']=='job_settle']==[14,21]
    assert [e['height'] for e in events if e['action']=='replace_validator']==[10,15]
    assert [e['height'] for e in events if e['action']=='admit_capability']==[26]
    assert [e['height'] for e in events if e['escrow'].get('join-qualification')==40]==list(range(8,14))
    assert end.state['compute']['storage']['pages']==81
    refusals={}
    for name,job in jobs.items():
        action='job_settle' if job['status']=='settled' else 'job_refund'
        owner=job['worker'] if action=='job_settle' else job['sponsor']
        try:
            offer=native_sdk.proposal(end,owner,action,dict(job=name))
            payload=native_sdk.read_proposal(end,owner,offer)
            native_sdk.simulate(end,end.transaction('compute',owner,payload,valid_for=1))
        except ValueError as error:
            refusals[name]=str(error)
            assert 'already resolved' in str(error)
        else:
            raise AssertionError('duplicate accepted')
    assert len(refusals)==3
    return dict(chain=end.chain_id,genesis=digest(doc['genesis']),tip=end.tip,inventory=n,
        supply=supply,fees=accounts['fees']['balance'],outstanding=obligations,accounts=rows[-1]['accounts'],
        receipts=end.state['compute']['receipts'],refusals=refusals,events=events)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    report=inspect(folder)
    (folder/'reconciliation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['inventory'],report['fees'],report['refusals'])
