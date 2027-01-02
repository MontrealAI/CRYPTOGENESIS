"""Qualification probe for the existing finite research admission rule, not a proposed Constitution change."""
import argparse,json
from copy import deepcopy
from pathlib import Path
from cryptogenesis import codec
from research.operational_sovereignty.engine import exercise as e, model as m
def main(a):
    previous=e.procedures
    def extended(t):
        previous(t)  # two activations, third ratified, all predecessor refusal cases retained
        e.check(t.pd['revision']==2 and t.pd['proposals']['third']['ratified'],'third not ratified')
        prior_receipt=e.read(t.root/'4')['receipt']
        before=t.ledger.state
        old_tip=t.ledger.tip
        t.do('activate',dict(id='third'))
        e.check(t.pd['revision']==3,'third activation')
        after=t.ledger.state
        e.check(after['accounts']==before['accounts'],'activation changed ownership or balances')
        e.check(after['operating']['claims']==before['operating']['claims'],'activation changed accrued claims')
        e.check(after['operating']['effects']==before['operating']['effects'],'activation changed existing effects')
        e.check(e.read(t.root/'4')['receipt']==prior_receipt,'historical receipt changed')
        accepted=m.outcomes(codec.canonical(t.pd['program']))
        e.check(sum(accepted)==1 and accepted[-1]==1,'terminal finite domain')
        base=dict(id='fourth',noticeDays=t.pd['noticeDays']+1,activation=t.ledger.height+4,
                  expires=t.ledger.height+5,program=deepcopy(t.pd['program']),reports=[255,255],successor={})
        t.no('finite predecessor cannot admit equivalent new rule','publish',base,reason='RULE_NOT_STRICTER')
        t.no('finite predecessor cannot admit expanded report domain','publish',dict(base,program=m.UNION),reason='RULE_NOT_STRICTER')
        # The refusal must not suspend unrelated lawful owner activity.
        t.do('owner',dict(ref='post-third-routine',recipient='provider',amount=7,fee=9))
        e.check(e.read(t.root/'4')['receipt']==prior_receipt,'post-change receipt changed')
        data={'terminal_revision':t.pd['revision'],'source_prior_tip':old_tip,'height':t.ledger.height,
              'report_domain':len(accepted),'accepted_pairs':sum(accepted),'remaining_strict_decreases':sum(accepted)-1,
              'scope':'finite evidence VM only; absence of a further admission path does not invalidate Constitution Article 18.13. Ordinary lawful activity continued.'}
        (t.root/'forever-probe.json').write_text(json.dumps(data,indent=2)+'\n')
        print('FINITE-VM EXHAUSTION VERIFIED; unrelated owner payment certified',flush=True)
    e.procedures=extended
    try:e.lifecycle(e.Trial(a.root,e.manifest(a.manifest),'constitutional-test'))
    finally:e.procedures=previous
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('manifest',type=Path)
    main(p.parse_args())
