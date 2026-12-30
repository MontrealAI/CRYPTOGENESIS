"""Isolated TEST reviewer repair. No legal evidence, identities or authority.

The origin optionally includes a separately scoped pre-approved fixture plan.
The record is meaningful only with an authenticated origin. It authorizes no
network, payment, Governor vote, succession or adjudication by a repair panel.
"""
from copy import deepcopy
from cryptogenesis import codec,ledger as L
from cryptogenesis.ledger import _object

DAY=86400
ROSTER=['review1','review2','review3','review4']
RESERVES=['reserve-review1','reserve-review2']
GROUPS={name:[name+str(i) for i in range(1,5)] for name in ('restorecert','restoreconfirm')}
ALTERNATE='alternate-review4'
SPECIAL=['seat-witness','seat-custody',*RESERVES,*GROUPS['restorecert'],*GROUPS['restoreconfirm']]
PERMANENT=('death','irrevocable-resignation','permanent-incapacity')
ACTIONS={
    'reviewplan':'plan',
    'reviewrevoke':'plan',
    'reviewqueue':'id report',
    'reviewavailability':'seat evidence',
    'reviewreturn':'seat evidence',
    'reviewrecuse':'seat id evidence',
    'reviewdissent':'seat id evidence',
    'reviewalternate':'seat candidate cause evidence',
    'reviewnotice':'id plan branch losses exhausted candidate outgoing basis event conflict evidence publication delivery',
    'reviewchallenge':'id grounds',
    'reviewjudgment':'id stage evidence',
    'reviewappeal':'id ruling evidence',
    'reviewinstall':'id notice basis candidate outgoing rights custody',
    'reviewrestart':'id report'
}


def check(ok,reason):
    if not ok:
        raise L.LedgerError(reason)


def digest(kind,value):
    return codec.digest('reviewer-test-'+kind,value)


def scope(x):
    return digest('scope',{k:x[k] for k in ('edition','genesis','roles','terms','build','profile')})


def counts(full,threshold,permanent,excluded=0):
    check(all(type(v) is int for v in (full,threshold,permanent,excluded))
          and full>0 and 0<=permanent<=full and 0<=excluded<=full-permanent
          and full*2//3<threshold<=full,'BAD_BODY_COUNTS')
    structural=full-permanent
    return dict(structural=structural,shortfall=max(0,threshold-structural),available=structural-excluded)


def selection(r,losses):
    # Only permanent vacancies LEFT after ordinary coverage count.
    need=counts(len(r['roster']),r['threshold'],len(losses))['shortfall']
    check(need>0,'NO_MINIMUM_REPAIR')
    outgoing=[n for n in r['roster'] if n in losses][:need]
    incoming=RESERVES[len(r['retired']):][:need]
    check(len(incoming)==need,'INSUFFICIENT_RESERVE')
    return outgoing,incoming


def targets(d):
    def vector(value):
        if type(value) is str:
            return [value]
        check(type(value) is list and len(value)>1 and all(type(n) is str for n in value),
              'WRONG_RESTORATION_ORDER')
        return value
    return vector(d['outgoing']),vector(d['candidate'])


def plan(x,policies,threshold=3,alternates=None):
    labels=[*ROSTER,*SPECIAL,'founder','examiner','hearing','appeal','operator']
    if alternates:
        labels.append(ALTERNATE)
    return dict(version=2,anchor=scope(x),body='reviewers',constituted=True,roster=ROSTER,
        order=ROSTER,threshold=threshold,alternates=alternates or [],reserve=RESERVES,panels=GROUPS,policies=policies,
        dependencies={n:'synthetic-'+n for n in labels},
        signedAtOrigin=True,notice='fourteen-full-UTC-days',through=90,benefit=0,
        remit='constituted-reviewers-only',controller='common-TEST-administration',
        advance=dict(holderGeneration=1,event='authentication-loss',planOrder=ROSTER,
                     sequence=[['review3','reserve-review1'],['review2','reserve-review2']],
                     witness='seat-witness',revocable=True,scope='reviewer-repair-only'))


def enroll(trial,x,mode=True):
    check(mode in (True,'strict','alternate'),'UNKNOWN_REVIEWER_MODE')
    extra=[ALTERNATE] if mode=='alternate' else []
    x['reviewPlan']=plan(x,{role:trial.new(role) for role in [*SPECIAL,*extra]},
                         4 if mode=='strict' else 3,extra)


def install(x,pd):
    if 'reviewPlan' not in x:
        return
    terms=_object(x['reviewPlan'])
    check(terms.get('constituted') is True,'REVIEWERS_NOT_CONSTITUTED')
    check(terms.get('panels')==GROUPS,'WRONG_RESTORATION_PANELS')
    threshold,alternates=terms.get('threshold'),terms.get('alternates')
    check(type(threshold) is int and threshold in (3,4) and terms.get('order')==ROSTER
          and alternates in ([],[ALTERNATE]),'WRONG_RESTORATION_ORDER')
    policies=_object(terms.get('policies'),set(SPECIAL+alternates))
    deps=_object(terms.get('dependencies'))
    check(all(type(v) is str and v for v in deps.values()) and len(set(deps.values()))==len(deps),
          'SHARED_DEPENDENCY')
    check(codec.canonical(terms)==codec.canonical(plan(x,policies,threshold,alternates)),'DIFFERENT_REVIEWER_PLAN')
    pd['roles'].update(deepcopy(policies))
    pd['reviewRepair']=dict(plan=digest('plan',terms),through=terms['through'],enabled=False,
        prior=None,revoked=False,holderLost=False,roster=ROSTER[:],vacant={},retired=[],generation=0,
        pending=None,case=None,history=[],reports={},threshold=threshold,
        alternates=alternates[:],substitution=None,absent=[],recused=[],dissent={})


def electorates(pd):
    r=pd.get('reviewRepair')
    return {'review':r['roster'],**GROUPS} if r else {}


def unavailable(pd):
    r=pd.get('reviewRepair')
    if not r:
        return []
    return (list(r['vacant'])+r['retired']+r['absent']+(['review4'] if r['substitution'] else [])
            +(['founder'] if r['holderLost'] else []))


def receipt(stage,d):
    """Synthetic evidence commitments, always bound by the signed action."""
    return digest(stage,d)


def authority(r,pd,basis):
    check(basis in ('current','prior'),'WRONG_FOUNDER_BASIS')
    if basis=='prior':
        check(r['prior'] and not r['revoked'] and pd['roles']['founder']['version']==1,
              'PRIOR_ASSENT_UNAVAILABLE')
    else:
        check(not r['holderLost'] and 'founder' not in pd['frozen'],'CURRENT_FOUNDER_REQUIRED')


def guard(r,pd,c):
    check(c['generation']==r['generation'] and c['roster']==r['roster']
          and c['holder']==pd['roles']['founder']['version']
          and c['first']==pd['first'],'RESTORATION_CONTEXT_CHANGED')
    authority(r,pd,c['basis'])


def referral(c,utc):
    """Derive the first missed duty even if no one has submitted a status update."""
    if not c or not c['challenge'] or c['final'] or c['judgment']:
        return None
    if c['referral'] is not None:
        return c['referral']
    if c['assignment'] is None:
        due,reason=c['received']+7*DAY,'assignment'
    else:
        due,reason=min((c['received']+30*DAY,'reasons'),(c['status']+7*DAY,'status'))
    if utc<=due:
        return None
    return receipt('overdue',[c['notice'],c['challenge'],c['received'],reason,due])


def advance_clock(pd,utc):
    """A durable referral preserves the case. Time alone never decides it."""
    c=pd.get('reviewRepair',{}).get('case')
    overdue=referral(c,utc)
    if overdue and c['referral'] is None:
        c.update(referral=overdue,referredAt=utc)


def admission(pd,action,d,h,utc,facts):
    if action not in ACTIONS:
        return
    r=pd.get('reviewRepair')
    check(r is not None,'NO_REVIEWER_PLAN')
    route='initial' if pd['first'] is None else 'ordinary'
    if action=='reviewnotice':
        check(d['branch']==route,'FIRST_QUORUM_REASSESS')
    elif action in ('reviewchallenge','reviewjudgment','reviewappeal','reviewinstall'):
        check(not r['case'] or r['case']['first']==pd['first'],'FIRST_QUORUM_REASSESS')
    check(h<=r['through'],'REVIEWER_PLAN_EXPIRED')
    roles=[]
    thresholds={}
    p=r['pending']
    c=r['case']
    generation=r['generation']
    if 'plan' in d:
        check(d['plan']==r['plan'],'WRONG_REVIEWER_PLAN')
    if action=='reviewplan':
        check(h==1 and not r['enabled'],'PREVIOUS_ADMISSION_REQUIRED')
        roles=['founder','examiner','operator','seat-witness','seat-custody',*RESERVES,*r['alternates']]
    else:
        check(r['enabled'],'PLAN_NOT_ENROLLED')
    if action=='reviewrevoke':
        check(not r['revoked'],'PRIOR_ASSENT_UNAVAILABLE')
        roles=['founder']
    if action=='reviewqueue':
        check(not c and not p and generation<len(RESERVES),'REVIEWER_QUEUE_OCCUPIED')
        check(d['id']=='repair'+str(generation+1) and d['report']==receipt('report',d['id']),
              'PENDING_SCOPE')
        active=[n for n in r['roster'] if n not in unavailable(pd)]
        check(active,'NO_ELIGIBLE_REVIEWER')
        roles=['operator',active[0]]
    if action in ('reviewavailability','reviewreturn','reviewrecuse','reviewdissent','reviewalternate'):
        seat=d['seat']
        check(seat in r['roster'] and seat not in r['vacant'],'NOT_AN_ACTIVE_SEAT')
        check(d['evidence']==receipt(action,[r['plan'],generation,seat,d.get('id'),d.get('cause')]),
              'AVAILABILITY_EVIDENCE')
        if action=='reviewalternate':
            check(not c and r['alternates']==[ALTERNATE] and not r['substitution'] and seat=='review4'
                  and d['candidate']==ALTERNATE and d['cause'] in PERMANENT,'NO_ORDINARY_ALTERNATE')
            roles=['seat-witness','seat-custody','examiner',ALTERNATE]
        elif action=='reviewavailability':
            check(seat not in r['absent'],'ALREADY_UNAVAILABLE')
            roles=['seat-witness','examiner']
        elif action=='reviewreturn':
            check(seat in r['absent'],'NO_RETURN_DUE')
            roles=['seat-witness','examiner',seat]
        else:
            check(p and d['id']==p['id'] and seat not in r['absent']+r['recused'],'NOT_CURRENT_REPORT')
            roles=[seat]
    if action=='reviewnotice':
        # Pending business never supplies or conditions restoration authority.
        check(not c and generation<len(RESERVES) and d['id']=='repair'+str(generation+1),
              'NO_FRESH_REPAIR')
        losses=_object(d['losses'])
        check(d['exhausted'] is True,'ALTERNATES_REMAIN')
        check(set(losses)<=set(r['roster']) and all(cause in PERMANENT for cause in losses.values())
              and all(losses.get(name)==cause for name,cause in r['vacant'].items()),'NOT_PERMANENT')
        check(not ('review4' in losses and r['alternates'] and not r['substitution']),'ALTERNATES_REMAIN')
        selected=selection(r,losses)
        check(targets(d)==selected,'WRONG_RESTORATION_ORDER')
        check(d['conflict'] is False,'CONFLICTING_CONSENT')
        authority(r,pd,d['basis'])
        if d['basis']=='prior':
            check(d['outgoing']==('review3','review2')[generation] and
                  r['retired']==['review3'][:generation],'PRIOR_ORDER_NOT_COVERED')
        check(d['event']==('authentication-loss' if d['basis']=='prior' else 'present'),
              'UNQUALIFIED_FOUNDER_EVENT')
        source=[d['id'],r['plan'],route,losses,d['basis'],d['candidate'],d['outgoing'],d['event']]
        check(all(d[k]==receipt(k,source) for k in ('evidence','publication','delivery')),
              'REQUIRED_RESTORATION_EVIDENCE')
        roles=['seat-witness','examiner','operator']
        thresholds={'restorecert':3}
    if action in ('reviewchallenge','reviewjudgment','reviewappeal','reviewinstall'):
        check(c and d['id']==c['id'],'NO_MATCHING_REVIEW')
        guard(r,pd,c)
        if action=='reviewchallenge':
            check(not c['challenge'] and d['grounds']==receipt('challenge',c['notice']),'CHALLENGE_SCOPE')
            roles=['witness']
        if action=='reviewjudgment':
            stage=d['stage']
            check(c['challenge'] and not c['final'] and not c['judgment'],'WRONG_REVIEW_STAGE')
            check(referral(c,utc) is None,'ESCALATE_REVIEW')
            assigned=c['assignment'] is not None
            check((not assigned and stage=='assign') or (assigned and stage in ('status','ruling','escalate')),
                  'WRONG_REVIEW_STAGE')
            check(d['evidence']==receipt(stage,c['notice']),'MISSING_REVIEW_EVIDENCE')
            roles=['hearing']
        if action=='reviewappeal':
            # Direct escalation after a missed duty cannot depend on the body
            # which missed it issuing another vote. The separate appeal key is
            # required in every branch, including an express early referral.
            basis=c['judgment'] or referral(c,utc)
            check(basis and not c['final'] and d['ruling'] in ('uphold','deny')
                  and d['evidence']==receipt(d['ruling'],basis),'NO_REVIEW_DISPOSITION')
            roles=['appeal']
        if action=='reviewinstall':
            check(all(d[k]==c[k] for k in ('notice','outgoing','candidate','basis')),'DIFFERENT_RESTORATION')
            check(utc>=c['earliest'],'FULL_REVIEW_NOTICE')
            check(not c['challenge'] or c['final']=='uphold','UNRESOLVED_CHALLENGE')
            check(d['rights']==receipt('rights',c['notice']) and d['custody']==receipt('custody',c['notice']),
                  'MISSING_RESTORATION_RIGHTS')
            check(targets(c)==selection(r,r['vacant']),'WRONG_RESTORATION_ORDER')
            roles=['seat-witness','seat-custody','operator','examiner',*targets(c)[1]]
            thresholds={'restorecert':3,'restoreconfirm':3}
            if c['basis']=='current':
                roles.append('founder')
    if action=='reviewrestart':
        check(p and not c and p['state']=='restart' and all(p[k]==d[k] for k in ('id','report')),
              'FRESH_REVIEW_REQUIRED')
        roles=['operator']
        facts['excluded']=sorted(r['recused'])
        thresholds={'review':r['threshold']}
    facts.update(roles=sorted(roles),thresholds=thresholds,plan=r['plan'],generation=generation)
    if action in ('reviewnotice','reviewinstall'):
        losses=d['losses'] if action=='reviewnotice' else r['vacant']
        facts['calculation']=counts(len(r['roster']),r['threshold'],len(losses),
                                    len(set(r['absent'])-set(losses)))
        facts['requested']=len(targets(d)[1])
    if action in ('reviewnotice','reviewinstall') and d['basis']=='prior':
        facts.update(assent=r['prior'])
    if action=='reviewinstall':
        facts['disposition']=c['disposition']


def apply(pd,body,height):
    a,d,utc=body['action'],body['data'],body['utc']
    r=pd['reviewRepair']
    c=r['case']
    commitment=digest('signed',body)
    if a=='reviewplan':
        r.update(enabled=True,prior=commitment)
    elif a=='reviewrevoke':
        r['revoked']=True
    elif a=='reviewqueue':
        r['pending']=dict(**d,state='pending',firstVote=commitment)
    elif a=='reviewavailability':
        r['absent'].append(d['seat'])
        pd['epoch']+=1
    elif a=='reviewreturn':
        r['absent'].remove(d['seat'])
        pd['epoch']+=1
    elif a=='reviewrecuse':
        r['recused'].append(d['seat'])
    elif a=='reviewdissent':
        r['dissent'][d['seat']]=commitment
    elif a=='reviewalternate':
        r['roster'][r['roster'].index('review4')]=ALTERNATE
        r['substitution']=commitment
        r['absent']=[n for n in r['absent'] if n!='review4']
        if r['pending']:
            r['pending']['state']='restart'
        for g in pd['grants'].values():
            g['active']=False
        pd['epoch']+=1
    elif a=='reviewnotice':
        # These grants all depend on the original participating reviewer body.
        # Keep reservations and owner activity independent of the invalidated grant.
        for grant in pd['grants'].values():
            grant['active']=False
        r['vacant']=deepcopy(d['losses'])
        r['absent']=[n for n in r['absent'] if n not in r['vacant']]
        r['holderLost']=d['basis']=='prior'
        r['case']=dict(**deepcopy(d),notice=commitment,earliest=(utc//DAY+15)*DAY,
            generation=r['generation'],roster=r['roster'][:],holder=pd['roles']['founder']['version'],
            first=pd['first'],route=pd['retired'],epoch=pd['epoch'],challenge=None,
            assignment=None,judgment=None,final=None,disposition=None,
            status=None,updates=[],referral=None,referredAt=None)
    elif a=='reviewchallenge':
        c.update(challenge=d['grounds'],received=utc)
    elif a=='reviewjudgment':
        if d['stage']=='assign':
            c.update(assignment=utc,status=utc)
        elif d['stage']=='status':
            c['updates'].append(dict(at=utc,record=commitment))
            c['status']=utc
        elif d['stage']=='escalate':
            c.update(referral=commitment,referredAt=utc)
        else:
            c['judgment']=commitment
    elif a=='reviewappeal':
        c.update(final=d['ruling'],disposition=commitment)
    elif a=='reviewinstall':
        outgoing,incoming=targets(c)
        for gone,new in zip(outgoing,incoming,strict=True):
            r['roster'][r['roster'].index(gone)]=new
            r['retired'].append(gone)
            del r['vacant'][gone]
        check(len(r['roster'])-len(r['vacant'])==r['threshold'],'WRONG_REPAIRED_CAPACITY')
        r['generation']+=1
        if r['pending']:
            r['pending']['state']='restart'
        r['history'].append(dict(**c,height=height,proof=commitment))
        r['case']=None
        pd['epoch']+=1
    elif a=='reviewrestart':
        r['reports'][d['id']]=dict(report=d['report'],approval=commitment,height=height,scope='review-only')
        r.update(pending=None,recused=[],dissent={})
