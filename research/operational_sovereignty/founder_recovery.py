"""Disposable same-holder exercises for one isolated installed TEST pair.

Invoke with the installed omega317 and cryptogenesis modules on the same import
path. No credential material is read or persisted. Finality and every positive
or refused decision are evaluated by the installed engine.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic

from omega317.exercise import Trial, add, check, manifest, mandate, m, order, pay, read, replay, terms

MISSING = 'MISSING_OR_UNEXPECTED'
TARGETS = ('founder', *m.PAYERS)


def balances(t):
    return {n: row['balance'] for n,row in t.ledger.state['accounts'].items()}


def offline_work(t, grant, name):
    """A genuine covered TEST effect while the office key is unavailable."""
    office = t.keys.pop('founder')
    try:
        t.no(name+' reserved decision unavailable', 'strategy', dict(direction='unavailable'),
             omit=['founder'], reason=MISSING)
        t.no(name+' operator cannot direct', 'strategy', dict(direction='substitute'),
             omit=['founder'], extra=['operator'], reason=MISSING)
        t.no(name+' office veto unavailable', 'intervene', dict(id=grant['id'],effect='veto'),
             omit=['founder'], reason=MISSING)
        t.do('earn', order(grant,name))
        effect=m.next_effect(t.pd['claims'][name])
        t.no(name+' missing custody','settle',effect,omit=[grant['payer']],reason=MISSING)
        t.do('settle',effect)
        check('founder' not in t.events[-2]['roles'] and 'founder' not in t.events[-1]['roles'],
              'routine office signature')
    finally:
        t.keys['founder']=office


def loss(t, case, claim, post):
    """Remove all six signing capabilities before the first recovery request."""
    start=monotonic()
    before=balances(t)
    evidence=t.pd['claims'][claim]
    protected=t.pd['effects']
    old_veto=t.pd['veto']
    old_office=t.item('strategy',dict(direction='obsolete'))
    old_transfer=t.item('owner', dict(ref='old-'+case,recipient='provider',amount=1,fee=1))
    policies={n:t.ledger.state['accounts'][n]['policy'] for n in m.PAYERS}
    policies['founder']=t.pd['roles']['founder']
    for n in TARGETS:
        del t.keys[n]
    check(not set(TARGETS).intersection(t.keys),'credentials remain')
    # No owner enrollment identity is treated as a payment or recovery credential.
    for n in m.opening.OWNERS:
        t.keys.pop(n,None)
    report=dict(case=case)
    if post:
        missing=dict(seats=['gov1','gov2'])
        t.do('loss',missing)
        t.no('no ad hoc restoration','freeze',report,reason='NO_AUTHORITY')
        t.no('unavailable institutional authorization','discharge',m.next_effect(evidence),reason='NO_AUTHORITY')
        t.do('observe')
        t.no('no recovery by silence','return',missing,omit=['gov1'],reason=MISSING)
        t.do('return',missing)
        # One Governor remains unavailable. Four eligible incumbents can still
        # cover an uncontested recovery. The payment has a distinct conflict.
        t.do('loss',dict(seats=['gov5']))
        t.no('insufficient Governor votes','freeze',report,omit=['gov2'],reason='QUORUM_MISSING_governors')
    else:
        for group in ('cert','confirm'):
            t.no('missing independent '+group,'freeze',report,omit=[group+'1'],reason='QUORUM_MISSING_'+group)
    for role in ('witness','identity'):
        t.no(case+' lacks '+role,'freeze',report,omit=[role],reason=MISSING)
    t.no(case+' lacks independent review','freeze',report,omit=['review2'],reason='QUORUM_MISSING_review')
    t.do('freeze',report)
    check(set(t.pd['frozen'])==set(TARGETS),'incomplete containment')
    t.restart()
    for n in TARGETS:
        incoming=t.new('incoming',policies[n]['version']+1)
        data=dict(target=n,policy=incoming,case=case)
        t.no(case+' no possession '+n,'restore',data,omit=['incoming'],reason=MISSING)
        if n=='founder':
            t.no(case+' identity refusal','restore',data,omit=['identity'],reason=MISSING)
            if post:
                t.no('office lacks quorum','restore',data,omit=['gov1'],reason='QUORUM_MISSING_governors')
        else:
            t.no(case+' absent owner recovery '+n,'restore',data,omit=['backup-'+n],reason=MISSING)
            t.no(case+' office cannot replace custody '+n,'restore',data,
                 omit=['backup-'+n],extra=['founder'],reason=MISSING)
        t.do('restore',data)
        t.keys[n]=t.keys.pop('incoming')
        if n=='founder':
            check(set(t.pd['frozen'])==set(m.PAYERS),'office changed custody')
            t.no(case+' office cannot authorize personal transfer','owner',
                 dict(ref='forbidden',recipient='provider',amount=1,fee=1),
                 omit=['personal'],extra=['founder'],reason=MISSING)
        check(t.pd['claims'][claim]==evidence and t.pd['effects']==protected and t.pd['veto']==old_veto,
              'obligation, finality or veto changed')
    backups={n:t.new('next-'+n,t.pd['coverage']+1) for n in m.PAYERS}
    renewal=dict(case=case,backups=backups)
    t.no(case+' renewal not implicit','freeze',dict(case='uncovered'),reason='CASE_REUSE_OR_UNRENEWED')
    t.no(case+' no new Treasury backup','renew',renewal,omit=['next-treasury'],reason=MISSING)
    t.do('renew',renewal)
    for n in m.PAYERS:
        t.keys['backup-'+n]=t.keys.pop('next-'+n)
    check(not t.pd['frozen'] and not t.pd['recovery'] and balances(t)==before,'unsettled recovery')
    t.refuse(case+' old office draft',lambda:t.ledger.prepare_block([old_office]),'STALE_DECISION')
    t.refuse(case+' old personal draft',lambda:t.ledger.prepare_block([old_transfer]),'STALE_DECISION')
    t.do('strategy',dict(direction='restored-'+case))
    t.no(case+' founding route cannot return','terminate',reason='ALREADY_RETIRED')
    return round(1000*(monotonic()-start))


def run(folder, edition, profile):
    t=Trial(folder,edition,profile)
    first=terms('initial',split=True)
    t.do('mandate',mandate(first))
    t.do('authorize',first)
    offline_work(t,first,'bridge')
    t.do('intervene',dict(id='initial',effect='veto'))
    t.do('terminate')
    times={'gap':loss(t,'gap','bridge',False)}
    remainder=m.next_effect(t.pd['claims']['bridge'])
    t.no('no payment right during gap','discharge',remainder,reason='NO_AUTHORITY')
    for n in range(1,6):
        add(t,n,n==4)
    t.no('vetoed grant unavailable','settle',remainder,reason='FRESH_DISPOSITION_REQUIRED')
    t.no('withheld Treasury custody','discharge',remainder,omit=['treasury'],reason=MISSING)
    t.do('discharge',remainder)
    ordinary=terms('ordinary','security',until=110,independent=True)
    t.do('mandate',mandate(ordinary))
    t.do('authorize',ordinary)
    offline_work(t,ordinary,'service')
    t.do('earn',order(ordinary,'suspended'))
    t.do('intervene',dict(id='ordinary',effect='suspend'))
    times['ordinary']=loss(t,'ordinary','suspended',True)
    remaining=m.next_effect(t.pd['claims']['suspended'])
    t.no('no vote from an interested seat','discharge',remaining,reason='QUORUM_MISSING_governors')
    t.do('owner',dict(ref='unaffected',recipient='provider',amount=1,fee=1))
    t.do('return',dict(seats=['gov5']))
    t.no('suspended grant remains invalid','settle',remaining,reason='FRESH_DISPOSITION_REQUIRED')
    t.no('withheld Security custody','discharge',remaining,omit=['security'],reason=MISSING)
    t.do('discharge',remaining)
    t.no('no second discharge','discharge',remaining,reason='NOT_DUE')
    add(t,6)
    check(not any(name.startswith('gov') for name in t.events[-1]['roles']),'vote on pure addition')
    t.finish(times)
    return dict(edition=t.edition,origin=t.origin,profile=profile,height=t.ledger.height,tip=t.ledger.tip)


def verify(folder, edition, pin):
    check(edition==pin['edition'] and pin['profile'] in m.PROFILES,'wrong edition or profile')
    ledger=replay(folder,edition,pin['profile'],pin['origin'],pin['height'],pin['tip'])
    pd=ledger.state['operating']
    check(pd['first'] and pd['retired']<pd['first'] and pd['terminal']=='terminated','founding chronology')
    check(pd['coverage']==3 and pd['history']==['gap','ordinary'] and not pd['recovery'] and
          not pd['frozen'] and not pd['absent'],'recovery state')
    check(pd['direction']=='restored-ordinary' and len(pd['seats'])==6 and pd['veto']==['initial'],
          'protected office state')
    check(set(pd['effects'])=={'bridge:1','bridge:2','service:1','suspended:1'} and
          all(c['status']=='paid' for c in pd['claims'].values()),'claims or installments')
    check(sum(r['balance'] for r in ledger.state['accounts'].values())==10**18,'supply')
    check(all(ledger.state['accounts'][n]['policy']['version']==3 and
              pd['roles']['backup-'+n]['version']==3 for n in m.PAYERS)
          and pd['roles']['founder']['version']==3,'replacement or renewal')
    recoveries=[]
    for h in range(1,pin['height']+1):
        row=read(folder/str(h))
        tx=row['block']['body']['transactions'][0]
        act=tx['body']['action']
        if act in ('earn','settle'):
            check('founder' not in tx['signatures'],'routine Founder signature')
        if act in ('freeze','restore','renew'):
            previous=read(folder/str(h-1))['state']
            current=row['state']
            check(all(previous['accounts'][n]['balance']==a['balance'] for n,a in current['accounts'].items()),
                  'recovery moved funds')
            check(all(previous['operating'][k]==current['operating'][k] for k in
                      ('claims','effects','veto','queue','direction','first','retired')),'recovery altered rights')
            if act=='restore':
                check('incoming' in tx['signatures'],'missing possession')
                recoveries.append(tx['body']['data']['target'])
    check(Counter(recoveries)==Counter({k:2 for k in TARGETS}),'missing separate recovery')
    return dict(status='TEST_ONLY_VERIFIED',retired=pd['retired'],first=pd['first'],proof=pin,
                recoveryCounts=dict(Counter(recoveries)),coverage=pd['coverage'],authority=False,
                limitation='One administrator, synthetic identities and temporary absence. No real recovery service.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--generate',action='store_true')
    group.add_argument('--checkpoints',type=Path)
    args=parser.parse_args()
    ed=manifest(args.manifest)
    if args.generate:
        pin=run(args.folder,ed,args.profile)
        (args.folder/'checkpoint.json').write_bytes(m.codec.canonical(pin))
    else:
        pin=read(args.checkpoints)
    check(pin['profile']==args.profile,'wrong selected profile')
    print(json.dumps(verify(args.folder,ed,pin),indent=2))
