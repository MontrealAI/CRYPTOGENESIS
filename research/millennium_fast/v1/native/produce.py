"""Isolated sample of real R3.18 TEST transfers driven by a projection of the monthly ledger.
Requires the original mixed laboratory and the authenticated R3.18 private source.
Output is only the public proof projection; no wallet or private source is serialized.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from time import perf_counter_ns
from copy import deepcopy
from hashlib import sha256
import csv, json, sys, zipfile
from cryptogenesis import ledger as L, codec, wallet
from century_lab import CenturyTrial, handoff_data, need
from membership_lab import BoundLedger, claim, roster_pin, verify_checkpoint, CHECKPOINT, WITNESSES
from research.operational_sovereignty.engine import exercise as e, model as m

import gzip
from research.genesis_test.constitutional_experiment.newnet import program
from sovereign_compute import assets

def projection(path):
    months=(0,6,36,480,481,1199,1200,1919,1920,1923,2280,2760,3120,3126,3600,3601,3602,5880,5892,8400,10440,11999)
    with gzip.open(path,'rt',newline='',encoding='utf8') as stream:
        rows=list(csv.DictReader(stream))
    need(len(rows)==12000,'calendar')
    out=[]
    for t in months:
        r=rows[t]
        p={k:int(r[k]) for k in ('t','first','accepted','onchain','unitAtoms','feeAtoms')}
        p['date']=r['date']
        p['event']=r['event']
        need(p['t']==t and p['accepted']>=p['onchain']>=0,'demand')
        need((p['onchain']==0)==(t in {480,1920,3120,3600,3601,5880}) and p['unitAtoms']==1000 and p['feeAtoms']==9,'profile')
        out.append(p)
    return dict(samples=out,delegation=next(int(r['t']) for r in rows if 'delegation' in r['event'].split('|')),
                historical_report_sha256='3cb6985f1163dc4357cb58a09f72a5dd62ec4db613d127769ee367504699a852',
                rule='one first accepted on-chain order per nonempty selected month')

def at(t):
    return int(datetime(2027+t//12,1+t%12,1,tzinfo=timezone.utc).timestamp())

class Sample(CenturyTrial):
    def submit(self,item,interrupt=False,**kw):
        start=perf_counter_ns()
        body=self.ledger.prepare_block([item])
        roster=sorted(self.ledger.state['validators'])
        if 'v5' in roster:roster=['v2','v3','v5']
        msg=self.ledger.finality_message(body)
        cert={n:wallet.sign_message(self.crypto,self.keys[n],msg) for n in roster[:self.ledger.quorum]}
        block=dict(body=body,certificate=cert)
        if interrupt:
            self.refuse('two votes refused',lambda:self.ledger.commit(dict(body=body,certificate=dict(list(cert.items())[:2]))))
        receipt=self.ledger.commit(block)
        statement=claim(self.ledger,self.roster_pin)
        proof={w:wallet.sign_message(self.crypto,self.keys[w],CHECKPOINT+codec.canonical(statement)) for w in WITNESSES[:2]}
        record=dict(claim=statement,proof=proof)
        verify_checkpoint(self.ledger,record,None,self.roster_pin)
        us=(perf_counter_ns()-start)//1000
        h=self.ledger.height
        need(sum(a['balance'] for a in self.ledger.state['accounts'].values())==10**18,'supply')
        row=dict(block=block,receipt=receipt,checkpoint=record)
        (self.root/str(h)).write_bytes(codec.canonical(row))
        self.events.append(dict(height=h,month=self.month,action=item['body'].get('action',item['body']['kind']),
                                block_bytes=len(codec.canonical(block)),proof_bytes=len(codec.canonical(row)),
                                certificate_bytes=len(codec.canonical(cert)),checkpoint_bytes=len(codec.canonical(record)),
                                certification_us=us))
        print('TEST',h,self.month,self.events[-1]['action'],flush=True)
        return receipt

    def cold(self):
        # All hot ledger state is discarded. Recover solely from original and certified history.
        goal=self.ledger.tip; height=self.ledger.height
        self.ledger=None
        restored=BoundLedger(e.read(self.root/'bound.json'))
        for h in range(1,height+1):
            r=e.read(self.root/str(h))
            need(restored.commit(r['block'])==r['receipt'],'receipt')
            verify_checkpoint(restored,r['checkpoint'],None,self.roster_pin)
        need(restored.tip==goal,'recovery')
        self.ledger=restored

def execute(root,source,projection):
    t=Sample(root,e.manifest(source))
    def tick(month):
        t.month=month; t.utc=at(month)
    tick(0)
    samples={s['t']:s for s in projection['samples']}
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    digest=sha256(codec.canonical(projection)).hexdigest()
    funding=sum(p['unitAtoms']+p['feeAtoms'] for p in samples.values() if p['onchain'])
    t.do('owner',dict(ref=digest,recipient='provider',amount=funding+29,fee=9))
    for n,amt in [('buyer',funding),('seller',1)]:
        policy=t.new(n)
        t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=amt,fee=14,policy=policy)),n))
    def pay(month):
        tick(month)
        p=samples[month];need(p['onchain']>0,'no selected demand')
        b=t.ledger.transaction('transfer','buyer',dict(to='seller',amount=p['unitAtoms'],fee=p['feeAtoms']))
        return t.add_native(b)
    first=pay(0);t.submit(first)
    initial=t.ledger.tip
    t.submit(pay(6))
    tick(projection['delegation'])
    need(6<t.month<36,'delegation fixture outside interval')
    for i in range(1,5):e.add(t,i,ready=i==4)
    need(t.pd['first']==t.pd['retired']==9,'founding')
    t.no('retired mandate cannot resume','terminate',reason='ALREADY_RETIRED')
    t.submit(pay(36))
    backup=t.new('backup-buyer')
    b=t.ledger.transaction('set_recovery','buyer',dict(policy=backup))
    t.refuse('missing backup proof',lambda:t.ledger.prepare_block([t.add_native(b)]),'proof of possession')
    t.submit(t.add_native(b,'backup-buyer'))
    tick(480)
    t.cold()
    t.submit(pay(481),interrupt=True)
    t.submit(pay(1199))
    t.submit(pay(1200))
    # The seller spends a portion of actual TEST from prior purchases.
    # These two in-application objects have no monetary issuance authority.
    app=program.journey(t.ledger,'seller','buyer',lambda b:t.submit(t.add_native(b)))
    t.submit(pay(1919))
    tick(1920)
    need(not samples[1920]['onchain'],'partition')
    t.submit(pay(1923),interrupt=True)
    tick(2280)
    old=t.keys.pop('buyer')
    policy=t.new('new-buyer',2)
    b=t.ledger.transaction('recover','buyer',dict(policy=policy))
    t.submit(L.envelope(b,wallet.sign_message(t.crypto,t.keys['backup-buyer'],L.tx_message(b)),
                           wallet.sign_message(t.crypto,t.keys['new-buyer'],L.proof_message(b))))
    t.keys['buyer']=t.keys.pop('new-buyer')
    b=t.ledger.transaction('transfer','buyer',dict(to='seller',amount=1,fee=9))
    stale=L.envelope(b,wallet.sign_message(t.crypto,old,L.tx_message(b)))
    t.refuse('replaced buyer credential',lambda:t.ledger.prepare_block([stale]),'signature')
    t.submit(pay(2280))
    tick(2760)
    data=handoff_data('v1','v5',t.new('v5'))
    for label in ('incoming','founder','review1'):
        t.refuse('missing '+label+' approval',lambda:t.ledger.prepare_block([t.handoff(data,(label,))]))
    t.submit(t.handoff(data),interrupt=True)
    t.keys.pop('v1')
    t.submit(pay(2760))
    tick(3120)
    need(not samples[3120]['onchain'],'archive loss')
    before=t.ledger.height
    t.cold()
    need(t.ledger.height==before and e.read(root/'4')['receipt']['block_hash']==initial,'lost payment')
    pending=pay(3126)
    t.submit(pending,interrupt=True)
    for tx in [first,pending]:
        t.refuse('previously certified payment replay',lambda:t.ledger.prepare_block([tx]))
    before={a:r['balance'] for a,r in t.ledger.state['accounts'].items()}
    t.recover('infrastructure',disappear=True)
    need(before=={a:r['balance'] for a,r in t.ledger.state['accounts'].items()},'changed ownership balance')
    # Reserve the prior service before governance capacity drops.
    tick(3599)
    g=e.terms('availability','security',until=t.ledger.height+15,independent=True)
    t.do('mandate',e.mandate(g,until=t.ledger.height+25,ceiling=436))
    t.do('authorize',g);t.do('earn',e.order(g,'verified'))
    due=m.next_effect(t.pd['claims']['verified'])
    tick(3600)
    t.do('loss',dict(seats=['gov1','gov2']))
    t.no('absence not permanent vacancy','loss',dict(seats=['gov1','gov2'],permanent=True))
    t.no('founding retirement survives loss','terminate',reason='ALREADY_RETIRED')
    t.do('settle',due)
    t.no('duplicate prior obligation','settle',due)
    tick(3601)
    t.do('return',dict(seats=['gov1','gov2']))
    t.submit(pay(3602))
    tick(5880)
    need(not samples[5880]['onchain'],'evaluator unavailable')
    t.submit(pay(5892))
    t.submit(pay(8400))
    tick(10440)
    invalid=t.ledger.transaction('transfer','treasury',dict(to='seller',amount=1,fee=9))
    t.refuse('direct reserve debit',lambda:t.ledger.prepare_block([t.add_native(invalid)]),'PROTECTED_CONSTITUTIONAL_ACTOR')
    t.submit(pay(10440))
    t.submit(pay(11999))
    tick(12000);t.do('observe')
    need(assets.inspect(t.ledger,1,2,'buyer')['balance']=='1','lost unique object')
    need(assets.inspect(t.ledger,1,1,'buyer')['balance']=='37','lost lot')
    need(t.ledger.state['accounts']['buyer']['balance']==0,'escrow')
    t.refuse('first payment after millennium',lambda:t.ledger.prepare_block([first]))
    summary=dict(profile='Common-controller native TEST, direct certificates and witnessed checkpoints, modeled dates',
                 origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,edition=t.edition,
                 first_payment_tip=initial,projection_sha256=digest,projection=projection,application=app,observations=t.events,refusals=t.failures)
    return summary

def main(data,source,out):
    out.mkdir(mode=0o700)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)/'trial'
        result=execute(root,source,projection(data))
        with zipfile.ZipFile(out/'proof.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as dest:
            for name in ['bound.json','opening-prior',*map(str,range(1,result['height']+1))]:
                dest.write(root/name,name)
        result['proof_sha256']=sha256((out/'proof.zip').read_bytes()).hexdigest()
        (out/'run.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
