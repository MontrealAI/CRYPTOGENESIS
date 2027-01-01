"""Separate H1 process preflight only. Write only to a new private directory."""
from pathlib import Path
import sqlite3,sys,json
from membership_lab import MembershipTrial, BoundLedger, roster_pin, verify_checkpoint
from research.operational_sovereignty.engine.exercise import manifest,read

def make(root,source):
    t=MembershipTrial(root,manifest(source))
    try:
        if len({p.pid for p,_,_ in t.links.values()})!=7:raise ValueError('process count')
        t.utc=1798761600
        t.do('owner',dict(ref='a'*64,recipient='provider',amount=200000,fee=9))
    finally:t.close()

def verify(root):
    item=read(root/'1')
    votes=0
    for name in ['v1','v2','v3','v4','checkpoint1','checkpoint2','checkpoint3']:
        db=(root/name/'ledger.sqlite3').resolve().as_uri()+'?mode=ro'
        with sqlite3.connect(db,uri=True) as c:
            origin=json.loads(c.execute('select value from metadata where key="genesis"').fetchone()[0])
            if name=='v1':
                ledger=BoundLedger(origin); pin=roster_pin(ledger)
                if ledger.commit(item['block'])!=item['receipt'] or ledger.state!=item['state']:raise ValueError('native divergence')
                verify_checkpoint(ledger,read(root/'witness-1'),None,pin)
            records=c.execute('select height,id,data from blocks').fetchall()
            if len(records)!=1 or records[0][:2]!=(1,ledger.tip) or json.loads(records[0][2])!=item['block'] or origin['origin']!=ledger.chain_id:
                raise ValueError('different store')
            votes+=c.execute('select count(*) from votes').fetchone()[0]
    return dict(scope='Separate one-block local process preflight only, no operating authority',
        validators=4,witnesses=3,matched_local_databases=7,durable_vote_records=votes,height=1,
        validators_signed=len(item['block']['certificate']),checkpoint_signers=len(read(root/'witness-1')['proof']),
        origin=ledger.chain_id,tip=ledger.tip,supply_atoms=sum(v['balance'] for v in ledger.state['accounts'].values()))
if __name__=='__main__':
    root=Path(sys.argv[1])
    if len(sys.argv)==3:make(root,Path(sys.argv[2]))
    print(json.dumps(verify(root),indent=2))
