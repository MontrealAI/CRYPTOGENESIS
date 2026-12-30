"""Separate TEST receipt exercise for per-installment protective holds. No external intake."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .exercise import (Trial, add, check, close_bridge, mandate, manifest, m, order, pay,
                       replay, split_claim, terms)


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


def main():
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    args=p.parse_args()
    t=Trial(args.output,manifest(args.manifest),args.profile)
    observations=exercise(t)
    result=dict(status='ISOLATED_TEST_ONLY',profile=args.profile,origin=t.origin,tip=t.ledger.tip,
                height=t.ledger.height,edition=t.edition,refusals=len(t.failures),alerts=observations,
                limit='Synthetic protected intake, notice, hearing and appeal. No messages delivered.')
    (args.output/'hold-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['status'],result['height'],result['refusals'])


if __name__=='__main__':
    main()
