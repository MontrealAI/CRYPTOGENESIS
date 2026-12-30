"""Certified reviewer-repair scenarios for fresh disposable TEST origins only."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from . import exercise as ex, reviewers as rr
from .exercise import check,codec,m,read

NAMES=('target','crossing','drift','dependency')


def status(t):
    return t.pd['reviewRepair']


def start(t):
    t.do('reviewplan',dict(plan=status(t)['plan']))


def proposal(t,prior=False):
    r=status(t)
    id_='repair'+str(1+r['generation'])
    queue=dict(id=id_,report=rr.receipt('report',id_))
    losses={'review4':'irrevocable-resignation'}
    if r['generation']:
        losses.update(review2='permanent-incapacity')
        outgoing='review2'
    else:
        losses.update(review3='death')
        outgoing='review3'
    notice=dict(id=id_,plan=r['plan'],branch='initial' if t.pd['first'] is None else 'ordinary',losses=losses,exhausted=True,
                candidate=rr.RESERVES[r['generation']],outgoing=outgoing,
                basis='prior' if prior else 'current',event='authentication-loss' if prior else 'present',
                conflict=False)
    source=[notice[k] for k in ('id','plan','branch','losses','basis','candidate','outgoing','event')]
    for key in ('evidence','publication','delivery'):
        notice[key]=rr.receipt(key,source)
    return queue,notice


def check_origin(t):
    # Rebind a proposed alternative identifier to test the structural refusals
    # independently of the refusal of every mismatching trusted origin.
    base=read(t.root/'origin')
    for reason,edit in (
        ('REVIEWERS_NOT_CONSTITUTED',lambda p:p.update(constituted=False)),
        ('WRONG_RESTORATION_PANELS',lambda p:p.update(panels=m.BODIES)),
        ('WRONG_BINDING_THRESHOLD',lambda p:p.update(threshold=2)),
        ('SHARED_DEPENDENCY',lambda p:p['dependencies'].update(restorecert1=p['dependencies']['restoreconfirm1']))):
        envelope=deepcopy(base)
        x=envelope['instrument']
        edit(x['reviewPlan'])
        t.refuse(reason,lambda:m.OperatingLedger(envelope,codec.digest('os-instrument',x),t.edition),reason)


def loss(t,prior=False,cross=False,stop=False):
    r=status(t)
    queue,d=proposal(t,prior)
    if not cross:
        t.do('reviewqueue',queue)
        earlier=read(t.root/str(t.ledger.height))['block']['body']['transactions'][0]
    for reason in ('disagreement','refusal','silence','recusal','absence','expired','suspension'):
        changed=dict(d['losses'])
        changed[d['outgoing']]=reason
        t.no(reason,'reviewnotice',dict(d,losses=changed),reason='NOT_PERMANENT')
    for key,val,reason in (
        ('exhausted',False,'ALTERNATES_REMAIN'),('outgoing','review4','WRONG_RESTORATION_ORDER'),
        ('candidate','review1','WRONG_RESTORATION_ORDER'),('conflict',True,'CONFLICTING_CONSENT'),
        ('delivery','missing','REQUIRED_RESTORATION_EVIDENCE'),('event','unreachable','UNQUALIFIED_FOUNDER_EVENT'),
        ('plan','continuity','WRONG_REVIEWER_PLAN')):
        t.no('notice '+key,'reviewnotice',dict(d,**{key:val}),reason=reason)
    t.no('no proof of losses','reviewnotice',d,omit=['seat-witness'],reason='MISSING_OR_UNEXPECTED')
    t.no('continuity panel substitution','reviewnotice',d,omit=['restorecert1'],extra=['cert1'],
         reason='QUORUM_MISSING_restorecert')
    t.do('reviewnotice',d)
    if t.pd['claims']:
        t.no('invalidated reviewer assent','settle',m.next_effect(t.pd['claims']['bridge']),
             reason='NO_AUTHORITY' if t.pd['retired'] else 'FRESH_DISPOSITION_REQUIRED')
    c=status(t)['case']
    args={k:c[k] for k in ('id','notice','candidate','outgoing','basis')}
    for name in ('rights','custody'):
        args[name]=rr.receipt(name,c['notice'])
    t.no('early installation','reviewinstall',args,reason='FULL_REVIEW_NOTICE')
    t.no('no circular voting','reviewrestart',queue,reason='FRESH_REVIEW_REQUIRED')
    if prior:
        t.no('lost authentication cannot sign','strategy',dict(direction='offline'),reason='INELIGIBLE_SIGNER')
    if cross:
        proposed=t.new('incoming')
        t.no('first quorum blocked by actual vacancy','appoint',
             dict(seat='gov4',policy=proposed,linked=False,eligible=True,ready=True),reason='QUORUM_MISSING_review')
        del t.keys['incoming']
        t.do('terminate')
    target=dict(id=c['id'])
    t.do('reviewchallenge',dict(target,grounds=rr.receipt('challenge',c['notice'])))
    for stage in ('assign','ruling'):
        evidence=rr.receipt(stage,c['notice'])
        t.do('reviewjudgment',dict(target,stage=stage,evidence=evidence))
    appeal=dict(target,ruling='uphold',evidence=rr.receipt('uphold',status(t)['case']['judgment']))
    t.no('judging own appeal','reviewappeal',appeal,omit=['appeal'],extra=['hearing'],
         reason='MISSING_OR_UNEXPECTED')
    if stop:
        t.keys.pop('appeal')
        t.do('owner',dict(ref='independent',amount=1,fee=9,recipient='provider'))
        t.utc=c['earliest']
        t.no('missing independent appeal','reviewinstall',args,reason='UNRESOLVED_CHALLENGE')
        return
    t.do('reviewappeal',appeal)
    t.do('owner',dict(ref='unrelated-'+c['id'],amount=1,fee=9,recipient='provider'))
    t.utc=c['earliest']-1
    t.no('partial notice day','reviewinstall',args,reason='FULL_REVIEW_NOTICE')
    t.utc+=1
    for member in ('restorecert1','restoreconfirm1','operator','seat-custody','examiner',
                   'seat-witness',d['candidate'],*(() if prior else ('founder',))):
        t.no('missing '+member,'reviewinstall',args,omit=[member],
             reason='QUORUM_MISSING' if member.startswith('restore') else 'MISSING_OR_UNEXPECTED')
    t.no('wrong scope','reviewinstall',dict(args,rights='absent'),reason='MISSING_RESTORATION_RIGHTS')
    t.no('own vote','reviewinstall',args,extra=['review1'],reason='MISSING_OR_UNEXPECTED')
    t.no('wrong confirmation','reviewinstall',args,omit=['restoreconfirm1'],extra=['confirm1'],
         reason='QUORUM_MISSING')
    previous=t.ledger.state['accounts']
    t.do('reviewinstall',args,interrupt=True)
    check(previous==t.ledger.state['accounts'] and not status(t)['case'],'installation changed account')
    if cross:
        check(status(t)['pending'] is None and not status(t)['reports'],'manufactured review')
        return
    reused=t.item('reviewrestart',queue)
    reused['signatures']['review1']=earlier['signatures']['review1']
    t.refuse('pre-repair vote',lambda:t.ledger.prepare_block([reused]),'signature')
    t.no('fresh quorum missing','reviewrestart',queue,omit=['review1'],reason='QUORUM_MISSING_review')
    t.no('count vacancy','reviewrestart',queue,omit=['review1'],extra=['review4'],reason='INELIGIBLE_SIGNER')
    t.do('reviewrestart',queue)
    t.no('repeat review','reviewrestart',queue,reason='FRESH_REVIEW_REQUIRED')


def run(t,name):
    if name=='target':
        check_origin(t)
    t.no('not admitted yet','reviewqueue',proposal(t)[0],reason='PLAN_NOT_ENROLLED')
    start(t)
    if name=='target':
        first,second=ex.split_claim(t)
        loss(t)
        t.do('terminate')
        loss(t,prior=True)
        elapsed=t.recover('authentication')
        for i in range(1,5):
            ex.add(t,i,i==4)
        ex.close_bridge(t,first,second,first_height=5)
        ex.procedures(t)
        t.finish(dict(authentication=elapsed))
    elif name=='crossing':
        for i in range(1,4):
            ex.add(t,i)
        loss(t,cross=True)
        ex.add(t,4,True)
        t.finish({})
    elif name=='drift':
        for i in range(1,4):
            ex.add(t,i)
        t.do('reviewrevoke',dict(plan=status(t)['plan']))
        queue,d=proposal(t)
        t.do('reviewqueue',queue)
        t.no('revoked prior assent','reviewnotice',proposal(t,True)[1],reason='PRIOR_ASSENT_UNAVAILABLE')
        prepared=t.item('reviewnotice',d)
        ex.add(t,4,True)
        t.refuse('crossed first constitution',lambda:t.ledger.prepare_block([prepared]),'FIRST_QUORUM_REASSESS')
        t.no('new proposal under old authority','reviewnotice',d,reason='FIRST_QUORUM_REASSESS')
        t.finish({})
    else:
        loss(t,stop=True)
        t.restart()


def generate(root,edition,profile):
    root.mkdir(mode=0o700)
    pins={}
    for name in NAMES:
        t=ex.Trial(root/name,edition,profile,reviewer_plan=True)
        run(t,name)
        pins[name]=dict(edition=edition,profile=profile,origin=t.origin,height=t.ledger.height,tip=t.ledger.tip)
        (t.root/'refusals.json').write_bytes(codec.canonical(t.failures))
    (root/'checkpoints.json').write_bytes(codec.canonical(pins))
    return pins


def terminal(name,ledger,report):
    pd=ledger.state['operating']
    r=pd['reviewRepair']
    events=report['reviewerEvents']
    check([e['height'] for e in events if e['action']=='reviewinstall']==
          {'target':[13,23],'crossing':[12],'drift':[],'dependency':[]}[name],'wrong restoration history')
    check(all(e['repairApprovals']==dict(certification=3,confirmation=3)
              and e['reviewVotes']==0 and e['first'] is None and
              not any(role.startswith('gov') for role in e['roles'])
              for e in events if e['action']=='reviewinstall'),'substituted assent')
    if name=='target':
        check(ledger.height==52 and pd['first']==36 and pd['retired']==15 and pd['coverage']==2
              and report['activations']==[45,49] and pd['proposals']['third']['ratified']
              and pd['revision']==2 and r['generation']==2 and len(r['reports'])==2 and not r['holderLost']
              and [e['height'] for e in report['installmentChecks']]==[5,37]
              and report['earned']==report['paid']==1 and report['effects']==2
              and all(events[h-1]['owed']==65 for h in (13,14,15,23,24,36)),'continuing history')
    if name=='crossing':
        check(pd['first']==13 and pd['retired']==6 and not r['reports'],'crossed retirement')
    if name=='drift':
        check(pd['first']==pd['retired']==7 and r['revoked'] and not r['reports'] and r['pending'],
              'first quorum drift')
    if name=='dependency':
        check(r['case']['challenge'] and not r['case']['final'] and not r['reports'] and
              len(r['vacant'])==2 and pd['first'] is None,'unproved appeal')


def verify(root,edition,profile,pins):
    from .audit import audit
    check(set(pins)==set(NAMES) and len({p['origin'] for p in pins.values()})==len(NAMES),
          'distinct histories required')
    result={}
    for name in NAMES:
        p=pins[name]
        check(p['edition']==edition and p['profile']==profile,'target mismatch')
        ledger=ex.replay(root/name,**p)
        report=audit(root/name,**p)
        terminal(name,ledger,report)
        result[name]=dict(**p,plan=report['reviewerPlan'],first=report['first'],retirement=report['retirement'],
                          events=report['reviewerEvents'],signatures=report['dualSignatureChecks'],
                          activations=report['activations'],supply=report['supply'],
                          founderRecords=report['founderRecordsIncludingOpening'],effects=report['effects'])
    return dict(status='ISOLATED_TEST_ONLY',authority=False,edition=edition,profile=profile,profiles=result)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--generate',action='store_true')
    group.add_argument('--checkpoints',type=Path)
    args=parser.parse_args()
    edition=ex.manifest(args.manifest)
    pins=generate(args.root,edition,args.profile) if args.generate else read(args.checkpoints)
    report=verify(args.root,edition,args.profile,pins)
    output=args.root/'report.json'
    if args.generate:
        with output.open('xb') as stream:
            stream.write(codec.canonical(report))
    check(output.read_bytes()==codec.canonical(report),'projection changed')
    print(json.dumps(dict(status=report['status'],heights={k:v['height'] for k,v in pins.items()})))


if __name__=='__main__':
    main()
