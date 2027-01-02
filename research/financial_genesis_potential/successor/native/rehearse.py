"""Generate a fresh valueless local history with ephemeral TEST identities. Never persist keys."""
from potential import *
from binding import crypto
from pathlib import Path
import sys, json
from concurrent.futures import ThreadPoolExecutor

def save(path,x):
    path.write_bytes(canonical(x)+b'\n')
def sign_one(args):
    r,keys,data,c=args
    return r,{k.algorithm:c.sign(k,data) for k in keys}
class Lab:
    def __init__(self,mode='common'):
        self.c=crypto()
        self.keys={r:[self.c.generate(a) for a in L.PQ_ONLY_ALGORITHMS] for r in OWNERS+VS+ROLES}
        self.pub={r:L.make_policy(keys) for r,keys in self.keys.items()}
        self.thread=ThreadPoolExecutor(max_workers=4)
        x=instrument(self.pub,mode)
        self.seal=dict(body=x,approvals=self.sign(SEAL,message('seal',x)))
        self.l=Potential(self.seal,self.c)
    def sign(self,names,data):
        return dict(self.thread.map(sign_one,[(n,self.keys[n],data,self.c) for n in names]))
    def act(self,a,d,roles):
        b=reqbody(self.l,a,d)
        return dict(body=b,approvals=self.sign(roles,message('act',b)))
    def transfer(self,owner,to,amt,ledger=None):
        x=ledger or self.l
        body=x.transaction('transfer',owner,dict(to=to,amount=amt))
        return L.envelope(body,self.sign([owner],L.tx_message(body))[owner])
    def packet(self,item):
        b=self.l.prepare_block([item])
        return dict(block=dict(body=b,certificate=self.sign(VS[:3],self.l.finality_message(b))),
                    witnesses=self.sign(WS[:2],message('checkpoint',checkpoint(b))))

R=RS[:3]; G=GS[:3]
EXEC=['Operator']+R
VERIFY=['Supplier','Buyer']+R
BASEACT=EXEC+['Supplier','Buyer','F']
BORDER=BASEACT+['B']; GORDER=BASEACT+G
def settle(ref):
    return dict(ref=ref,effect=terms(ref)['effect'],original=digest('order',terms(ref)))
def approval(ref):
    return dict(ref=ref,original=digest('order',terms(ref)))
def first():
    return dict(roster=GS,readiness='verified-fixture-all-consent')
def delta(ref):
    return dict(ref=ref,reason='prior-settlement-uncertain',route='article-10',
                clearWhen='certified-reconciliation-and-competent-disposition')
def cancel(ref):
    return dict(ref=ref,reason='mutual-no-performance-no-pending-effect')
def balance(x):
    return {r:acc['balance'] for r,acc in sorted(x.state['accounts'].items())}
def record(x,item=None):
    b=item['body'] if item else {}
    m=x.state['potential']
    return dict(height=x.height,phase=m['phase'],action=b.get('action',b.get('kind','origin')),
                reference=b.get('payload',{}).get('ref',''),tip=x.tip,root=x.state_commitment(),
                owners=balance(x),**reconcile(x.state))
def read(path):
    return loads(path.read_bytes())
def recover(path,height,origin,head,c):
    l=Potential(read(path/'seal.json'),c)
    require(l.chain_id==origin,'origin mismatch')
    for n in range(1,height+1):
        l.commit(read(path/f'{n:03}.json'))
    require(l.tip==head,'last confirmed head unknown')
    return l

