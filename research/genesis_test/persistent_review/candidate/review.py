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
    wp=d['policy']
    require(history.policy_digest(wp)==d['pin']==pins['pin'],'policy')
    history.require_dual_family_witnesses(wp)
    require(chain.quorum==3 and len(wp['witnesses'])==3 and wp['witness_threshold']==2,'threshold')
    require(pins['height']==1 and sha(raw(d['checkpoints'][0]))==pins['head'],'anchor')
    require(len(d['seals'])==3,'history length')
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
        if h==3:
            check=proof['check']
            sender=tx['body']['actor']
            require(tx['body']['kind']=='transfer' and tx['body']['payload']==dict(amount=7,to='recipient',fee=9),'payment')
            require(sha(raw(tx))==proof['transaction_sha256'] and check==dict(id=tid,height=h,tip=advanced.tip,
                settlement=sha(raw(receipts[0])),amount=7,to='recipient',sender=sender,fee=9,signed=len(block['certificate'])),'browser')
            require(prior[sender][0]==100 and accounts[sender][0]==84 and set(prior)==set(accounts),'holder')
            for n in accounts:
                require(accounts[n][0]-prior[n][0]=={sender:-16,'fees':9,'recipient':7}.get(n,0),'delta')
        prior=accounts
        chain,prev=advanced,anchor
    require(chain.tip==reported['tip'],'tip')
    return dict(height=chain.height,tip=chain.tip,state=chain.state_commitment(),payment=tid)
