"""Historical check using original #190 source. No network, keys or port.py."""
import hashlib,json,sys
from pathlib import Path
def require(ok,reason):
    if not ok: raise ValueError(reason)
def sha(b): return hashlib.sha256(b).hexdigest()
def raw(o): return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def read(p): return json.loads(Path(p).read_bytes())
def replay(d,proof,reported,pins):
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified,StandardCrypto
    from cryptogenesis import history,submission,browser_access
    c=StandardCrypto()
    chain=StandardNativeLedger(d['genesis'],c)
    require(chain.chain_id==pins['chain']==d['chain'] and browser_access.test_network(chain),'chain')
    require(reported['chain']==chain.chain_id,'reported chain')
    wp=d['policy']
    require(history.policy_digest(wp)==d['pin']==pins['pin'],'policy')
    history.require_dual_family_witnesses(wp)
    require(chain.quorum==3 and len(wp['witnesses'])==3 and wp['witness_threshold']==2,'threshold')
    require(pins['height']==1 and sha(raw(d['checkpoints'][0]))==pins['head'],'anchor')
    require(len(d["seals"])==4,'history length')
    prev=None
    seen=set()
    for h,(seal,cp,receipts,row) in enumerate(zip(d['seals'],d['checkpoints'],d['receipts'],reported['rows'],strict=True),1):
        block=seal['native_block']
        at=cp['statement']['issued_at']
        anchor,keys=history.authenticate(wp,pins['pin'],cp,at_unix=at,previous=prev,minimum_height=h,backend=c)
        if not prev: history._observes_history(keys)(chain,None)
        advanced=verify_certified(chain,seal,witness_keys=keys)
        history._observes_history(keys,anchor)(advanced,block)
        receipt=chain.fork().commit(block)
        require(advanced.height==h==anchor['height'] and advanced.tip==anchor['block_id'] and
                advanced.state_commitment()==receipt['state_root']==anchor['state_root'] and receipt==row['receipt'],'execution')
        if h==1: require(advanced.tip==pins['tip'],'bootstrap')
        accounts={n:[a['balance'],a['nonce']] for n,a in advanced.state['accounts'].items()}
        require(accounts==row['accounts'] and sum(a[0] for a in accounts.values())==10000,'supply')
        tx,=block['body']['transactions']
        tid=submission.transaction_id(tx)
        require(tid not in seen and [tid]==row['ids'],'inclusion')
        seen.add(tid)
        packet=submission.browser_settlement(advanced,cp,lambda _:block['body'],tid,h,at_unix=at)
        require(receipts==[dict(packet=packet,certificate=block['certificate'])],'receipt')
        require(row['settlements']==[sha(raw(receipts[0]))] and sorted(block['certificate'])==row['certificate'],'certificate')
        expected=dict(receipt=receipt,accounts=accounts,ids=[tid],
                      settlements=[sha(raw(receipts[0]))],epoch=advanced.state['epoch'],
                      fees=accounts['fees'][0]-chain.state['accounts']['fees']['balance'],
                      validators=sorted(advanced.state['validators']),
                      certificate=sorted(block['certificate']),
                      governance_nonce=advanced.state['governance_nonce'],seal=sha(raw(seal)))
        require(raw(row)==raw(expected),'native replay row')
        if h>=3:
            check=proof['first' if h==3 else 'second']
            sender=proof['owner']['owner']
            amount=7 if h==3 else 5
            require(tx['body']['actor']==sender and tx['body']['kind']=='transfer','sender')
            require(tx['body']['payload']==dict(amount=amount,to='recipient',fee=9),'transfer')
            require(check==dict(id=tid,height=h,tip=advanced.tip,settlement=sha(raw(receipts[0])),
                    amount=amount,to='recipient',sender=sender,fee=9,signed=len(block['certificate'])),'browser receipt')
            require(set(accounts)==set(prior),'accounts')
            for n in accounts:
                require(accounts[n][0]-prior[n][0]=={sender:-amount-9,'fees':9,'recipient':amount}.get(n,0),'delta')
            require(accounts[sender]==([84,1] if h==3 else [70,2]),'balance and nonce')
            if h==3: require(proof['owner']==dict(owner=sender,balance=84,nonce=1),'recovery')
        prior=accounts
        chain,prev=advanced,anchor
    require(chain.tip==reported['tip'],'tip')
    return dict(height=chain.height,tip=chain.tip,payment=tid)

if __name__=='__main__':
    import os
    root=Path(__file__).resolve().parent
    kit=root/'candidate'
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'use -ISB')
    require(sha((kit/'runtime.json').read_bytes())=='121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45','runtime')
    for name,digest in read(kit/'runtime.json')['files'].items():
        require(sha((kit/name).read_bytes())==digest,name)
    sys.path.insert(0,str(kit/'baseline'))
    os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']=str(kit/'lib/libcrypto.so.3')
    os.environ['CRYPTOGENESIS_LIBSODIUM']=str(kit/'lib/libsodium.so.23')
    proof=root/'proof'
    require(sha((proof/'pins.json').read_bytes())==sys.argv[1],'anchor file')
    print(replay(*(read(proof/(n+'.json')) for n in ['history','restored','replay','pins'])))
