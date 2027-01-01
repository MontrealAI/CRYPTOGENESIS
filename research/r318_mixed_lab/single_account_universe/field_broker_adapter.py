"""Private field adaptation for a *fresh* R3.18 participant experiment.
No provisioning, listener or invocation at import. Existing role-owned trial
must be provided by the authorized field controller. No existing TEST chain.
"""
import os,fcntl
from pathlib import Path
from contextlib import contextmanager
from cryptogenesis import codec,ledger as L,wallet
from cryptogenesis.submission import TransactionPool,transaction_id
from transport_lab import claim,WITNESSES
from public_read_poc import need,read
from public_broker_poc import Broker

class FieldBroker:
    def __init__(self,trial,*,origin_pin,roster_pin,edition,approved_amount,approved_budget_atoms):
        self.trial=trial
        self.root=Path(trial.root)
        self.origin_pin=origin_pin;self.roster_pin=roster_pin;self.edition=edition
        self.amount=approved_amount
        need(trial.ledger.chain_id==origin_pin and trial.roster_pin==roster_pin,'FIELD_TRUST_PINS')
        # Only one broker process on this authorized controller/account path.
        # This is NOT cross-host fencing. Never clone the sponsor identity.
        self.fd=os.open(self.root/'participant-broker.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            pooldir=self.root/'participant-pool';pooldir.mkdir(mode=0o700,exist_ok=True)
            self.pool=TransactionPool(pooldir,origin_pin)
            self.api=Broker(self.history,self.commit,self.sign_sponsor,'provider',approved_amount,approved_budget_atoms)
        except BaseException:
            os.close(self.fd);raise
    def close(self):
        if self.fd is not None: os.close(self.fd);self.fd=None
    def _records(self):
        t=self.trial;l=t.ledger
        profile={'bound':{'origin':self.origin_pin,'edition':self.edition,'envelope':read(self.root/'origin')},
                 'opening_prior':read(self.root/'opening-prior'),'roster':read(self.root/'witness-roster')}
        records=[{'row':read(self.root/str(h)),'checkpoint':read(self.root/('witness-'+str(h)))} for h in range(1,l.height+1)]
        # Verify present private role endpoints report this exact current head;
        # signed checkpoint and every native certificate are replayed by Broker.
        expected=claim(l,self.roster_pin);matching=[]
        for n in WITNESSES:
            if n not in t.links:continue
            try:
                if t.request(n,'status')==expected:matching.append(n)
            except (ValueError,OSError):continue
        need(len(matching)>=2,'CURRENT_WITNESS_QUORUM_UNAVAILABLE')
        pins=dict(origin_pin=self.origin_pin,roster_pin=self.roster_pin,head_pin=l.tip,height_pin=l.height,edition=self.edition)
        return profile,records,l,pins
    def history(self):
        from public_read_poc import VerifiedView
        p,records,l,pins=self._records()
        # Revalidate before mutating only our local queue cursor; no new signatures.
        view=VerifiedView(p,records,**pins)
        need(l.chain_id==view.head['origin'] and l.height==view.head['height'] and l.tip==view.head['tip'] and l.state_commitment()==view.head['state'],'UNVERIFIED_FIELD_HEAD')
        blocks=[r['row']['block'] for r in records]
        self.pool._plans(l,blocks,reserve=False,count=1)
        with self.pool._connect() as c:
            unresolved=c.execute("SELECT count(*) FROM envelopes WHERE state='queued'").fetchone()[0]
        need(not unresolved,'PENDING_NATIVE_ENVELOPE_REQUIRES_RECONCILIATION')
        return p,records,l,pins
    def sign_sponsor(self,body):
        t=self.trial;l=t.ledger
        need(body['kind']=='sponsor_account' and body['actor']=='provider' and body['chain_id']==self.origin_pin,'SPONSOR_SCOPE')
        payload=body['payload'];need(payload['amount']==self.amount,'SPONSOR_AMOUNT')
        need(body==l.transaction('sponsor_account','provider',payload),'SPONSOR_STALE_BODY')
        # Broker already validates both client possession signatures, key
        # freshness and signed budget before reaching this narrow callback.
        return wallet.sign_message(t.crypto,t.keys['provider'],L.tx_message(body))
    def commit(self,item):
        t=self.trial
        self.pool.submit(item,t.ledger)
        # Existing private role transport performs actual 3-of-4 finality,
        # durable commits and 2-of-3 witness checkpoint; never a public role API.
        t.submit(item)
        self.history()
        got=self.pool.receipt(transaction_id(item))
        need(got and got['state']=='certified','UNRESOLVED_NATIVE_CERTIFICATION')

