import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_override import *
import tempfile
def run(dest):
 with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);c=crypto()
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in OWNERS+ROLES+VS}
    pub={n:L.make_policy(k.values()) for n,k in keys.items()}
    def sig(names,data):return {n:wallet.sign_message(c,keys[n],data) for n in names}
    p=charter(pub);seal=dict(prior=p,authority=sig(PRIOR,message('prior-c1',p)),terms=instrument(pub))
    seal['assent']=sig(SEAL,message('open-c1',binding(seal)))
    ledger=OverrideChain(seal,c)
    stores={v:OverrideReplica(d/v,seal,crypto=c,**(dict(validator=v,keys=keys[v]) if v in VS else {})) for v in VS[:3]+WS[:2]}
    frames=[];negative=[]
    def action(a,v,roles):
        b=reqbody(ledger,a,v);return dict(body=b,approvals=sig(roles,message('act',b)))
    def step(tx):
        b=ledger.prepare_block([tx]);n=0
        a={v:stores[v].prepare(b,n) for v in VS[:3]}
        y={v:stores[v].confirm(b,n,a) for v in VS[:3]}
        q=dict(view=n,prepare=a,confirm=y)
        vs={v:stores[v].vote(b,q)['signatures'] for v in VS[:3]}
        ws={v:stores[v].witness(b,q,vs,v,keys[v]) for v in WS[:2]}
        f=dict(body=b,certificate=vs,witnesses=ws,rounds=q)
        ledger.commit(f)
        for peer in stores.values():
            peer.commit(f);assert anchor(peer.ledger)==anchor(ledger)
        frames.append(f)
    def act(a,v,roles):step(action(a,v,roles))
    def order(r):act('reserve',terms(r),BORDER)
    def earn(r):act('earn',delivery(r),VERIFY)
    def pay(r):act('settle',settle(r),EXEC)
    def reject(tx,reason):
        before=anchor(ledger)
        try:ledger.prepare_block([tx])
        except ValueError as e:assert reason in str(e),(reason,str(e));negative.append(str(e))
        else:raise AssertionError('unexpected acceptance')
        assert before==anchor(ledger)
    def monetary():
        m=ledger.state['potential'];return [m['issued'],m['reserved'],m['escrow'],balance(ledger)]
    try:
        order('SEC');earn('SEC');pay('SEC')
        t=ledger.transaction('transfer','Supplier',dict(to='Buyer',amount=1500));step(L.envelope(t,sig(['Supplier'],L.tx_message(t))['Supplier']))
        order('AB');earn('AB');act('measure',measure('AB'),R)
        # Current C1 still requires fresh ordinary reserve approval and actual escrow.
        reject(action('reserve',terms('ECO'),BORDER),'TEST optional prospective ceiling')
        v=reapproval_terms('ECO',ledger.state['potential']['progress'])
        reject(action('optional-reapproval',dict(v,terms='not the original order'),BORDER),'incorrect reapproval scope')
        reject(action('optional-reapproval',v,BORDER[:-1]),'missing distinct approval')
        previous=monetary();act('optional-reapproval',v,BORDER);assert previous==monetary()
        reject(action('optional-reapproval',v,BORDER),'one fixture reapproval only')
        reject(action('reserve',terms('ECO'),BORDER[:-1]),'missing distinct approval')
        bad=deepcopy(terms('ECO'));bad['winner']['atoms']=1
        reject(action('reserve',bad,BORDER),'necessity failed')
        order('ECO');assert ledger.state['potential']['optional-reapproval']['consumed']
        earn('ECO');pay('ECO');pay('AB')
        assert ledger.height==12 and ledger.state['potential']['issued']['ECOSYSTEM']==3000
        assert ledger.state['accounts']['Owner']['balance']==OPEN
        r=OverrideChain(seal,crypto())
        for f in frames:r.commit(f)
        assert anchor(r)==anchor(ledger)
        dest.mkdir();save(dest/'opening.json',seal)
        for f in frames:save(dest/('%02d.json'%f['body']['height']),f)
        result=dict(candidate=ID,origin=ledger.chain_id,final=anchor(ledger),frames=len(frames),negative=negative,monetary=reconcile(ledger.state),
                    optionalReapproval=ledger.state['potential']['optional-reapproval'],scope='same-engine detached native replay, no external or real financial evidence')
        save(dest/'summary.json',result);print(__import__('json').dumps(result,indent=2,sort_keys=True))
    finally:
        for st in stores.values():st.close()
if __name__=='__main__':run(Path(sys.argv[1]))
