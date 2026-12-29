"""Active-plan recovery and clock-expiry companion. A separate disposable origin."""
import argparse
import json
from pathlib import Path
from time import monotonic

from .exercise import Trial, check, manifest, terms, order, m


def exercise(t):
    elapsed = t.recover('active')
    check(t.pd['retired'] is None and t.pd['coverage']==2, 'changed authority')
    a = terms('allowed')
    t.no('named recipient changed','authorize',dict(a,recipient='operator'),reason='STANDING_AUTHORITY')
    t.no('grant ends after origin limit','authorize',dict(a,until=25),reason='FOUNDING_SCOPE')
    t.no('gross founding limit','authorize',dict(a,cap=2001),reason='FOUNDING_SCOPE')
    t.do('authorize',a)
    t.no('wrong proof','earn',dict(order(a,'bad-proof'),evidence='rejected'),reason='UNPROVEN_SERVICE')
    t.do('earn',order(a,'earned'))
    pending = t.item('settle',dict(claim='earned'))
    t.no('committee cannot create title','owner',dict(ref='invented',amount=1,fee=9,recipient='provider'),
         omit=['personal'],extra=['cert1','cert2','cert3'],reason='MISSING_OR_UNEXPECTED')
    # One linked term is rejected even when the nominee otherwise consents.
    for i in range(1,4):
        seat = 'gov'+str(i)
        t.do('appoint',dict(seat=seat,policy=t.new('incoming'),eligible=True,linked=False,ready=False))
        t.keys[seat] = t.keys.pop('incoming')
    while t.ledger.height < m.TERMS['foundingThrough']:
        t.do('observe')
    t.no('expired institutional authority','settle',dict(claim='earned'),reason='NO_AUTHORITY')
    t.do('observe')
    check(t.pd['terminal']=='expired' and t.pd['retired']==25, 'expiry boundary')
    t.refuse('no pre-expiry permit replay',lambda:t.ledger.prepare_block([pending]))
    t.no('cannot spend after expiry','authorize',terms('denied',until=100),reason='NO_AUTHORITY')
    after = t.recover('expired')
    t.do('appoint',dict(seat='gov4',policy=t.new('incoming'),eligible=True,linked=False,ready=True))
    t.keys['gov4']=t.keys.pop('incoming')
    t.no('expired standing instruction','settle',dict(claim='earned'),reason='FRESH_DISPOSITION')
    t.do('discharge',dict(claim='earned'))
    t.restart()
    check(t.pd['first']>t.pd['retired'] and t.pd['coverage']==3 and t.pd['claims']['earned']['status']=='paid',
          'expiry exercise')
    result=dict(origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,edition=t.edition,profile=t.profile,
                events=t.events,refusals=t.failures,build=m.build(),recoveryElapsedMs={'active':elapsed,'expired':after},
                elapsedMs=round(1000*(monotonic()-t.zero)),limit='Single-controller synthetic companion')
    (t.root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('manifest',type=Path)
    args=parser.parse_args()
    exercise(Trial(args.root,manifest(args.manifest),m.PROFILES[0]))
