import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from derivative import *
from prospective_policy import atom_floor
import tempfile,json,hashlib
def run(early,evidence_dir):
  with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);c=crypto()
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in OWNERS+ROLES+VS}
    pub={n:L.make_policy(k.values()) for n,k in keys.items()}
    def sig(names,data):return {n:wallet.sign_message(c,keys[n],data) for n in names}
    p=charter(pub)
    seal=dict(prior=p,authority=sig(PRIOR,message('prior-c1',p)),terms=instrument(pub))
    seal['assent']=sig(SEAL,message('open-c1',binding(seal)))
    ledger=ExperimentChain(seal,c);baseline=Chain(seal,c)
    stores={v:ExperimentReplica(d/v,seal,crypto=c,**(dict(validator=v,keys=keys[v]) if v in VS else {})) for v in VS[:3]+WS[:2]}
    frames=[];notes=[];refused=[]
    def action(a,v,roles):
        b=reqbody(ledger,a,v);return dict(body=b,approvals=sig(roles,message('act',b)))
    def step(tx):
        b=ledger.prepare_block([tx]);n=0
        # Also execute unchanged inherited C1 on every positive proposal.
        assert baseline.prepare_block([tx],timestamp=b.get('timestamp'))==b
        a={v:stores[v].prepare(b,n) for v in VS[:3]}
        y={v:stores[v].confirm(b,n,a) for v in VS[:3]}
        q=dict(view=n,prepare=a,confirm=y)
        vs={v:stores[v].vote(b,q)['signatures'] for v in VS[:3]}
        ws={v:stores[v].witness(b,q,vs,v,keys[v]) for v in WS[:2]}
        f=dict(body=b,certificate=vs,witnesses=ws,rounds=q)
        ledger.commit(f);baseline.commit(f)
        for peer in stores.values():
            peer.commit(f);assert anchor(peer.ledger)==anchor(ledger)
        assert anchor(baseline)==anchor(ledger)
        frames.append(f);notes.append(dict(height=ledger.height,action=tx['body'].get('action','transfer'),ref=tx['body']['payload'].get('ref'),root=ledger.state_commitment()))
    def act(a,v,roles):step(action(a,v,roles))
    def order(r):act('reserve',terms(r),BORDER)
    def earn(r):act('earn',delivery(r),VERIFY)
    def pay(r):act('settle',settle(r),EXEC)
    def money():
        m=ledger.state['potential']; return (deepcopy(m['issued']),deepcopy(m['reserved']),balance(ledger),m['escrow'].copy())
    def reject(tx,reason,baseline_should_accept=False):
        before=anchor(ledger)
        if baseline_should_accept:baseline.prepare_block([tx])
        try:ledger.prepare_block([tx])
        except ValueError as e:
            assert reason in str(e),(reason,str(e))
            refused.append(str(e))
        else:raise AssertionError('unexpected admission')
        assert before==anchor(ledger)
    try:
        order('SEC');earn('SEC');pay('SEC')
        reject(action('reserve',terms('ECO'),BORDER),'co-funding missing')
        t=ledger.transaction('transfer','Supplier',dict(to='Buyer',amount=1500));step(L.envelope(t,sig(['Supplier'],L.tx_message(t))['Supplier']))
        reject(action('reserve',terms('ECO'),BORDER[:-1]),'missing distinct approval')
        invalid=deepcopy(terms('ECO'));invalid['winner']['atoms']=1
        reject(action('reserve',invalid,BORDER),'necessity failed')
        if early:order('ECO');earn('ECO')
        order('AB');earn('AB')
        m=money()
        wrong=dict(measure('AB'),doublings=50)
        reject(action('measure',wrong,R),'unproved benchmark')
        act('measure',measure('AB'),R);assert money()==m
        reject(action('measure',measure('AB'),R),'unproved benchmark')
        if early:
            pay('ECO');assert ledger.state['potential']['issued']['ECOSYSTEM']==3000
        else:
            reject(action('reserve',terms('ECO'),BORDER),'TEST optional prospective ceiling',True)
            assert ledger.state['potential']['issued']['ECOSYSTEM']==0 and 'ECO' not in ledger.state['potential']['claims']
        pay('AB')
        assert ledger.state['potential']['issued']['FRONTIER']==10000000
        assert ledger.state['accounts']['Owner']['balance']==OPEN
        assert ledger.state['potential']['issued']['SECURITY']==4000
        # Detached *native engine* replay; no producer wallets supplied.
        r=ExperimentChain(seal,crypto())
        for f in frames:r.commit(f)
        assert anchor(r)==anchor(ledger)
        results=dict(mode='protected-original' if early else 'optional-stand-down',origin=ledger.chain_id,
           final=anchor(ledger),frames=len(frames),refusals=refused,stepRoots=notes,progress=ledger.state['potential']['progress'],
           monetary=reconcile(ledger.state),proof='same inherited native state, one extra optional veto; detached same-engine replay')
        e=evidence_dir / results['mode'];e.mkdir(parents=True,exist_ok=False)
        save(e/'opening.json',seal)
        for f in frames:save(e/('%02d.json'%f['body']['height']),f)
        save(e/'summary.json',results)
        return results
    finally:
        for st in stores.values():st.close()
if __name__=='__main__':
    evidence=Path(sys.argv[1]);evidence.mkdir()
    result=dict(candidate=ID,baseline='0a6697140fe7b98aae893323f7dea4bdc98753607d1187fb73640bdce9294cbe',policy=EXPERIMENT,
        capAt5=atom_floor(6000,5,1),histories=[run(True,evidence),run(False,evidence)])
    print(json.dumps(result,sort_keys=True,indent=2))
