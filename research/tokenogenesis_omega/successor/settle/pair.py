"""Disposable local paired histories, no remote interfaces and no persistent signing keys."""
from contextlib import closing
from pathlib import Path
import json,subprocess,sys,time
from cryptogenesis import ledger,wallet
from cryptogenesis.codec import digest,canonical
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.tokenogenesis import evolution_native as base
from qualification.tokenogenesis.productive_native import config
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native,native_jobs,native_sdk

SOURCE='e182f87cda44834c68e74d972fd1a9135703f575'
DOMAIN=b'OMEGA/PROSPECTIVE/SEPARATE-TEST-RECEIPT/1\0'
A_INIT={'donor':16,'exit':0,'self':13,'network':0}
B_INIT={'buyer':90,'worker':6,'reviewer':2,'helper':4,'arbiter':3,'network':0,'recipient':0}
def check(ok):
    if not ok:raise ValueError("unexpected local TEST effect")
class Trial:
    def __init__(self,home,label,balances):
        self.root=home/label
        (self.root/'seals').mkdir(parents=True)
        self.crypto=StandardCrypto()
        self.keys={k:wallet.new_keys(self.crypto,ledger.PQ_ONLY_ALGORITHMS)
                   for k in (*balances,*base.SEATS,*base.GOVERNORS,'member')}
        self.g=ledger.make_genesis(
            {k:dict(balance=v,policy=self.policy(k)) for k,v in balances.items()},
            {k:self.policy(k) for k in base.SEATS},'isolated-contract-'+label,pq_only=True,
            native_rounds=True,sustained_rounds=True,validator_replacement=True,
            governors={k:self.policy(k) for k in base.GOVERNORS},native_asset={'symbol':'TEST','decimals':0},
            native_fees={'collector':'network','transfer':3,'registration':3,'sponsorship':ledger.FEE_SPONSORSHIP},
            native_compute={**config(),'fee_sponsorship':native.FEE_SPONSORSHIP})
        self.f=SealingFixture(StandardNativeLedger(self.g,self.crypto),base.SEATS,self.keys)
        wallet.write_json(self.root/'genesis.json',self.g)
    def policy(self,k):return ledger.make_policy(self.keys[k].values())
    @property
    def l(self):return self.f.ledger
    def sign(self,k,b):return wallet.sign_message(self.crypto,self.keys[k],b)
    def send(self,k,action,data,payer=None):
        if action in ('sponsor_account','transfer'):
            payload=data
            kind=action
            if payer:
                acct=self.l.state['accounts'][payer]
                payload={**payload,'fee_sponsor':dict(account=payer,nonce=acct['nonce'],policy_version=acct['policy']['version'])}
        else:
            payload=native_sdk.proposal(self.l,k,action,data,fee_sponsor=payer)['payload']
            kind='compute'
        tx=self.l.transaction(kind,k,payload,valid_for=1)
        proof=self.sign('member',ledger.proof_message(tx)) if kind=='sponsor_account' else {}
        if payer:proof=self.sign(payer,ledger.fee_sponsor_message(tx))
        pkt=ledger.envelope(tx,self.sign(k,ledger.tx_message(tx)),proof=proof)
        self.f.include(pkt)
        wallet.write_json(self.root/'seals'/f'{self.l.height:08}.json',self.f.seals[-1])
        return pkt
    def seal(self):
        wallet.write_json(self.root/'pin.json',dict(source=SOURCE,chain=self.l.chain_id,height=self.l.height,
                                                  tip=self.l.tip,state=self.l.state_commitment()))
    def replay(self):
        with closing(NativeHistory(self.g,self.l.chain_id,seal_reader(self.root/'seals'),backend=base.KeylessCrypto())) as h:
            chain,blocks=h.advance(self.l.height,self.l.tip)
            check(chain.state_commitment()==self.l.state_commitment())
            return chain,[transaction_id(p) for b in blocks for p in b['body']['transactions']]
    def resume(self,pkt,member=False):
        chain,ids=self.replay()
        check(ids.count(transaction_id(pkt))==1)
        if member:check(chain.state['accounts']['member']['policy']==self.policy('member'))
        self.f=SealingFixture(StandardNativeLedger(self.g,self.crypto),base.SEATS,self.keys)
        for h in range(1,chain.height+1):
            from qualification.unified_network import verify_certified
            self.f.ledger=verify_certified(self.l,seal_reader(self.root/'seals')(h))
        check(chain.tip==self.l.tip)

def run(root):
    root.mkdir()
    a=Trial(root,'a',A_INIT)
    b=Trial(root,'b',B_INIT)
    terms=dict(source=a.l.chain_id,target=b.l.chain_id,service='verify member payment to exit at A height 2',
               member=a.policy('member'),amount=10,fees=3,payer='buyer',recipient='worker',price=42,
               reviewer='reviewer',arbiter='arbiter',expires=13,unit='target TEST only')
    signed={k:trial.sign(k,DOMAIN+canonical(terms)) for trial,names in ((a,['donor','member']),(b,['buyer','worker','reviewer','arbiter'])) for k in names}
    wallet.write_json(root/'terms.json',dict(terms=terms,approvals=signed))
    def job(slot,price,expires):
        s=digest('test-contract-slot',[terms,slot])[:64]
        return dict(job=native_jobs.bound_id('buyer',s),capture_slot=s,worker='worker',reviewer='reviewer',
                    arbiter='arbiter',spec=digest('test-contract-spec',[terms,slot]),amount=price,expires=expires)
    absent=job('unstarted',11,5)
    actual=job('ordered',42,13)
    b.send('helper','transfer',dict(to='reviewer',amount=1))
    b.send('buyer','job_commission',absent)
    b.send('buyer','job_commission',actual)
    signed_up=a.send('donor','sponsor_account',dict(account='member',policy=a.policy('member'),amount=13))
    a.resume(signed_up,True)
    received=a.send('member','transfer',dict(to='exit',amount=10))
    a.resume(received,True)
    head,ids=a.replay()
    check(head.chain_id==terms['source'] and b.l.chain_id==terms['target'] and head.height==2 and ids[1]==transaction_id(received))
    claim=dict(job=actual['job'],spec=actual['spec'],
               evidence=digest('test-certified-receipt',[terms,head.tip,head.state_commitment(),ids[1]]))
    b.send('worker','job_submit',claim)
    reviewed=dict(**claim,verdict=digest('test-verified',claim))
    b.send('reviewer','job_review',dict(**reviewed,approve=True))
    b.send('buyer','job_refund',dict(job=absent['job']))
    b.send('buyer','job_accept',reviewed)
    paid=b.send('worker','job_settle',dict(job=actual['job']))
    b.resume(paid)
    b.send('worker','transfer',dict(to='recipient',amount=42),payer='buyer')
    a.send('self','transfer',dict(to='exit',amount=10))
    a.seal()
    b.seal()
    print('origins',a.l.chain_id,b.l.chain_id)
if __name__=='__main__':
    check(subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==SOURCE)
    run(Path(sys.argv[1]))
