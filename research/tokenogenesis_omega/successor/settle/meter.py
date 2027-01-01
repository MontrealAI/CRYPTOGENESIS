"""Single-authority cumulative fee reservation on disposable Prague V5, no production interface."""
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from threading import Barrier
from contextlib import closing
import sys,subprocess,json,sqlite3
from cryptogenesis import certified_fees,ledger,wallet,evolution_constitution,evolution_registry as reg
from cryptogenesis.codec import canonical,digest
from cryptogenesis.submission import transaction_id
from qualification.wallet_journey import SealingFixture
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.native_history import NativeHistory,seal_reader
from qualification.tokenogenesis.native_demo import KeylessCrypto
from sovereign_compute import batch_campaign,evm,native,native_sdk,omega_campaign,prague
from sovereign_compute import prague_state_intent as v5,prague_state_execution as ex,prague_temporal_intent as v4
from sovereign_compute import prague_temporal_execution as ex4,prague_resources as v3,prague_resource_execution as ex3
from sovereign_compute.native_campaign import AS_OF
from pair import SOURCE,check
from sovereign_compute.isolated_vm import WorkerUnavailable
def retry(action,head):
    initial=(head.height,head.tip,head.state_commitment())
    for index in range(5):
        try:return action()
        except WorkerUnavailable:
            print("WORKER_UNAVAILABLE",head.height,index+1,flush=True)
            check(initial==(head.height,head.tip,head.state_commitment()))
            if index==4:raise

P='sponsor-1'
A='sponsor-0'
def charged(root,head):
    totals=Counter()
    read=seal_reader(root/'seals')
    with closing(NativeHistory(head.genesis,head.chain_id,read,backend=KeylessCrypto())) as h:
        for i in range(1,head.height+1):
            block=read(i)['native_block']
            chain,_=retry(lambda:h.advance(i,ledger.block_id(block['body'])),h.ledger)
            for p in block['body']['transactions']:
                b=p['body']
                if b['kind'] in ('compute','transfer'):
                    key=b['payload'].get('fee_sponsor',{}).get('account',b['actor'])
                    totals[key]+=certified_fees.certified_transaction_fee(p,chain.state,i)
        check(h.ledger.tip==head.tip)
    return totals

class Reservations:
    """Dedicated payer, authenticated quiescent head, one fenced signer, one-block validity."""
    def __init__(self,path,head,spent,cap,*,signed_through):
        self.path,self.head,self.spent,self.cap=path,head,spent,cap
        check(all(type(x)==int and x>=0 for x in (spent,cap,signed_through)))
        self.fence=signed_through
    def reserve(self,tx):
        h=self.head
        payload=tx['payload']
        expected=payload.get('fee_sponsor',{'account':tx['actor']})['account']
        check(tx['chain_id']==h.chain_id and tx['valid_until']==h.height+1 and expected==P
              and tx['kind'] in ('transfer','compute')
              and tx==h.transaction(tx['kind'],tx['actor'],payload,valid_for=1))
        nonce=payload.get('fee_sponsor',tx)['nonce']
        check(nonce==h.state['accounts'][P]['nonce'])
        if tx['kind']=='transfer':
            check(tx['actor']==P and 'fee_sponsor' not in payload and payload['fee']==h.genesis['native_fees']['transfer'])
        else:
            check(payload['input']['runtime']==v5.PROFILE and payload['fee']==native.required_fee(h.compute_config(),payload))
        if self.fence>h.height:return 'UNRESOLVED'
        if self.spent+payload['fee']>self.cap:return 'OVER_CAP'
        with closing(sqlite3.connect(self.path,timeout=30)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS holds (network TEXT,payer TEXT,seq INTEGER,expires INTEGER,intent TEXT, PRIMARY KEY(network,payer,seq))')
            db.execute('DELETE FROM holds WHERE network=? AND payer=? AND expires<=?',(h.chain_id,P,h.height))
            result=db.execute('INSERT OR IGNORE INTO holds VALUES (?,?,?,?,?)',(h.chain_id,P,nonce,tx['valid_until'],digest('test-pending',tx)))
            ok=result.rowcount==1
            db.commit()
            return 'RESERVED' if ok else 'BUSY'

def run(root):
    (root/'seals').mkdir(parents=True)
    c,seats,keys,g=batch_campaign.material(StandardCrypto())
    omega_campaign.policies(g)
    g['native_asset']=dict(symbol='TEST',decimals=2)
    for who in [A,P]:g['accounts'][who]['balance']+=2000000
    g['native_fees']['sponsorship']=ledger.FEE_SPONSORSHIP
    g['native_compute']['fee_sponsorship']=native.FEE_SPONSORSHIP
    g['certified_time']=dict(anchor=AS_OF,max_clock_error=2,max_staleness=20)
    reviewers={name:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for name in reg.BASE}
    proof=digest('local-meter-test',SOURCE)
    g[reg.FIELD]=dict(constitution=evolution_constitution.pin(),
        active={name:reg.descriptor(profile,SOURCE,proof,proof,proof) for name,profile in reg.BASE.items()},
        reviewers={name:ledger.make_policy(k.values()) for name,k in reviewers.items()})
    f=SealingFixture(StandardNativeLedger(g,c),seats,keys)
    wallet.write_json(root/'genesis.json',g)
    def commit(packet):
        h=f.ledger.height+1
        retry(lambda:f.include(packet,timestamp=None if h<5 else AS_OF+h-4),f.ledger)
        wallet.write_json(root/'seals'/f'{h:08}.json',f.seals[-1])
        print(h,flush=True)
    for profile,spec in [(evm.PROFILE,evm.specification()),(prague.PROFILE,prague.specification()),
                         (v3.PROFILE,ex3.specification()),(v4.PROFILE,ex4.specification()),(v5.PROFILE,ex.specification())]:
        h=f.ledger
        t=dict(component='evm',successor=reg.descriptor(profile,SOURCE,prague.dependencies(),spec,proof),
            constitution=evolution_constitution.pin(),previous=digest('evolution-capability-v1',reg.active(h.state,'evm')),
            parent=h.tip,state_root=h.state_commitment(),height=h.height+1)
        tx=h.transaction(reg.KIND,'governance',t,valid_for=1)
        approvals={k:wallet.sign_message(c,keys[k],ledger.tx_message(tx)) for k in sorted(h.state['governors'])[:h.quorum]}
        commit(ledger.envelope(tx,approvals=approvals,proof=wallet.sign_message(c,reviewers['evm'],ledger.proof_message(tx))))
    def body(actor,sponsor,gas=100000,code='5f5ffd'):
        data=native_sdk.proposal(f.ledger,actor,'evm_create',{'gas':gas,'value':0,'data':code},fee_sponsor=sponsor)
        return f.ledger.transaction('compute',actor,data['payload'],valid_for=1)
    def signed(tx):
        payer=tx['payload'].get('fee_sponsor',{}).get('account')
        extra=wallet.sign_message(c,keys[payer],ledger.fee_sponsor_message(tx)) if payer else {}
        return ledger.envelope(tx,wallet.sign_message(c,keys[tx['actor']],ledger.tx_message(tx)),proof=extra)
    with TemporaryDirectory() as scratch:
        db=Path(scratch)/'journal.db'
        cap=100006
        first=body(A,P)
        reservation=Reservations(db,f.ledger,0,cap,signed_through=5)
        check(reservation.reserve(first)=='RESERVED')
        unused=signed(first)
        lost=Path(scratch)/'restored.db'
        check(Reservations(lost,f.ledger,0,cap,signed_through=6).reserve(first)=='UNRESOLVED')
        commit(signed(f.ledger.transaction('transfer',A,dict(to='worker-1',amount=1),valid_for=1)))
        check(f.ledger.height==unused['body']['valid_until'])
        history=charged(root,f.ledger)
        check(history[P]==0)
        updated=Reservations(lost,f.ledger,history[P],cap,signed_through=6)
        intended=body(A,P)
        gate=Barrier(2)
        def attempt(_):
            gate.wait()
            return updated.reserve(intended)
        with ThreadPoolExecutor(max_workers=2) as workers:
            result=sorted(workers.map(attempt,[0,1]))
        check(result==['BUSY','RESERVED'])
        check(updated.reserve(body(P,None))=='BUSY')
        commit(signed(intended))
        spent=charged(root,f.ledger)[P]
        check(0<spent<cap)
        restored=Path(scratch)/'again.db'
        after=Reservations(restored,f.ledger,spent,cap,signed_through=7)
        check(after.reserve(body(P,None))=='OVER_CAP')
        last=f.ledger.transaction('transfer',P,dict(to='worker-0',amount=1),valid_for=1)
        check(Reservations(restored,f.ledger,spent,spent+1,signed_through=7).reserve(last)=='OVER_CAP')
        after=Reservations(restored,f.ledger,spent,spent+2,signed_through=7)
        check(after.reserve(last)=='RESERVED')
        commit(signed(last))
    h=f.ledger
    wallet.write_json(root/'pin.json',dict(source=SOURCE,chain=h.chain_id,height=h.height,tip=h.tip,state=h.state_commitment()))
    print(json.dumps(dict(cap=cap,race=result,tightened_cap=spent+2,at_cap='RESERVED',fee_spent_before_resize=spent,
            expired_one_block=True,recovered='after expiry',lost_with_live_signature='UNRESOLVED',over_cap='REFUSED')))
if __name__=='__main__':
    check(subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==SOURCE)
    run(Path(sys.argv[1]))
