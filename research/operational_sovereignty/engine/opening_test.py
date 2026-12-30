"""Disposable, isolated opening checks. Verification needs no signing keys.

Each counterfactual has its own origin. The receipt at height one acknowledges
the opening already bound at origin. Recording an opening is not a transaction.
"""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path

from .audit import audit
from .exercise import Trial, check, codec, L, m, manifest, read, replay


MODES = ('zero','partial','ordinary')


def probes(root, ledger, mode='zero'):
    """Read-only probes, also usable on a pinned, replayed longer history."""
    base=read(root/'origin')
    instrument=base['instrument']
    check(instrument['opening']['record']['mode']==mode,'wrong mode')
    original=codec.digest('os-instrument',instrument)
    before=(ledger.height,ledger.tip,codec.canonical(ledger.state))
    results=[]

    def refuse(label, expected, attempt):
        try:
            attempt()
        except L.LedgerError as err:
            check(str(err)==expected,f'{label} returned {err}, expected {expected}')
            results.append(dict(mode=mode,probe=label,reason=str(err)))
            return
        raise ValueError('unexpected acceptance '+label)

    def change(label, reason, edit):
        # Supply a fresh proposed identifier for a changed candidate. This tests
        # substantive limits in addition to the mandatory trusted pin check.
        copy=deepcopy(base)
        x=copy['instrument']
        e=x['opening']
        edit(copy['signatures'],x,e,e['record'],e['request'])
        ref=codec.digest('os-instrument',x)
        refuse(label,reason,lambda:m.OperatingLedger(copy,ref,ledger.edition))

    refuse('changed origin','UNTRUSTED_INSTRUMENT',lambda:m.OperatingLedger(base,'different',ledger.edition))
    refuse('changed edition','UNTRUSTED_INSTRUMENT',lambda:m.OperatingLedger(base,original,'f'*64))
    refuse('repeat transaction','ACTION_OUTSIDE_PROFILE',lambda:ledger.proposal('open',{},1780000100))
    refuse('reinstall after restart','OPENING_ALREADY_RECORDED',lambda:m.opening.install(
        ledger,instrument,ledger.state['operating'],base['signatures'],m.message))
    detached=read(root/'opening-prior')
    detached['prior']='substituted'
    refuse('changed detached instrument','DIFFERENT_PREDECESSOR',lambda:m.opening.compare_prior(base,detached))
    for k,value,reason in (
        ('sequence',1,'NO_PRIOR_INSTRUMENT'), ('opened',True,'OPENING_ALREADY_RECORDED'),
        ('scope','other','UNRECOGNIZED_INSTRUMENT'), ('releaseAllowed',True,'NO_RELEASE_OR_VALUE')):
        change('prior '+k,reason,lambda s,x,e,r,q:r.update({k:value}))
    for k,value,reason in (
        ('prior','other','PRIOR_BINDING_REQUIRED'), ('boundary',0,'NO_PRIOR_INSTRUMENT'),
        ('active',False,'UNRESOLVED_HOLDER'), ('disputed',True,'UNRESOLVED_HOLDER'),
        ('office','agent1','UNRESOLVED_HOLDER'), ('linkedBenefits',['related'],'REFER_CONFLICT'),
        ('conflict',True,'REFER_CONFLICT'), ('termsCertain',False,'REFER_CONFLICT'),
        ('examiner','founder','DISTINCT_CAPACITIES_REQUIRED'),
        ('personalOwner','founder','DISTINCT_CAPACITIES_REQUIRED'),
        ('release',True,'NO_RELEASE_OR_VALUE'), ('financial',True,'NO_RELEASE_OR_VALUE')):
        change('request '+k,reason,lambda s,x,e,r,q:q.update({k:value}))
    if mode=='ordinary':
        change('retired mandate','GOVERNORS_REQUIRED',lambda s,x,e,r,q:q.update(component='founding'))
        change('missing Governor vote','WRONG_OPENING_VOTE',lambda s,x,e,r,q:s.pop('gov1'))
    else:
        for k,value,reason in (('foundingRecognized',False,'NO_RECOGNIZED_COMPONENT'),
                               ('liveThrough',0,'FOUNDING_COMPONENT_ENDED'),
                               ('terminated',True,'FOUNDING_COMPONENT_ENDED')):
            change('prior '+k,reason,lambda s,x,e,r,q:r.update({k:value}))
        for route in ('governors','panels'):
            change('substitute '+route,'NO_RECOGNIZED_COMPONENT',lambda s,x,e,r,q:q.update(component=route))
        if mode=='partial':
            change('imputed vote','WRONG_OPENING_VOTE',lambda s,x,e,r,q:s.update(gov1=e['signatures']['gov1']))
    if mode!='zero':
        change('missing seat acceptance','PRIOR_ATTESTATIONS_REQUIRED',lambda s,x,e,r,q:e['signatures'].pop('gov1'))
    for field in ('beneficiary','owner','custody','recovery'):
        change('substitute '+field,'FIXED_ENTRIES_REQUIRED',
               lambda s,x,e,r,q:r['entries'][-1].update({field:r['entries'][0][field]}))
    change('omit personal entry','FIXED_ENTRIES_REQUIRED',lambda s,x,e,r,q:r['entries'].pop())
    change('repeat entry','FIXED_ENTRIES_REQUIRED',lambda s,x,e,r,q:r['entries'].append(r['entries'][0]))

    def redirect_table(s,x,e,r,q):
        r['entries'][-2]['atoms']-=10**9
        r['entries'][-1]['atoms']+=10**9

    def redirect_accounts(s,x,e,r,q):
        x['genesis']['accounts']['treasury']['balance']-=10**9
        x['genesis']['accounts']['personal']['balance']+=10**9

    change('unchanged supply altered entries','FIXED_ENTRIES_REQUIRED',redirect_table)
    change('unchanged supply altered balances','BAD_ORIGIN',redirect_accounts)
    change('missing prior witness','PRIOR_ATTESTATIONS_REQUIRED',lambda s,x,e,r,q:e['signatures'].pop('witness'))
    change('seal offered as predecessor','invalid cryptographic signature',
           lambda s,x,e,r,q:e['signatures'].update(witness=s['witness']))
    change('office offered as ownership','invalid cryptographic signature',
           lambda s,x,e,r,q:s.update({'owner-personal':s['founder']}))
    roles=dict(founder='SEPARATE_OPENING_CONSENTS_REQUIRED',operator='SEPARATE_OPENING_CONSENTS_REQUIRED',
               examiner='SEPARATE_OPENING_CONSENTS_REQUIRED',fees='SEPARATE_OPENING_CONSENTS_REQUIRED',
               review1='QUORUM_MISSING_review',v4='UNANIMOUS_TEST_SEAL_REQUIRED')
    for name in m.PAYERS:
        for prefix in ('owner-','','backup-'):
            roles[prefix+name]='OWNER_CUSTODY_RECOVERY_REQUIRED'
    roles['owner-personal']='PERSONAL_OWNER_REQUIRED'
    for name,reason in roles.items():
        change('missing '+name,reason,lambda s,x,e,r,q:s.pop(name))
    check(before==(ledger.height,ledger.tip,codec.canonical(ledger.state)),'refusal changed history')
    return results


def generate(path, edition, profile=m.PROFILES[0]):
    path.mkdir(mode=0o700)
    checkpoints={}
    for mode in MODES:
        t=Trial(path/mode,edition,profile,mode)
        original=codec.canonical(t.ledger.state['accounts'])
        with redirect_stdout(StringIO()):
            t.do('observe')
        t.restart()
        check(original==codec.canonical(t.ledger.state['accounts']),'changed on recognition')
        checkpoints[mode]=dict(edition=edition,profile=t.profile,origin=t.origin,height=1,
                               tip=t.ledger.tip,prior=t.pd['openingProof']['prior'])
    (path/'checkpoints.json').write_bytes(codec.canonical(checkpoints))
    return checkpoints


def verify(path,edition,checkpoints,profile=m.PROFILES[0]):
    check(set(checkpoints)==set(MODES) and all(len({v[k] for v in checkpoints.values()})==3
          for k in ('origin','prior','tip')),'three distinct histories required')
    profiles,refusals={},[]
    for mode in MODES:
        p=checkpoints[mode]
        root=path/mode
        check(p['edition']==edition and p['profile']==profile and p['height']==1,'wrong pin')
        args={k:p[k] for k in ('edition','profile','origin','height','tip')}
        ledger=replay(root,**args)
        summary=audit(root,**args)
        base=read(root/'origin')
        e=base['instrument']['opening']
        r=e['record']
        signed=set(base['signatures'])
        check(summary['openingMode']==mode and summary['openingPrior']==p['prior'],'predecessor mismatch')
        check(read(root/'1')['block']['body']['transactions'][0]['body']['action']=='observe'
              and summary['fees']==0 and not summary['effects'],'unexpected change')
        allocations={a:str(ledger.state['accounts'][a]['balance']) for a in m.PAYERS}
        check(sum(map(int,allocations.values()))==10**18,'supply mismatch')
        profiles[mode]=dict(origin=p['origin'],profile=p['profile'],height=1,tip=p['tip'],mode=mode,
            prior=p['prior'],seats=len(r['seats']),governorVotes=len(signed & set(r['seats'])),
            reviewVotes=len(signed & set(m.BODIES['review'])),validatorSeals=len(signed & set(m.VALIDATORS)),
            priorWitnesses=len(set(e['signatures']) & set(m.opening.PRIOR_WITNESSES)),
            ownerConsents=len(signed & set(r['owners'])),custodyConsents=len(signed & set(m.PAYERS)),
            recoveryConsents=len(signed & {'backup-'+a for a in m.PAYERS}),
            allocations=allocations,supply=summary['supply'],restart='RECOGNIZED_NO_NEW_EFFECT',financialEffect=False)
        refusals.extend(probes(root,ledger,mode))
    return dict(edition=edition,status='ISOLATED_TEST_ONLY',authority=False,profiles=profiles,refusals=refusals)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--generate',action='store_true')
    group.add_argument('--checkpoints',type=Path)
    args=parser.parse_args()
    edition=manifest(args.manifest)
    pins=generate(args.path,edition,args.profile) if args.generate else read(args.checkpoints)
    result=verify(args.path,edition,pins,args.profile)
    report=args.path/'report.json'
    if args.generate:
        with report.open('xb') as output:
            output.write(codec.canonical(result))
    check(report.read_bytes()==codec.canonical(result),'changed projection')
    print(json.dumps(dict(status=result['status'],profiles=list(MODES),refusals=len(result['refusals']))))


if __name__=='__main__':
    main()
