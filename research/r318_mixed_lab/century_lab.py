"""CENTURY Ω: signed native execution with modeled Gregorian constitutional time.

Distinct disposable origin, exact frozen R3.18 membership adapter, common administration.
Direct quorum certification, not network round/custody qualification.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse,json
from copy import deepcopy
from cryptogenesis import codec, ledger as L, wallet
from research.operational_sovereignty.engine import exercise as e, model as m
from membership_lab import MembershipTrial,BoundLedger,pin
from sovereign_compute import native

def need(ok,msg):
    if not ok:raise ValueError(msg)

def utc(year):
    return int(datetime(year,1,1,tzinfo=timezone.utc).timestamp())

def date_of(t):
    return datetime.fromtimestamp(t,tz=timezone.utc).isoformat()

def handoff_data(out,inc,policy):
    return dict(outgoing=out,incoming=inc,policy=policy,facts=dict(grounds='voluntary-resignation',outgoingConsent=True,incomingConsent=True,
      qualification='local-replay-and-native-vote-fixture',custody='single-controller-local-fence-fixture',
      funding='existing-disposable-lab-funded-no-compensation',duty='native-certification',
      term='disposable-origin-until-lawful-retirement',exit='read-only-retired-store',renewal='new-ordinary-approval',
      alternates='remaining-native-quorum',notice='exact-proposal-disclosed-to-affected-holders',rights='unchanged-no-payee-or-property-transfer',
      control='common-lab-administration',challenge='no-unresolved-objection-in-fixture',failure='hold-without-predecessor-quorum'))

class CenturyTrial(MembershipTrial):
    def start(self,name):
        # This campaign signs via the current certified roster, not prior RPC or Peer workers.
        pass
    def submit(self,item,interrupt=False,**kw):
        h=self.ledger.height+1;body=self.ledger.prepare_block([item])
        roster=sorted(self.ledger.state['validators'])
        cert={n:wallet.sign_message(self.crypto,self.keys[n],self.ledger.finality_message(body)) for n in roster[:self.ledger.quorum]}
        if interrupt:
            short=dict(body=body,certificate=dict(list(cert.items())[:-1]))
            self.refuse('native subquorum rejected',lambda:self.ledger.commit(short))
        receipt=self.ledger.commit(dict(body=body,certificate=cert));s=self.ledger.state
        need(sum(a['balance'] for a in s['accounts'].values())+native.locked_supply(s)==10**18,'CONSERVATION')
        need(s['operating']['first'] is None or s['operating']['retired'] is not None,'FOUNDING_NOT_RETIRED')
        (self.root/str(h)).write_bytes(codec.canonical(dict(block=dict(body=body,certificate=cert),receipt=receipt,state=s)))
        self.events.append(dict(height=h,utc=s['operating']['clock'],action=item['body'].get('action',item['body']['kind']),
                                certifiers=list(cert),tip=self.ledger.tip,revision=s['operating']['revision'],roster=sorted(s['validators']),
                                recovery=s['operating']['coverage']))
        print('CERTIFIED',h,date_of(s['operating']['clock']),self.events[-1]['action'],flush=True)
        return receipt
    def replay(self):
        l=BoundLedger(self.bound)
        for h in range(1,self.ledger.height+1):
            record=e.read(self.root/str(h));receipt=l.commit(record['block'])
            need(l.state==record['state'] and receipt==record['receipt'],'REPLAY_DIVERGENCE')
        need(l.state==self.ledger.state and l.tip==self.ledger.tip,'REPLAY_TIP')
        return l
    def restart(self):
        self.ledger=self.replay()

def campaign(root,source,years):
    t=CenturyTrial(root,e.manifest(source));need(not t.links,'DIRECT_SCOPE')
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.utc=utc(2027)
    t.do('owner',dict(ref='origin-fund',recipient='provider',amount=10000000,fee=9))
    for n in ('centuryvisitor','centuryagent'):
        p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=2000000,fee=14,policy=p)),n))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    need(t.pd['first']==t.pd['retired']==7,'FIRST_G')
    t.no('expired founding mandate cannot revive','terminate',reason='ALREADY_RETIRED')
    old_signed=t.add_native(t.ledger.transaction('transfer','centuryvisitor',dict(to='centuryagent',amount=888,fee=9)))
    t.submit(old_signed)
    initial=t.ledger.tip
    annual=[]
    # Each year independently signed at exact UTC Jan1. Decade events alternate direction;
    # each 25th year performs full Founder + five-allocation restoration; rotation every 20.
    # Pending reserve obligations survive temporary governance unavailability every 10 years.
    # Calendar scope is action UTC; genesis has no native certified-time field.
    for n in range(1,years+1):
        t.utc=utc(2027+n)
        t.do('observe')
        annual.append(dict(year=2027+n,height=t.ledger.height,tip=t.ledger.tip,utc=t.utc))
        if n%10==0:
            t.refuse('old participant payment duplicate',lambda:t.ledger.prepare_block([old_signed]))
            if n%20==0:
                out=sorted(t.ledger.state['validators'])[0]
                inc='v'+str(4+n//20)
                d=handoff_data(out,inc,t.new(inc))
                t.refuse('missing incoming possession',lambda:t.ledger.prepare_block([t.handoff(d,('incoming',))]))
                accounts=t.ledger.state['accounts'];t.submit(t.handoff(d),interrupt=True)
                need(accounts==t.ledger.state['accounts'] and out in t.ledger.state['retired_validators'],'MEMBERSHIP_PROPERTY')
                body=t.ledger.prepare_block([t.item('observe')])
                vote=dict(validator=out,block_id=L.block_id(body),signatures=wallet.sign_message(t.crypto,t.keys[out],t.ledger.finality_message(body)))
                t.refuse('retired validator vote',lambda:t.ledger.validate_vote(body,vote))
            a,b=('centuryvisitor','centuryagent') if n%20 else ('centuryagent','centuryvisitor')
            t.submit(t.add_native(t.ledger.transaction('transfer',a,dict(to=b,amount=17+n,fee=9))))
            # Reserve claim admitted under ordinary governance; temporary Governor loss must not erase it.
            g=e.terms('claim'+str(n),'security',until=t.ledger.height+15,independent=True)
            t.do('mandate',e.mandate(g,until=t.ledger.height+25,ceiling=436))
            t.do('authorize',g);ref='work'+str(n);t.do('earn',e.order(g,ref))
            due=m.next_effect(t.pd['claims'][ref])
            t.do('loss',dict(seats=['gov1','gov2']))
            t.no('temporary loss not permanent vacancy','loss',dict(seats=['gov1','gov2'],permanent=True))
            t.no('no revival after temporary loss','terminate',reason='ALREADY_RETIRED')
            t.do('settle',due)
            t.no('duplicate settled obligation','settle',due)
            t.do('return',dict(seats=['gov1','gov2']))
            need(t.pd['claims'][ref]['status']=='paid','OBLIGATION')
        if n%25==0:
            prev={k:t.ledger.state['accounts'][k]['balance'] for k in m.PAYERS}
            t.recover('year'+str(n),disappear=True)
            need(prev=={k:t.ledger.state['accounts'][k]['balance'] for k in m.PAYERS},'RECOVERY_PROPERTY')
        if n%20==0:
            t.utc-=1
            t.no('modeled UTC must not go backwards','observe')
            t.utc+=1
        # At each year preserve actual exact state and authority, not a fabricated time estimate.
    need(t.pd['clock']==utc(2027+years),'FINAL_CLOCK')
    summary=dict(scope='signed common-admin research with modeled action UTC, untimed native block profile; no civilizational prediction, independent custody or production claim',
                 start=2027,end=2027+years,years=years,origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,
                 initial_payment_tip=initial,annual=annual,events=t.events,refusals=t.failures,
                 first=t.pd['first'],retired=t.pd['retired'],recovery_generations=t.pd['coverage']-1,
                 validator_replacements=len(t.pd['membershipHistory']),retired_validators=t.ledger.state['retired_validators'],
                 settled_claims=sum(c['status']=='paid' for c in t.pd['claims'].values()),
                 final_supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
    (root/'summary.json').write_bytes(codec.canonical(summary))
    print('HORIZON',json.dumps({k:v for k,v in summary.items() if k not in ('events','annual','refusals')},indent=2),flush=True)
    # Full separate verifier required; producer verifies exact native history here too.
    t.replay()
    print('PRODUCER_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--years',type=int,default=100)
    a=p.parse_args();need(a.years in (100,1000),'declared horizon');campaign(a.root,a.source,a.years)
