"""Expiry with partial enrolment. Never treat the clock companion as a live history."""
import argparse
from pathlib import Path
from .exercise import Trial,check,manifest,split_claim,close_bridge,add,m


def exercise(t):
    first,second=split_claim(t)
    for n in range(1,4):
        add(t,n)
    old=t.item('settle',second)
    while t.ledger.height<m.TERMS['foundingThrough']:
        t.do('observe')
    t.no('expiration before recorded observation','settle',second,reason='NO_AUTHORITY')
    t.do('observe')
    check(t.pd['retired']==25 and t.pd['first'] is None,'expiry')
    t.no('no spending in gap','discharge',second,reason='NO_AUTHORITY')
    elapsed=t.recover('expired')
    t.no('no spending after gap recovery','discharge',second,reason='NO_AUTHORITY')
    add(t,4,True)
    t.refuse('retired proposal',lambda:t.ledger.prepare_block([old]),'STALE_DECISION')
    close_bridge(t,first,second)
    t.finish(dict(expired=elapsed))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('manifest',type=Path)
    args=parser.parse_args()
    exercise(Trial(args.root,manifest(args.manifest),m.PROFILES[0]))
