"""Isolated TEST. Disposable role keys and simulated facts under one controller."""
import argparse
from pathlib import Path
from . import exercise as ex,reviewer_trial as rt,reviewers as rr
from .exercise import codec,check,read,m,L

NAMES=('partial','strict','both','expiry','alternate','permanent')


class History(ex.Trial):
    """Save denied requests separately. Never ask validators to certify an alternative."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.negatives=[]

    def no(self,label,action,d=None,omit=(),extra=(),reason=None):
        probe=dict(height=self.ledger.height,label=label,action=action,data=d or {},utc=self.utc)
        def attempt():
            item=self.item(action,d,omit,extra)
            probe['item']=item
            self.ledger.prepare_block([item])
        self.refuse(label,attempt,reason)
        self.negatives.append(dict(probe,reason=self.failures[-1]['reason']))

    def conflicting(self,args,notice_height):
        # Use an authentic panel signature on the earlier notice, never a
        # validator vote on a conflicting block. Commit must recheck the terms.
        item=self.item('reviewinstall',args)
        body=self.ledger.prepare_block([item])
        earlier=read(self.root/str(notice_height))['block']['body']['transactions'][0]
        body['transactions'][0]['signatures']['restorecert1']=earlier['signatures']['restorecert1']
        denied=dict(body=body,certificate={})
        label='notice signature at installation commit'
        self.refuse(label,lambda:self.ledger.commit(denied),'signature')
        self.negatives.append(dict(height=self.ledger.height,label=label,action='reviewinstall',
            data=args,utc=self.utc,attempt=denied,reason=self.failures[-1]['reason']))

    def stale(self,label,item):
        self.refuse(label,lambda:self.ledger.prepare_block([item]),'STALE_DECISION')
        b=item['body']
        self.negatives.append(dict(height=self.ledger.height,label=label,action=b['action'],
                            data=b['data'],utc=b['utc'],item=item,reason=self.failures[-1]['reason']))


def attendance(t,action,seat,**fields):
    r=rt.status(t)
    trace=[r['plan'],r['generation'],seat,fields.get('id'),fields.get('cause')]
    return dict(seat=seat,evidence=rr.receipt(action,trace),**fields)


def bind(d,**changes):
    data=dict(d,**changes)
    source=[data[k] for k in ('id','plan','branch','losses','basis','candidate','outgoing','event')]
    return dict(data,**{k:rr.receipt(k,source) for k in ('evidence','publication','delivery')})


def args_for(t):
    c=rt.status(t)['case']
    return dict(**{k:c[k] for k in ('id','notice','candidate','outgoing','basis')},
                **{k:rr.receipt(k,c['notice']) for k in ('rights','custody')})


def owner(t):
    t.do('owner',dict(ref='personal'+str(t.ledger.height),amount=1,fee=9,recipient='provider'))


def run(t,name):
    rt.start(t)
    q,d=rt.proposal(t)
    two=dict(outgoing=['review3','review4'],candidate=rr.RESERVES)
    if name=='partial':
        first,second=ex.split_claim(t)
        t.do('reviewqueue',q)
        t.do('reviewdissent',attendance(t,'reviewdissent','review2',id=q['id']))
        t.do('reviewavailability',attendance(t,'reviewavailability','review1'))
        t.no('one death plus absence','reviewnotice',bind(d,losses={'review3':'death'}),reason='NO_MINIMUM')
        t.no('disputed loss','reviewnotice',bind(d,losses=dict(d['losses'],review3='disputed')),reason='NOT_PERMANENT')
        t.no('temporary loss adds no seat','reviewnotice',bind(d,**two),reason='WRONG_RESTORATION_ORDER')
        t.do('reviewnotice',d)
        owner(t)
        t.utc=rt.status(t)['case']['earliest']
        args=args_for(t)
        t.no('missing reserve','reviewinstall',args,omit=[rr.RESERVES[0]],reason='MISSING_OR_UNEXPECTED')
        t.no('overfill','reviewinstall',dict(args,**two),reason='DIFFERENT_RESTORATION')
        t.do('reviewinstall',args)
        t.no('insufficient capacity','reviewrestart',q,reason='QUORUM_MISSING_review')
        t.no('unavailable seat cannot vote','reviewrestart',q,extra=['review1'],reason='INELIGIBLE_SIGNER')
        t.no('unearned revival','settle',second,reason='FRESH_DISPOSITION_REQUIRED')
        owner(t)
        ret=attendance(t,'reviewreturn','review1')
        t.no('missing return proof','reviewreturn',ret,omit=['review1'],reason='MISSING_OR_UNEXPECTED')
        t.do('reviewreturn',ret)
        t.no('capacity is not consent','reviewrestart',q,omit=['review2'],reason='QUORUM_MISSING_review')
        t.do('reviewrestart',q)
        for i in range(1,5):
            ex.add(t,i,i==4)
        ex.close_bridge(t,first,second,first_height=5)
    elif name=='strict':
        t.do('reviewqueue',q)
        t.no('incomplete fill','reviewnotice',d,reason='WRONG_RESTORATION_ORDER')
        t.no('reserve order','reviewnotice',bind(d,**dict(two,candidate=rr.RESERVES[::-1])),
             reason='WRONG_RESTORATION_ORDER')
        t.no('insufficient pool','reviewnotice',bind(d,losses=dict(d['losses'],review2='death'),**two),
             reason='INSUFFICIENT_RESERVE')
        t.do('reviewnotice',bind(d,**two))
        t.utc=rt.status(t)['case']['earliest']
        args=args_for(t)
        t.no('one acceptance omitted','reviewinstall',args,omit=[rr.RESERVES[1]],reason='MISSING_OR_UNEXPECTED')
        t.no('one of two seats','reviewinstall',dict(args,candidate=d['candidate'],outgoing=d['outgoing']),
             reason='DIFFERENT_RESTORATION')
        t.do('reviewinstall',args)
        t.no('strict threshold retained','reviewrestart',q,omit=['review1'],reason='QUORUM_MISSING_review')
        t.do('reviewrestart',q)
    elif name in ('both','permanent'):
        for i in range(1,5):
            ex.add(t,i,i==4)
        seats={'seats':['gov1','gov2']}
        if name=='both':
            t.do('loss',seats)
        else:
            losses={'gov1':'death','gov2':'irrevocable-resignation'}
            proof=dict(losses=losses,evidence=rr.receipt('governor-loss',[t.origin,t.pd['roster'],losses]))
            t.no('missing independent examination','governorvacancies',proof,omit=['examiner'],reason='MISSING_OR_UNEXPECTED')
            t.do('governorvacancies',proof)
        t.do('reviewqueue',q)
        t.no('old initial route','reviewnotice',d,reason='FIRST_QUORUM_REASSESS')
        ordinary=rt.proposal(t)[1]
        t.no('joint repair','reviewnotice',bind(ordinary,losses=dict(ordinary['losses'],gov1='death')),
             reason='NOT_PERMANENT')
        t.do('reviewnotice',ordinary)
        t.no('governors cannot use reviewer plan','reviewnotice',bind(d,branch='ordinary',
             losses={'gov1':'death','gov2':'permanent-incapacity'}),reason='NO_FRESH_REPAIR')
        owner(t)
        t.utc=rt.status(t)['case']['earliest']
        args=args_for(t)
        if name=='permanent':
            t.conflicting(args,8)
            t.no('no joint installation','reviewinstall',dict(args,outgoing=['review3','gov1'],
                 candidate=rr.RESERVES),reason='DIFFERENT_RESTORATION')
            t.no('independent dependencies absent','reviewinstall',args,
                 omit=['restoreconfirm1','restoreconfirm2','seat-witness','examiner'],reason='QUORUM_MISSING_restoreconfirm')
        t.no('substitution from either affected body','reviewinstall',args,omit=['restorecert2'],
             extra=['gov3','review1'],reason='QUORUM_MISSING_restorecert')
        t.do('reviewinstall',args)
        t.do('reviewrestart',q)
        g=ex.mandate(ex.terms('after',until=30))
        t.no('failed combined approval','mandate',g,reason='NO_AUTHORITY')
        proposed=t.new('incoming')
        t.no('targeted linked seat','appoint',
             dict(seat='gov5',policy=proposed,linked=True,eligible=True,ready=False),reason='NOT_PURE_ADDITION')
        del t.keys['incoming']
        t.no('no revival','terminate',reason='ALREADY_RETIRED')
        if name=='permanent':
            t.no('cannot return permanently vacant seats','return',seats,reason='PERMANENT_GOVERNOR_VACANCY')
            t.no('no alternate Governor plan','restoregovernor',reason='ACTION_OUTSIDE_PROFILE')
            owner(t)
            return
        t.no('partial governor return','return',seats,omit=['gov2'],reason='MISSING_OR_UNEXPECTED')
        t.do('return',seats)
        t.no('conflict remains','mandate',g,omit=['gov2'],extra=['gov4'],reason='CONFLICT')
        t.do('mandate',g)
    elif name=='alternate':
        t.do('reviewqueue',q)
        t.do('reviewrecuse',attendance(t,'reviewrecuse','review2',id=q['id']))
        t.no('ordinary alternate available','reviewnotice',d,reason='ALTERNATES_REMAIN')
        alt=attendance(t,'reviewalternate','review4',candidate=rr.ALTERNATE,cause='irrevocable-resignation')
        t.no('missing alternate consent','reviewalternate',alt,omit=[rr.ALTERNATE],reason='MISSING_OR_UNEXPECTED')
        t.do('reviewalternate',alt)
        t.no('one residual vacancy and recusal','reviewnotice',bind(d,losses={'review3':'death'}),
             reason='NO_MINIMUM_REPAIR')
        t.no('recusal binds pending report','reviewrestart',q,extra=['review2'],reason='INELIGIBLE_SIGNER')
        t.do('reviewrestart',q)
    else:
        first,second=ex.split_claim(t)
        for i in (1,2,3):
            ex.add(t,i)
        t.do('grant',dict(id='AI',cap=55,until=28,recipient='provider'))
        for i in range(5):
            t.do('delegated',dict(id='AI',agent='agent'+str(i%2+1),ref='task'+str(i),
                                  amount=2,fee=9,recipient='provider'))
        t.do('reviewqueue',q)
        t.do('reviewavailability',attendance(t,'reviewavailability','review1'))
        t.do('reviewnotice',d)
        c=rt.status(t)['case']
        t.do('reviewchallenge',dict(id=q['id'],grounds=rr.receipt('challenge',c['notice'])))
        for stage in ('assign','status','status','status','ruling'):
            if stage=='status':
                t.utc+=7*rr.DAY
            t.do('reviewjudgment',dict(id=q['id'],stage=stage,evidence=rr.receipt(stage,c['notice'])))
        t.do('reviewappeal',dict(id=q['id'],ruling='uphold',
             evidence=rr.receipt('uphold',rt.status(t)['case']['judgment'])))
        check(t.ledger.height==24,'expiry boundary')
        t.no('standing after expiry','settle',second,reason='NO_AUTHORITY')
        t.no('fresh discharge after expiry','discharge',second,reason='NO_AUTHORITY')
        t.no('cannot replace expiry','terminate',reason='ALREADY_RETIRED')
        old=t.item('reviewinstall',args_for(t))
        t.ledger.prepare_block([old])
        t.do('reviewreturn',attendance(t,'reviewreturn','review1'))
        t.stale('pre-return panel signatures',old)
        t.do('reviewinstall',args_for(t))
        t.do('reviewrestart',q)
        t.no('no revival after repair','mandate',ex.mandate(ex.terms('new',until=50)),reason='NO_AUTHORITY')
        ex.add(t,4,True)
        t.no('pre-constitution repair route after first Governors','reviewnotice',d,reason='FIRST_QUORUM_REASSESS')
        ex.close_bridge(t,first,second,first_height=5)


def seal(t):
    # Detached issuer observation only. No institutional approval or finality.
    proofs=[]
    for index,probe in enumerate(t.negatives):
        with (t.root/('probe-'+str(index))).open('xb') as stream:
            stream.write(codec.canonical(probe))
        proofs.append(codec.digest('shortfall-denial',probe))
    records=dict(issuer=t.failures,probes=proofs)
    note=dict(kind='isolated-denials-only',origin=t.origin,tip=t.ledger.tip,
              edition=t.edition,records=codec.digest('shortfall-probes',records))
    return dict(**records,attestation=t.approve(note,['witness'])['witness'])


def generate(root,edition,profile):
    root.mkdir(mode=0o700)
    pins={}
    for name in NAMES:
        t=History(root/name,edition,profile,reviewer_plan=name if name in ('strict','alternate') else True)
        run(t,name)
        observations=seal(t)
        (t.root/'refusals.json').write_bytes(codec.canonical(observations))
        pins[name]=dict(edition=edition,profile=profile,origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,
                        observations=codec.digest('shortfall-observations',observations))
    (root/'checkpoints.json').write_bytes(codec.canonical(pins))
    return pins


def verify_history(path,pins,observations):
    from .audit import audit
    root=read(path/'origin')
    m.opening.compare_prior(root,read(path/'opening-prior'))
    ledger=m.OperatingLedger(root,pins['origin'],pins['edition'])
    check(ledger.profile==pins['profile'],'wrong profile')
    probes=[]
    for index,expected in enumerate(observations['probes']):
        probe=read(path/('probe-'+str(index)))
        check(codec.digest('shortfall-denial',probe)==expected,'denial record mismatch')
        probes.append(probe)
    note=dict(kind='isolated-denials-only',origin=pins['origin'],tip=pins['tip'],edition=pins['edition'],
              records=codec.digest('shortfall-probes',dict(issuer=observations['issuer'],probes=observations['probes'])))
    ledger._authorize(root['instrument']['roles']['witness'],observations['attestation'],
                      m.message('witness',note),[],all_keys=True)
    checked=[]
    for height in range(pins['height']+1):
        if height:
            row=read(path/str(height))
            receipt=ledger.commit(row['block'])
            check(receipt==row['receipt'] and codec.canonical(ledger.state)==codec.canonical(row['state']),
                  'different state or receipt')
        for probe in probes:
            if probe['height']!=height:
                continue
            before=ledger.tip,ledger.height,codec.canonical(ledger.state)
            item=probe.get('item')
            try:
                if 'attempt' in probe:
                    ledger.commit(probe['attempt'])
                elif item is None:
                    ledger.proposal(probe['action'],probe['data'],probe['utc'])
                else:
                    body=item['body']
                    check((body['action'],body['data'],body['utc'])==(probe['action'],probe['data'],probe['utc']),
                          'different denial request')
                    ledger.prepare_block([item])
            except L.LedgerError as err:
                check(str(err)==probe['reason'] and before==(ledger.tip,ledger.height,codec.canonical(ledger.state)),
                      'wrong refusal or partial change')
                checked.append({k:probe[k] for k in ('height','action','label','reason')})
            else:
                raise ValueError('denial no longer reproducible')
    check(ledger.tip==pins['tip'] and len(checked)==len(probes),'incorrect tip or probe coverage')
    return ledger,audit(path,**pins),checked


def terminal(name,ledger,report):
    pd=ledger.state['operating']
    r=pd['reviewRepair']
    steps={e['height']:e for e in report['reviewerEvents']}
    h,restart,fill={'partial':(11,14,1),'strict':(4,5,2),'both':(10,11,1),'permanent':(10,11,1),'expiry':(26,27,1),
                    'alternate':(4,5,0)}[name]
    check(ledger.height=={'partial':19,'strict':5,'both':13,'permanent':12,'expiry':29,'alternate':5}[name],
          'wrong final boundary')
    check(steps[h]['filled']==fill and steps[h]['validVotes']==0 and
          steps[restart]['validVotes']==steps[restart]['threshold'] and
          r['reports']['repair1']['height']==restart and len(r['retired'])==fill,'fill or fresh vote')
    if fill:
        check(steps[h]['repairApprovals']==dict(certification=3,confirmation=3)
              and steps[h]['structural']==steps[h]['threshold'],'unconfirmed shortfall')
    if name=='partial':
        check(steps[7]['available']==4 and steps[7]['validVotes']==0 and
              steps[9]['shortfall']==1 and steps[h]['available']==2 and steps[13]['available']==3
              and all(steps[i]['owed']==65 for i in range(5,19))
              and pd['first']==pd['retired']==18 and report['paid']==1,'partial repair')
    elif name=='strict':
        check(steps[h]['threshold']==4 and steps[h]['available']==4 and
              steps[3]['shortfall']==2 and not r['vacant'],'strict repair')
    elif name=='permanent':
        check(pd['first']==pd['retired']==5 and set(pd['governorVacancies'])==set(pd['absent'])=={'gov1','gov2'}
              and steps[h]['phase']==steps[12]['phase']=='lost' and steps[12]['action']=='owner'
              and steps[h]['available']==3,'remaining authority must stay held')
    elif name=='both':
        check(pd['first']==pd['retired']==5 and steps[h]['phase']=='lost'
              and steps[h]['governors']['absent']==['gov1','gov2'] and not pd['absent']
              and steps[h]['eligible']==3 and steps[13]['phase']=='ordinary','cross-body authority')
    elif name=='expiry':
        check(pd['first']==28 and pd['retired']==25 and pd['terminal']=='expired'
              and steps[25]['action']=='reviewreturn' and
              all(steps[i]['owed']==65 for i in range(5,29)) and report['paid']==1,'expiry')
    else:
        check(steps[h]['alternates']==1 and steps[h]['excluded']==1 and steps[h]['available']==3
              and not r['history'] and r['substitution'],'ordinary coverage')


def verify(root,edition,profile,pins):
    check(set(pins)==set(NAMES) and len({p['origin'] for p in pins.values()})==len(NAMES),'separate origins')
    results={}
    for name in NAMES:
        p=dict(pins[name])
        observations=read(root/name/'refusals.json')
        check(p.pop('observations')==codec.digest('shortfall-observations',observations) and
              p['edition']==edition and p['profile']==profile,'wrong instrument or probes')
        ledger,report,checked=verify_history(root/name,p,observations)
        terminal(name,ledger,report)
        results[name]=dict(**p,plan=report['reviewerPlan'],first=report['first'],retirement=report['retirement'],
            events=report['reviewerEvents'],signatures=report['dualSignatureChecks'],supply=report['supply'],
            founderRecords=report['founderRecordsIncludingOpening'],effects=report['effects'],
            activations=report['activations'],denials=checked,issuerRecords=len(observations['issuer']))
    return dict(status='ISOLATED_TEST_ONLY',authority=False,edition=edition,profile=profile,profiles=results)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--profile',choices=m.PROFILES,default=m.PROFILES[0])
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--generate',action='store_true')
    mode.add_argument('--checkpoints',type=Path)
    a=parser.parse_args()
    edition=ex.manifest(a.manifest)
    pins=generate(a.root,edition,a.profile) if a.generate else read(a.checkpoints)
    report=verify(a.root,edition,a.profile,pins)
    out=a.root/'report.json'
    if a.generate:
        with out.open('xb') as f:
            f.write(codec.canonical(report))
    check(out.read_bytes()==codec.canonical(report),'report discrepancy')
    print('ISOLATED_TEST_ONLY',[(k,r['height'],len(r['denials'])) for k,r in report['profiles'].items()])


if __name__=='__main__':
    main()
