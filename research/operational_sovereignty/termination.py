"""Paired voluntary retirement trials with the same single funded service."""
import argparse
import json
from pathlib import Path
if __package__:
    from .engine.exercise import (Trial, add, check, close_bridge, manifest,
                                  mandate, order, terms, m, read, replay)
else:
    from omega315.exercise import (Trial, add, check, close_bridge, manifest,
                                   mandate, order, terms, m, read, replay)


def run(root, edition, mode):
    t = Trial(root, edition, m.PROFILES[0])
    g=terms('first',split=True,service='job-bridge' if mode=='exact' else None)
    t.do('mandate',mandate(g))
    t.do('authorize',g)
    t.do('earn',order(g,'bridge'))
    first=m.next_effect(t.pd['claims']['bridge'])
    t.do('settle',first)
    t.restart()
    second=m.next_effect(t.pd['claims']['bridge'])
    add(t,1)
    old=t.item('settle',second)
    t.do('terminate')
    t.refuse('approval after termination',lambda:t.ledger.prepare_block([old]),'NO_AUTHORITY')
    t.no('no interim payment right','discharge',second,reason='NO_AUTHORITY')
    t.no('no reinstatement','terminate',reason='ALREADY_RETIRED')
    check(m.coverage(t.pd,'treasury')==65 and not t.pd['first'],'gap obligation')
    elapsed=t.recover('before')
    t.no('no new payment authority after rekey','settle',second,reason='NO_AUTHORITY')
    for i in range(2,5):
        add(t,i,ready=i==4)
    close_bridge(t,first,second)
    t.finish(dict(before=elapsed))
    return dict(origin=t.origin,height=t.ledger.height,tip=t.ledger.tip)


def verify(folder,edition,pin,mode):
    ledger=replay(folder,edition,m.PROFILES[0],pin['origin'],pin['height'],pin['tip'])
    pd=ledger.state['operating']
    check(pd['terminal']=='terminated' and pd['retired']==6 and pd['first']==17,'unexpected phase')
    check(pd['grants']['first']['terms']['method']==m.TERMS[mode] and
          all(not x['active'] for x in pd['grants'].values()),'grant drift')
    check(set(pd['effects'])=={'bridge:1','bridge:2'} and pd['claims']['bridge']['status']=='paid'
          and ledger.state['accounts']['treasury']['balance']==m.OPENING['treasury']-109,'settlement drift')
    return dict(**pin,method=mode,retired=6,first=17,paid=18,fee=9,principal=100,scope='isolated TEST')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('manifest',type=Path)
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument('--generate',action='store_true')
    a.add_argument('--checkpoints',type=Path)
    args=p.parse_args()
    root=args.directory
    ed=manifest(args.manifest)
    methods=('exact','standing')
    if args.generate:
        root.mkdir(mode=0o700)
        pins={k:run(root/k,ed,k) for k in methods}
        (root/'checkpoints.json').write_text(json.dumps(pins,indent=2)+'\n')
    else:
        pins=read(args.checkpoints)
    check(set(pins)==set(methods) and len({p['origin'] for p in pins.values()})==2,'origins')
    print(json.dumps({k:verify(root/k,ed,pins[k],k) for k in methods},indent=2))
