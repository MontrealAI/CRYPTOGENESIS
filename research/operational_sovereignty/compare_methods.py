"""Three isolated consent schedules for the same four TEST services.

Use as a module from the verified checkout. This program counts accepted
signature-bearing records. It cannot measure human effort or grant authority.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
if __package__:
    from .engine.exercise import Trial, add, check, manifest, mandate, order, pay, terms, m, read, replay
else:
    from omega318.exercise import Trial, add, check, manifest, mandate, order, pay, terms, m, read, replay

METHODS=('individual','advance','standing')


def exercise(folder,edition,method):
    t=Trial(folder,edition,m.PROFILES[0])
    for seat in range(1,5):
        add(t,seat,ready=seat==4)
    grants=[]
    for n in range(1,5):
        a=terms('instruction-'+str(n),until=60,service='job-item-'+str(n))
        grants.append(dict(a,mandate='shared'))
    if method=='standing':
        first=dict(terms('repeat',until=30),mandate='shared')
        renew=dict(first,id='renewed',previous=first['id'],until=60)
        grants=[first,first,renew,renew]
    t.do('mandate',mandate(grants[0],advance=method!='individual',until=60,ceiling=436))
    if method=='advance':
        for n,g in enumerate(grants):
            t.do('authorize' if n else 'reuse',g)
    for n,g in enumerate(grants):
        if method=='individual':
            t.do('authorize',g)
        elif method=='standing' and n in (0,2):
            t.do('reissue' if n else 'reuse',g)
        ref='item-'+str(n+1)
        t.do('earn',order(g,ref))
        pay(t,ref)
        if n==0:
            t.restart()
    t.finish({})
    return dict(origin=t.origin,tip=t.ledger.tip,height=t.ledger.height)


def examine(folder,edition,pin):
    ledger=replay(folder,edition,m.PROFILES[0],pin['origin'],pin['height'],pin['tip'])
    acc=ledger.state['accounts']
    pd=ledger.state['operating']
    check(len(pd['claims'])==len(pd['effects'])==4 and not any(pd['queue'].values()),'demand')
    check(set(pd['services'])=={'job-item-'+str(n) for n in range(1,5)},'different service')
    check(acc['fees']['balance']==36 and acc['provider']['balance']==400 and
          acc['treasury']['balance']==m.OPENING['treasury']-436,'cost')
    roles=Counter(read(folder/'origin')['signatures'].keys())
    burden=Counter({'opening':1})
    prior=Counter(read(folder/'opening-prior')['signatures'].keys())
    roles.update(prior)
    groups={'prior':prior,'opening':Counter(read(folder/'origin')['signatures'].keys())}
    for height in range(1,pin['height']+1):
        block=read(folder/str(height))['block']
        t=block['body']['transactions'][0]
        signers=t['signatures']
        a=t['body']['action']
        roles.update(signers.keys())
        roles.update('validator-finality' for _ in block['certificate'])
        if 'founder' in signers:
            burden[a]+=1
        groups.setdefault(a,Counter()).update(signers.keys())
    check(not burden['earn'] and not burden['settle'],'routine burden')
    return dict(**pin,action_roles=groups,all_role_records=roles,accepted_role_records=sum(roles.values()),
                founder_by_action=burden,founder_including_opening=sum(burden.values()),
                founder_during_earning_and_settlement=0,earned=4,paid=4,net=400,fees=36,
                human_minutes=None,independent_field_acceptance=None,activation=False)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('--generate',action='store_true',help='new disposable origins only')
    args=p.parse_args()
    root=args.directory
    edition=manifest(args.manifest)
    if args.generate:
        root.mkdir(mode=0o700)
        pins={k:exercise(root/k,edition,k) for k in METHODS}
        (root/'pins.json').write_text(json.dumps(pins,indent=2)+'\n')
    else:
        pins=json.loads((root/'pins.json').read_bytes())
    check(set(pins)==set(METHODS) and len({v['origin'] for v in pins.values()})==3,'distinct histories')
    result={k:examine(root/k,edition,pins[k]) for k in METHODS}
    if args.generate:
        (root/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    else:
        check(result==json.loads((root/'results.json').read_bytes()),'changed accounting')
    print(json.dumps({k:[v['height'],v['founder_including_opening'],v['accepted_role_records']]
                      for k,v in result.items()}))
