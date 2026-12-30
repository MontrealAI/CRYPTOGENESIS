"""Separate TEST receipt exercise for per-installment protective holds. No external intake."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .exercise import (Trial, add, check, close_bridge, mandate, manifest, m, order, pay,
                       read, replay, split_claim, terms)


DAY = 86400


def synthetic(label):
    """Disposable test material only. Never pass personal information."""
    return sha256(('fixture-only/' + label).encode()).hexdigest()


def note(name, action, **extra):
    return dict(case=synthetic(name), evidence=synthetic(name+'/'+action), **extra)


def record(t, name, claim):
    c = t.pd['claims'][claim]
    draw = m.next_effect(c)
    filing = note(name, 'file', claim=claim, effect=draw['effect'], reservation=c['reservation'],
                  received=t.utc)
    t.no('changed reservation '+name, 'casefile', dict(filing, reservation='other'), reason='WRONG_CASE_SCOPE')
    t.no('missing intake attestation '+name, 'casefile', filing, omit=['witness'], reason='MISSING_OR_UNEXPECTED')
    t.do('casefile', filing)
    check(not m.effect_held(t.pd, draw['effect']), 'filing cannot authorize a hold')
    t.no('duplicate case '+name, 'casefile', filing, reason='WRONG_CASE_SCOPE')
    return draw


def blocked(t, draw, where):
    for action in ('settle', 'discharge'):
        t.no(where+' '+action, action, draw, reason='EFFECT_UNDER_REVIEW')


def confirm(t, name, before):
    scope = note(name, 'hold')
    t.no('missing review '+name, 'casehold', scope, omit=['review1'], reason='QUORUM_MISSING_review')
    t.no('challenged provider '+name, 'casehold', scope, extra=['provider'], reason='MISSING_OR_UNEXPECTED')
    t.no('interested reviewer '+name, 'casehold', scope, omit=['review3'], extra=['review4'], reason='CONFLICT')
    if before:
        for panel in ('cert','confirm'):
            t.no('missing '+panel, 'casehold', scope, omit=[panel+'1'], reason='QUORUM_MISSING_'+panel)
        t.no('founding capacity cannot order hold', 'casehold', scope,
             extra=['founder'], reason='MISSING_OR_UNEXPECTED')
    else:
        t.no('missing governor quorum','casehold',scope,omit=['gov5'],reason='QUORUM_MISSING_governors')
        t.no('interested governor','casehold',scope,omit=['gov5'],extra=['gov4'],reason='CONFLICT')
    t.do('casehold', scope)
    t.no('duplicated hold '+name, 'casehold', scope, reason='NO_OPEN_EFFECT')


def exercise(t):
    first, second = split_claim(t)
    check(record(t,'initial','bridge')==second,'unexpected installment')
    confirm(t,'initial',True)
    blocked(t,second,'founding')
    t.no('no assignment','casehearing',note('initial','hearing',result='sustain'),reason='ASSIGNMENT_REQUIRED')
    t.utc += 2*DAY
    t.do('caseassign',note('initial','assignment'))
    case=t.pd['distributionCases'][synthetic('initial')]
    check(case['reasonsDue']==case['received']//DAY+30,'late acknowledgment moved deadline')
    for i in range(1,6):
        add(t,i,i==4)
    blocked(t,second,'after handoff')
    t.do('owner',dict(ref='unrelated',amount=1,fee=9,recipient='provider'))
    t.utc += 5*DAY
    t.do('casestatus',note('initial','weekly'))
    timings={'post':t.recover('rekey')}
    t.restart()
    blocked(t,second,'after rekey and replay')
    alerts=m.distribution_alerts(t.pd)
    check(len(alerts)==1 and alerts[0]['reserved']==65 and alerts[0]['principalDue']==60
          and alerts[0]['feeRoom']==5 and alerts[0]['blocked'] and not alerts[0]['permission'],
          'unpaid position after recovery')
    finding=note('initial','reasons',result='sustain')
    t.no('hold approver cannot judge','casehearing',finding,omit=['hearing'],extra=['review1'],
         reason='MISSING_OR_UNEXPECTED')
    t.no('no payment remedy','casehearing',dict(finding,result='pay'),reason='OUTSIDE_REMEDY')
    t.no('no premature appeal','caseappeal',finding,reason='NO_APPEAL_BASIS')
    t.do('casehearing',finding)
    blocked(t,second,'upheld')
    appeal=note('initial','appeal',result='lift')
    t.no('no self-review','caseappeal',appeal,omit=['appeal'],extra=['hearing'],reason='MISSING_OR_UNEXPECTED')
    before=t.ledger.state['accounts']
    t.do('caseappeal',appeal)
    check(t.ledger.state['accounts']==before,'disposition cannot debit')
    t.no('appeal final','caseappeal',appeal,reason='FINAL_APPEAL_RECORDED')
    close_bridge(t,first,second)
    g=terms('ordinary-hold','security',until=110,independent=True)
    t.do('mandate',mandate(g))
    t.do('authorize',g)
    t.do('earn',order(g,'reviewable'))
    draw=record(t,'ordinary','reviewable')
    pending=t.item('settle',draw)
    t.do('caseassign',note('ordinary','assigned'))
    confirm(t,'ordinary',False)
    t.refuse('stale prepared payment',lambda:t.ledger.prepare_block([pending]),'EFFECT_UNDER_REVIEW')
    blocked(t,draw,'ordinary')
    seats=dict(seats=['gov1','gov2'])
    t.do('loss',seats)
    t.no('no new hold through loss','casehold',note('ordinary','loss'),reason='NO_AUTHORITY')
    blocked(t,draw,'prior independent settlement during loss')
    t.do('return',seats)
    t.utc += 31*DAY
    t.do('observe')
    blocked(t,draw,'missed deadlines and return')
    late=m.distribution_alerts(t.pd)
    check(any(row['blocked'] and row['escalated']==['reasons','status'] and row['reserved']==109
              for row in late),'escalation or coverage missing')
    t.no('no late original disposition','casehearing',note('ordinary','late',result='lift'),
         reason='REFER_TO_APPEAL')
    t.do('caseappeal',note('ordinary','escalated',result='lift'))
    pay(t,'reviewable')
    t.no('paid effect remains final','settle',draw,reason='NOT_DUE')
    t.finish(timings)
    return dict(initial=alerts,overdue=late,closing=m.distribution_alerts(t.pd))


def notice_packet(t, name):
    """Write and read the two isolated actor inboxes. Receipts carry no payment authority."""
    key=synthetic(name)
    payload=m.notice_for(t.origin,t.pd,key)
    digest=m.notice_id(payload)
    data=dict(case=key,evidence=digest)
    t.no('changed delivery '+name,'casenotice',dict(data,evidence=synthetic('not delivered')),reason='NOTICE_MISMATCH')
    for who in (payload['recipient'],payload['payer']):
        inbox=t.root/'inbox'/who
        inbox.mkdir(exist_ok=True,parents=True,mode=0o700)
        path=inbox/(digest+'.notice')
        with path.open('xb') as out:
            out.write(m.codec.canonical(payload))
        received=read(path)
        check(received==payload,'wrong notice')
        ack=dict(kind='TEST-received-only',origin=t.origin,actor=who,notice=m.notice_id(received),
                 utc=t.utc,authority=False)
        receipt=dict(body=ack,signatures=t.approve(ack,[who])[who])
        with path.with_suffix('.receipt').open('xb') as out:
            out.write(m.codec.canonical(receipt))
        verify_ack(t.ledger,t.ledger.state['accounts'][who]['policy'],path,payload,who,t.utc)
    t.do('casenotice',data)


def verify_ack(ledger, policy, path, payload, who, by):
    msg=read(path)
    check(msg==payload,'different notice terms')
    ack=read(path.with_suffix('.receipt'))
    body=ack['body']
    check(body==dict(kind='TEST-received-only',origin=ledger.chain_id,actor=who,
                     notice=m.notice_id(payload),utc=body['utc'],authority=False)
          and type(body['utc']) is int and payload['received']<=body['utc']<=by,'different receipt')
    ledger._authorize(policy,ack['signatures'],m.message(who,body),[],all_keys=True)


def verify_dispute(root, pin, edition):
    check(pin['edition']==edition and pin['profile'] in m.PROFILES,'wrong profile or edition')
    chain=replay(root,edition,pin['profile'],pin['origin'],pin['height'],pin['tip'])
    prior=None
    checks=0
    observed=[]
    for h in range(1,pin['height']+1):
        row=read(root/str(h))
        cmd=row['block']['body']['transactions'][0]['body']
        d,a=cmd['data'],cmd['action']
        if a.startswith('case'):
            check(row['state']['accounts']==prior['accounts'],'a case moved funds')
        if a=='casenotice':
            payload=m.notice_for(chain.chain_id,prior['operating'],d['case'])
            check(m.notice_id(payload)==d['evidence'],'notice commitment')
            for who in (payload['payer'],payload['recipient']):
                verify_ack(chain,prior['accounts'][who]['policy'],
                           root/'inbox'/who/(d['evidence']+'.notice'),payload,who,cmd['utc'])
                checks+=1
        if a in ('settle','discharge'):
            check(not any(t['blocked'] for t in m.distribution_alerts(prior['operating'])
                          if t['effect']==d['effect']),'payment during dispute')
            observed.append(d['effect'])
        prior=row['state']
    cases=chain.state['operating']['distributionCases']
    check(cases and checks==2*len(cases) and all(x['notice'] for x in cases.values()),'missing notice')
    check(len(set(observed))==len(observed),'repeated settlement')
    return dict(status='TEST_REPLAY_AND_INBOX_RECEIPTS_VERIFIED',height=pin['height'],
                origin=pin['origin'],profile=pin['profile'],tip=pin['tip'],edition=edition,
                actorReceipts=checks,effects=observed,authority=False)


def contest(t,name,draw,material,prior=None):
    claim=t.pd['claims'][draw['claim']]
    data=note(name,'referral',claim=draw['claim'],effect=draw['effect'],reservation=claim['reservation'],
              received=t.utc,material=material,prior=prior)
    t.no('unsupported doubt '+name,'casecontest',dict(data,material=[],prior=None),reason='NO_SPECIFIC_GROUND')
    t.no('unrelated prior '+name,'casecontest',dict(data,prior='wrong:1'),reason='UNRELATED_ORIGINAL_EFFECT')
    t.no('no verifier '+name,'casecontest',data,omit=['operator'],reason='MISSING_OR_UNEXPECTED')
    t.do('casecontest',data)


def barrier(t,draw,*causes):
    code='+'.join(sorted(causes))
    for action in ('settle','discharge'):
        t.no('blocked '+action+' '+code,action,draw,reason=code)


def reconcile(t,name,original,paid):
    from .receipt import lookup
    ledger=t.ledger
    pin=dict(edition=t.edition,profile=t.profile,height=ledger.height,origin=t.origin,tip=ledger.tip)
    result=lookup(t.root,pin,original)
    if paid:
        check(result['status']=='VERIFIED_AT_PIN' and result['remainingCoverage']==65,'prior part')
        record=result['originalReceipt']
        h,digest=record['height'],record['block_hash']
    else:
        # An independent replay can show noninclusion at a specific parent. It
        # cannot authorize a new payment or make an old action valid again.
        check(result['status']=='UNRESOLVED' and not result['permission'],'attempt must remain unapproved')
        h,digest=ledger.height,ledger.tip
    data=note(name,'original read',original=original['effect'],outcomeHeight=h,outcomeHash=digest)
    t.no('changed earlier result '+name,'casereconcile',dict(data,outcomeHash='different'),
         reason='ORIGINAL_RESULT_UNPROVEN')
    t.no('substituted original '+name,'casereconcile',dict(data,original='different:1'),reason='WRONG_PRIOR_EFFECT')
    t.no('payment staff alone '+name,'casereconcile',data,omit=['examiner'],extra=['operator'],
         reason='MISSING_OR_UNEXPECTED')
    t.do('casereconcile',data)


def disputes(t):
    dispute='MATERIAL_DISPUTE'
    prior='PRIOR_EFFECT_UNCERTAIN'
    withheld='CUSTODY_CONSENT_WITHHELD'
    hold='EFFECT_UNDER_REVIEW'
    grant=terms('first',split=True)
    t.do('mandate',mandate(grant))
    t.do('authorize',grant)
    t.do('earn',order(grant,'bridge'))
    first=record(t,'report','bridge')
    second=m.scheduled_effect(t.pd['claims']['bridge'],'bridge:2')
    contest(t,'facts',second,['amount','priority'])
    barrier(t,second,dispute)
    t.do('settle',first)
    check(m.next_effect(t.pd['claims']['bridge'])==second,'installment order changed')
    notice_packet(t,'report')
    t.do('caseassign',note('report','assign'))
    t.do('casehearing',note('report','reasons',result='dismiss'))
    contest(t,'prior',second,[],prior=first['effect'])
    barrier(t,second,dispute,prior)
    withdrawal=note('facts','objection')
    t.no('wrong objector','casewithhold',withdrawal,omit=['treasury'],extra=['operator'],
         reason='MISSING_OR_UNEXPECTED')
    t.do('casewithhold',withdrawal)
    barrier(t,second,dispute,prior,withheld)
    record(t,'protect','bridge')
    confirm(t,'protect',True)
    barrier(t,second,dispute,prior,withheld,hold)
    for name in ('facts','prior','protect'):
        notice_packet(t,name)
    t.utc+=2*DAY
    for name in ('facts','prior','protect'):
        t.do('caseassign',note(name,'assign'))
    before=t.pd['distributionCases'][synthetic('facts')]
    check(before['reasonsDue']==before['received']//DAY+30,'clock shifted')
    initial=m.distribution_alerts(t.pd)
    for i in range(1,6):
        add(t,i,i==4)
    seats=dict(seats=['gov1','gov2'])
    t.do('loss',seats)
    t.do('owner',dict(ref='unrelated',amount=1,fee=9,recipient='provider'))
    check(t.pd['distributionCases'][synthetic('facts')]==before,'case changed at transition')
    check(t.pd['queue']['treasury']==['bridge'] and m.coverage(t.pd,'treasury')==65,'coverage drift')
    barrier(t,second,dispute,prior,withheld,hold)
    t.do('casehearing',note('protect','sustain',result='sustain'))
    t.do('caseappeal',note('protect','lift',result='lift'))
    barrier(t,second,dispute,prior,withheld)
    after=m.distribution_alerts(t.pd)
    finding=note('facts','finding',result='sustain')
    t.no('no verifier adjudication','casehearing',finding,omit=['hearing'],extra=['operator'],
         reason='MISSING_OR_UNEXPECTED')
    t.do('casehearing',finding)
    ruling=note('facts','reasons',result='dismiss')
    t.no('no original judge on appeal','caseappeal',ruling,omit=['appeal'],extra=['hearing'],
         reason='MISSING_OR_UNEXPECTED')
    t.do('caseappeal',ruling)
    barrier(t,second,prior,withheld)
    accept=note('facts','withdraw objection')
    t.no('no deemed consent','caseconsent',accept,omit=['treasury'],extra=['appeal'],reason='MISSING_OR_UNEXPECTED')
    t.do('caseconsent',accept)
    barrier(t,second,prior)
    reconcile(t,'prior',first,True)
    t.do('casehearing',note('prior','reasons',result='dismiss'))
    t.no('resolved but quorum missing','discharge',second,reason='NO_AUTHORITY')
    t.do('return',seats)
    # Current approval, current custody, original claim. No new earning.
    t.no('founding grant retired','settle',second,reason='FRESH_DISPOSITION_REQUIRED')
    t.no('no current custody','discharge',second,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.no('no current votes','discharge',second,omit=['gov5'],reason='QUORUM_MISSING')
    t.do('discharge',second)
    t.no('prior part remains final','discharge',first,reason='NOT_DUE')
    t.no('no second payment','discharge',second,reason='NOT_DUE')
    g=terms('ordinary','security',until=100,independent=True)
    t.do('mandate',mandate(g))
    t.do('authorize',g)
    t.do('earn',order(g,'uncertain'))
    draw=m.next_effect(t.pd['claims']['uncertain'])
    pending=t.item('settle',draw)
    contest(t,'attempt',draw,[],prior=draw['effect'])
    barrier(t,draw,prior)
    notice_packet(t,'attempt')
    t.do('caseassign',note('attempt','assigned'))
    reconcile(t,'attempt',draw,False)
    t.do('casehearing',note('attempt','reasons',result='dismiss'))
    t.refuse('earlier attempted command expired',lambda:t.ledger.prepare_block([pending]),'STALE_DECISION')
    t.do('settle',draw)
    t.no('no repeated attempt','settle',draw,reason='NOT_DUE')
    t.finish({})
    return dict(combined=initial,afterProtectiveLift=after,closing=m.distribution_alerts(t.pd))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    p.add_argument('--disputes',action='store_true',help='Exercise the contested-distribution companion')
    p.add_argument('--verify',type=Path,help='Read-only replay of the companion with a separately trusted checkpoint')
    args=p.parse_args()
    if args.verify:
        check(args.disputes,'verification requires --disputes')
        pin=json.loads(args.verify.read_bytes())
        check(args.profile==pin['profile'],'wrong profile')
        print(json.dumps(verify_dispute(args.output,pin,manifest(args.manifest)),indent=2))
        return
    t=Trial(args.output,manifest(args.manifest),args.profile)
    observations=disputes(t) if args.disputes else exercise(t)
    result=dict(status='ISOLATED_TEST_ONLY',profile=args.profile,origin=t.origin,tip=t.ledger.tip,
                height=t.ledger.height,edition=t.edition,refusals=len(t.failures),alerts=observations,
                limit=('Separate TEST inbox files and signed receipts under one controller. No external delivery.'
                       if args.disputes else 'Synthetic intake and adjudication. No messages delivered.'))
    (args.output/('dispute-review.json' if args.disputes else 'hold-review.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(result['status'],result['height'],result['refusals'])


if __name__=='__main__':
    main()
