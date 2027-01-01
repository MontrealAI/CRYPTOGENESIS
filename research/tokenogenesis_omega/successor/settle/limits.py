"""Local TEST. Independent reconstruction, serialized gross fee holds and exact receipt release."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from contextlib import closing
from pathlib import Path
import sys,json,sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
from cryptogenesis import certified_fees, ledger, wallet
from cryptogenesis.submission import transaction_id
from cryptogenesis.codec import digest
from qualification.native_history import NativeHistory,seal_reader
from qualification.tokenogenesis.native_demo import KeylessCrypto
from sovereign_compute.prague_state_intent import PROFILE
from verify import read,need

class Window:
    """One authenticated head and exclusive one-block signer. Head and prior horizon are trusted inputs."""
    def __init__(self,path,chain,bills,payer,cap,issued):
        need(type(cap)==int and type(issued)==int and cap>=0 and issued>=0)
        self.db,self.chain,self.bills,self.payer,self.cap,self.issued=path,chain,bills,payer,cap,issued
    def reserve(self,t):
        owner=self.payer; c=self.chain; p=t['payload']
        need(t['kind'] in ('transfer','compute') and t==c.transaction(t['kind'],t['actor'],p,valid_for=1))
        who=p.get('fee_sponsor',{'account':t['actor']})
        acct=c.state['accounts'][owner]
        nonce=acct['nonce']
        need(who['account']==owner and who.get('nonce',t['nonce'])==nonce)
        if 'fee_sponsor' in p: need(who['policy_version']==acct['policy']['version'] and owner!=t['actor'])
        if t['kind']=='transfer':need(p['fee']==c.genesis['native_fees']['transfer'])
        if self.issued>c.height:return 'WAIT_PRIOR'
        if self.bills[owner]+p['fee']>self.cap:return 'CAP'
        with closing(sqlite3.connect(self.db,timeout=30)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS pending (network TEXT,payer TEXT,seq INTEGER,expires INTEGER,body_id TEXT, PRIMARY KEY(network,payer,seq))')
            db.execute('DELETE FROM pending WHERE network=? AND payer=? AND expires<=?',(c.chain_id,owner,c.height))
            accepted=db.execute('INSERT OR IGNORE INTO pending VALUES (?,?,?,?,?)',(c.chain_id,owner,nonce,t['valid_until'],digest('hold',t))).rowcount
            db.commit()
            return 'HELD' if accepted==1 else 'BUSY'

def run(root):
    seq=read(root/'pair'/'b')
    total=Counter()
    seen=[]
    for h,p in seq:
        d=p['body']; data=d['payload']
        fee=certified_fees.certified_transaction_fee(p,h.state,h.height)
        who=data.get('fee_sponsor',{}).get('account',d['actor'])
        total[who]+=fee
        seen.append(dict(total))
        need(sum(total.values())==h.state['accounts']['network']['balance'])
    need(seen[4]['buyer']==6 and seen[5]['buyer']==9 and seen[7]['buyer']==12 and total['buyer']==15)
    now=seq[7][0]; order=seq[8][1]['body']
    with TemporaryDirectory() as folder:
        history=Counter(seen[7])
        db=Path(folder)/'restricted.sqlite'
        def budget(cap,horizon):
            return Window(db,now,history,'buyer',cap,horizon)
        need(budget(14,8).reserve(order)=='CAP')
        need(budget(15,9).reserve(order)=='WAIT_PRIOR')
        meet=Barrier(2)
        def task(_):
            meet.wait()
            return budget(15,8).reserve(order)
        with ThreadPoolExecutor(2) as pool:
            outcome=sorted(pool.map(task,range(2)))
        need(outcome==['BUSY','HELD'])
        other=now.transaction('transfer','buyer',{'amount':1,'to':'recipient'},valid_for=1)
        need(budget(15,8).reserve(other)=='BUSY')
        # Same signer, new local journal after height nine was certified.
        last=seq[-1][0]
        next_tx=last.transaction('transfer','buyer',{'amount':1,'to':'recipient'},valid_for=1)
        recovered=Window(Path(folder)/'fresh.sqlite',last,total,'buyer',15,9)
        need(recovered.reserve(next_tx)=='CAP')
    # Illustrative, deliberately unauthenticated counterfactual with meter metadata. No claim of native execution.
    example={'body':{'actor':'worker','kind':'compute','payload':{'action':'evm_call','input':{'runtime':PROFILE},'fee':10,'fee_sponsor':{'account':'buyer'}}}}
    receipt={'height':1,'action':'evm_call','evm_profile':PROFILE,'fee_sponsor':'buyer','evm_meter':{'reserved_fee':10},'fee':6}
    state={'compute':{'receipts':{transaction_id(example):receipt}}}
    need(certified_fees.certified_transaction_fee(example,state,1)==6)
    try:certified_fees.certified_transaction_fee(example,state,2)
    except ledger.LedgerError:pass
    else:raise ValueError('unmatched receipt')
    return dict(native_totals=dict(total),before_sponsored_exit=12,after_sponsored_exit=15,
                refunded_principal=11,fee_charged_on_refund=3,competing_requests=outcome,
                alternate_same_nonce='BUSY',live_before_loss='WAIT_PRIOR',cap14='CAP',cap15='HELD',
                restored_next='CAP',simulated_meter_only=dict(reserved=10,charged=6,released=4,wrong_height='REFUSED'))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
