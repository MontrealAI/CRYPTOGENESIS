"""Independent receipt, signature and accounting checks with no ledger imports.

A pinned origin, edition and terminal checkpoint must arrive independently.
This code does not adjudicate the underlying roles' real-world independence.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha384, sha3_384
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

OPENING = {'frontier':500000000,'security':200000000,'ecosystem':150000000,
           'treasury':97800000,'personal':52200000,'fees':0,'provider':0}
SUITES = {'ml-dsa-65': ('308207b2300b0609608648016503040312038207a100',1952,3309),
          'slh-dsa-sha2-128f': ('3030300b0609608648016503040315032100',32,17088)}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def raw(obj):
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')


def read(path):
    with path.open('rb') as f:
        data = f.read(2**21+1)
    obj = json.loads(data)
    need(len(data)<=2**21 and data == raw(obj),'encoding')
    return obj


def digest(kind, obj):
    data = b'CRYPTOGENESIS/digest/v1\0'+kind.encode('ascii')+b'\0'+raw(obj)
    return sha384(data).hexdigest()+':'+sha3_384(data).hexdigest()


def verify(job):
    policy, signatures, msg = job
    need(set(policy['keys'])==set(signatures)==set(SUITES) and policy['threshold']==2,'suite')
    with TemporaryDirectory() as folder:
        root=Path(folder)
        (root/'message').write_bytes(msg)
        for name,(prefix,keysize,sigsize) in SUITES.items():
            key=base64.b64decode(policy['keys'][name],validate=True)
            sig=base64.b64decode(signatures[name],validate=True)
            marker=bytes.fromhex(prefix)
            need(len(key)==len(marker)+keysize and key.startswith(marker) and len(sig)==sigsize,'wire length')
            (root/'key').write_bytes(key)
            (root/'signature').write_bytes(sig)
            subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pkeyopt','context-string:CRYPTOGENESIS-v1',
                            '-pubin','-keyform','DER','-inkey','key','-sigfile','signature','-in','message'],
                           cwd=root,check=True,capture_output=True,timeout=20)


def opening_proof(path,root,policies,approve):
    """Reconstruct the expected prior, capacities, fixed table and separate seal."""
    x=root['instrument']
    e=x['opening']
    r=e['record']
    mode=r['mode']
    count={'zero':0,'partial':2,'ordinary':4}[mode]
    ordinary=count==4
    seats,owners=r['seats'],r['owners']
    payers={a for a,v in OPENING.items() if v}
    review={'review1','review2','review3','review4'}
    need(set(seats)=={'gov'+str(i+1) for i in range(count)}
         and set(owners)=={'owner-'+a for a in payers},'opening capacities')
    validators=x['genesis']['validators']
    accounts=x['genesis']['accounts']
    entries=[dict(
        account=a, atoms=units*10**9, beneficiary='original-founder' if a=='personal' else 'restricted-'+a,
        owner=digest('os-owner',owners['owner-'+a]), custody=digest('os-custody',accounts[a]['policy']),
        recovery=digest('os-recovery',x['roles']['backup-'+a])) for a,units in OPENING.items() if units]
    anchor={k:x[k] for k in ('edition','profile','build','terms','roles','genesis')}
    if 'reviewPlan' in x:
        anchor['reviewPlan']=x['reviewPlan']
    expected=dict(kind='TEST-prior-instrument-v1',mode=mode,sequence=0,opened=False,
        edition=x['edition'],profile=x['profile'],scope=digest('os-test-scope',anchor),
        units='valueless-TEST',foundingRecognized=not ordinary,liveThrough=0 if ordinary else 1,
        terminated=ordinary,constituted=ordinary,seats=seats,owners=owners,entries=entries,
        purposes=dict(frontier='discovery',security='operations',ecosystem='builders',treasury='continuity'),
        review='examiner-and-full-roster-review-quorum',unanimousSeal=['v1','v2','v3','v4'],
        appointment='prior-acceptance-only',feeCollector='fees',releaseAllowed=False,
        instruction='record-fixed-table-once',controls='synthetic-common-administration')
    prior=digest('os-test-prior',expected)
    component='governors' if ordinary else 'founding'
    request=dict(boundary=1,prior=prior,component=component,office='founder',active=True,
                 disputed=False,conflict=False,examiner='examiner',personalOwner='owner-personal',
                 termsCertain=True,linkedBenefits=[],release=False,financial=False)
    detached=dict(record=expected,signatures=e['signatures'],prior=prior)
    need(raw(read(path/'opening-prior'))==raw(detached) and raw(e)==raw(dict(**detached,request=request)),
         'opening predecessor')
    need(set(e['signatures'])=={'identity','witness'}|set(seats),'missing prior attestation')
    need(set(validators)==set(expected['unanimousSeal']) and
         {'founder','operator','witness','identity','examiner',*review}<=set(x['roles']),'missing capacity policy')
    policies.update(seats)
    policies.update(owners)
    keys=[k for policy in policies.values() for k in policy['keys'].values()]
    need(len(keys)==len(set(keys))==2*len(policies),'opening key isolation')
    signed=set(root['signatures'])
    required=(set(x['roles'])-review)|set(validators)|payers|set(owners)|{'fees'}
    voters=set(seats) if ordinary else set()
    need(required<=signed<=required|review|voters and len(signed & review)>=3 and
         (not ordinary or len(signed & voters)*3>2*len(voters)),'opening assent')
    thresholds={'review':3}
    if ordinary:
        thresholds['governors']=3
    need(raw(x['admission'])==raw(dict(capacity='Founder+'+component,code='OK',kind='origin',
              roles=sorted(required),thresholds=thresholds,workflow='W04')),'opening admission')
    approve(r,e['signatures'],policies)
    approve(x,root['signatures'],policies)
    return dict(mode=mode,prior=prior,financialEffect=False)


class ReviewerAudit:
    """Reconstruct the constitutive register without using the engine's phase or role functions."""
    def __init__(self,x,policies):
        self.seats=['review1','review2','review3','review4']
        self.vacant={}
        self.retired=set()
        self.generation=0
        self.pending=self.case=self.assent=None
        self.held=self.revoked=False
        self.clock=0
        self.reports={}
        self.events=[]
        self.plan=None
        self.cert={'restorecert'+str(n) for n in range(1,5)}
        self.confirm={'restoreconfirm'+str(n) for n in range(1,5)}
        self.reserves=['reserve-review1','reserve-review2']
        if 'reviewPlan' in x:
            p=x['reviewPlan']
            anchor={k:x[k] for k in ('edition','genesis','roles','terms','build','profile')}
            special={'seat-witness','seat-custody',*self.reserves,*self.cert,*self.confirm}
            roles=set(self.seats)|special|{'founder','examiner','hearing','appeal','operator'}
            need(p['constituted'] is True and p['body']=='reviewers' and
                 p['anchor']==digest('reviewer-test-scope',anchor) and p['threshold']==3 and
                 p['order']==p['roster']==self.seats and p['reserve']==self.reserves and
                 p['alternates']==[] and p['through']==90 and p['benefit']==0 and
                 p['advance']==dict(holderGeneration=1,event='authentication-loss',planOrder=self.seats,
                    sequence=[['review3','reserve-review1'],['review2','reserve-review2']],
                    witness='seat-witness',revocable=True,scope='reviewer-repair-only') and
                 set(p['policies'])==special and set(p['dependencies'])==roles and
                 len(set(p['dependencies'].values()))==len(roles) and
                 set(p['panels']['restorecert'])==self.cert and set(p['panels']['restoreconfirm'])==self.confirm,
                 'prior reviewer plan')
            self.plan=digest('reviewer-test-plan',p)
            policies.update(p['policies'])

    @property
    def available(self):
        return set(self.seats)-set(self.vacant)

    def step(self,cmd,signed,pd,first,accounts,previous):
        a,d,h,time=cmd['action'],cmd['data'],cmd['height'],cmd['utc']
        sig=set(signed)
        need(time>=self.clock and sig.isdisjoint(set(self.vacant)|self.retired)
             and not (self.held and 'founder' in sig),'ineligible signer or time')
        self.clock=time
        if a in ('appoint','freeze','restore','renew','loss','return','casehold'):
            need(len(sig & self.available)>=3,'reviewer quorum')
        if not self.plan:
            need(not a.startswith('review') and 'reviewRepair' not in pd,'missing prior plan')
            return
        record=pd['reviewRepair']
        if a=='restore' and d['target']=='founder':
            self.held,self.revoked=False,True
        c=self.case
        if c and c['challenged'] and not (c['ruled'] or c['referral'] or c['appeal']):
            deadlines=[(c['received']+30*86400,'reasons')]
            if c['assigned']:
                deadlines.append((c['status']+7*86400,'status'))
            else:
                deadlines.append((c['received']+7*86400,'assignment'))
            due,reason=min(deadlines)
            if time>due:
                c['referral']=digest('reviewer-test-overdue',[c['notice'],c['ground'],c['received'],reason,due])
                c['referredAt']=time
        signed_body=digest('reviewer-test-signed',cmd)
        if a.startswith('review'):
            need(first is None and h<=90 and raw(previous)==raw(accounts) and
                 cmd['admission']['plan']==self.plan and cmd['admission']['generation']==self.generation and
                 cmd['admission']['capacity']=='separate-review-plan','reviewer scope')
            roles=set()
            if a=='reviewplan':
                need(h==1 and not self.assent and d['plan']==self.plan,'enrollment')
                roles={'founder','examiner','operator','seat-witness','seat-custody',*self.reserves}
                self.assent=signed_body
            else:
                need(self.assent,'missing prior enrollment')
            if a=='reviewrevoke':
                roles={'founder'}
                self.revoked=True
            if a=='reviewqueue':
                need(not self.pending and not c and d['report']==digest('reviewer-test-report',d['id']),'queue')
                self.pending=d
                roles={'operator',next(i for i in self.seats if i in self.available)}
            if a=='reviewnotice':
                losses=d['losses']
                need(not c and d['id']=='repair'+str(self.generation+1) and d['plan']==self.plan and d['exhausted'] is True
                     and set(losses)<=set(self.seats) and len(losses)==2 and self.vacant.items()<=losses.items()
                     and all(reason in ('death','permanent-incapacity','irrevocable-resignation') for reason in losses.values())
                     and d['outgoing']==next(n for n in self.seats if n in losses)
                     and d['candidate']==self.reserves[self.generation] and d['conflict'] is False,
                     'wrong vacancies, alternates or order')
                self.held=d['basis']=='prior'
                if self.held:
                    need(not self.revoked and d['outgoing']==('review3','review2')[self.generation] and
                         self.retired==set(['review3'][:self.generation]) and d['event']=='authentication-loss'
                         and cmd['admission']['assent']==self.assent,'prior assent')
                else:
                    need(d['basis']=='current' and d['event']=='present','current assent')
                source=[d[k] for k in ('id','plan','losses','basis','candidate','outgoing','event')]
                need(all(d[k]==digest('reviewer-test-'+k,source) for k in ('evidence','publication','delivery')),
                     'loss evidence and notice')
                need(len(sig&self.cert)>=3,'certification panel')
                roles={'seat-witness','examiner','operator'}|(sig&self.cert)
                need(not any(g['active'] for g in pd['grants'].values()),'stale reviewer authority')
                self.vacant=dict(losses)
                self.case=dict(**d,notice=signed_body,deadline=(time//86400+15)*86400,appeal=None,
                               challenged=False,assigned=False,ruled=False,disposition=None,referral=None,referredAt=None)
            if a in ('reviewchallenge','reviewjudgment','reviewappeal','reviewinstall'):
                need(c and c['id']==d['id'],'different case')
            if a=='reviewchallenge':
                need(not c['challenged'],'repeat challenge')
                c.update(challenged=True,received=time,ground=d['grounds'])
                roles={'witness'}
            if a=='reviewjudgment':
                need(c['challenged'] and not (c['ruled'] or c['referral'] or c['appeal'])
                     and d['evidence']==digest('reviewer-test-'+d['stage'],c['notice']),'hearing window')
                if d['stage']=='assign':
                    need(not c['assigned'],'reassignment')
                    c.update(assigned=True,assignment=time,status=time)
                else:
                    need(c['assigned'],'no assignment')
                    if d['stage']=='status':
                        c['status']=time
                    elif d['stage']=='escalate':
                        c.update(referral=signed_body,referredAt=time)
                    else:
                        need(d['stage']=='ruling','unknown hearing stage')
                        c.update(ruled=True,decision=signed_body)
                roles={'hearing'}
            if a=='reviewappeal':
                basis=c.get('decision') or c['referral']
                need(basis and not c['appeal'] and d['ruling'] in ('uphold','deny') and
                     d['evidence']==digest('reviewer-test-'+d['ruling'],basis),'appeal')
                c.update(appeal=d['ruling'],disposition=signed_body)
                roles={'appeal'}
            if a=='reviewinstall':
                need(time>=c['deadline'] and all(d[k]==c[k] for k in ('notice','basis','candidate','outgoing'))
                     and (not c['challenged'] or c['appeal']=='uphold') and
                     cmd['admission']['disposition']==c['disposition'] and
                     all(d[k]==digest('reviewer-test-'+k,c['notice']) for k in ('rights','custody')),
                     'scope or notice')
                need(len(sig&self.cert)>=3 and len(sig&self.confirm)>=3,'panel threshold')
                roles={'seat-witness','seat-custody','operator','examiner',c['candidate']}|(sig&(self.cert|self.confirm))
                if c['basis']=='current':
                    roles.add('founder')
                else:
                    need(self.held and not self.revoked and cmd['admission']['assent']==self.assent,'spent assent')
                self.retired.add(c['outgoing'])
                self.seats[self.seats.index(c['outgoing'])]=c['candidate']
                del self.vacant[c['outgoing']]
                self.generation+=1
                need(len(self.available)==3,'wrong minimum')
                self.case=None
            if a=='reviewrestart':
                need(not c and self.pending==d and len(sig&self.available)>=3,'fresh approvals')
                self.reports[d['id']]=dict(report=d['report'],approval=signed_body,height=h,scope='review-only')
                self.pending=None
                roles={'operator'}|(sig&self.available)
            need(sig==roles and roles,'wrong capacities')
        if self.case:
            actual=record['case']
            need(actual['referral']==self.case['referral'] and actual['referredAt']==self.case['referredAt']
                 and actual['status']==self.case.get('status') and actual['assignment']==self.case.get('assignment'),
                 'reviewer clock discrepancy')
        need(record['roster']==self.seats and record['vacant']==self.vacant
             and record['generation']==self.generation and set(record['retired'])==self.retired
             and record['reports']==self.reports and record['plan']==self.plan
             and record['holderLost']==self.held and record['revoked']==self.revoked
             and bool(record['pending'])==bool(self.pending) and bool(record['case'])==bool(self.case),
             'reviewer register discrepancy')
        self.events.append(dict(height=h,action=a,roles=sorted(sig),first=pd['first'],retired=pd['retired'],
            phase=cmd['phase'],generation=self.generation,roster=self.seats[:],vacant=sorted(self.vacant),
            eligible=len(self.available),required=3,case=(self.case or c or {}).get('id'),
            basis=(self.case or c or {}).get('basis'),owed=sum(
                item['principalDue']+item['feeRoom'] for item in pd['claims'].values() if item['status']=='due'),
            repairApprovals=dict(certification=len(sig&self.cert),confirmation=len(sig&self.confirm)),
            reviewVotes=0 if a=='reviewinstall' else len(sig&self.available)))


def audit(path,edition,origin,height,tip,profile):
    root=read(path/'origin')
    x=root['instrument']
    need(digest('os-instrument',x)==origin and x['edition']==edition and x['profile']==profile,'origin')
    validators=x['genesis']['validators']
    accounts=x['genesis']['accounts']
    funds={n:units*10**9 for n,units in OPENING.items()}
    nonce={n:0 for n in funds}
    need(raw(funds)==raw({n:a['balance'] for n,a in accounts.items()}) and len(validators)==4,'opening')
    policies={**x['roles'],**validators,**{n:a['policy'] for n,a in accounts.items()}}
    queue={n:[] for n in funds}
    paid,claims,grants,services,refs=set(),{},{},set(),set()
    issued,orders,effects,remaining={},{},{},{}
    appointments,absent=set(),set()
    founderReuse=[]
    checks=[]
    changes=[]
    independent=[]
    activation=None
    jobs=[]
    founder=[]
    def approve(body,signatures,pool):
        for actor,signature in signatures.items():
            jobs.append((pool[actor],signature,b'OS/isolated-test/1\0'+raw([actor,body])))
    roster=ReviewerAudit(x,policies)
    proof=opening_proof(path,root,policies,approve)
    appointments=set(x['opening']['record']['seats'])
    parent=origin
    first=retired=0 if proof['mode']=='ordinary' else None
    previous_cases={}
    previous_accounts={n:dict(**a,nonce=0) for n,a in accounts.items()}
    case_checks=[]
    for h in range(1,height+1):
        row=read(path/str(h))
        block,state=row['block'],row['state']
        b,cert=block['body'],block['certificate']
        need(len(b['transactions'])==1 and len(cert)>=3 and set(cert)<=set(validators),'certificate')
        need(raw(b)==raw(dict(protocol=1,chain_id=origin,parent_hash=parent,height=h,epoch=0,
                               state_root=digest('state',state),transactions=b['transactions'])),'state root or chain')
        for v,sig in cert.items():
            jobs.append((validators[v],sig,b'CRYPTOGENESIS/finality/v1\0'+raw(b)))
        parent=digest('block',b)
        need(raw(row['receipt'])==raw(dict(height=h,block_hash=parent,state_root=b['state_root'],transactions=1)),
             'receipt')
        item=b['transactions'][0]
        cmd,sigs=item['body'],item['signatures']
        need(cmd['origin']==origin and cmd['parent']==b['parent_hash'] and cmd['edition']==edition
             and cmd['height']==h==cmd['through'] and cmd['network']==profile,'proposal')
        act,d=cmd['action'],cmd['data']
        roster.step(cmd,sigs,state['operating'],first,state['accounts'],previous_accounts)
        if roster.plan:
            roster.events[-1]['receipt']=parent
        extra={}
        if act in ('restore','appoint'):
            extra['incoming']=d['policy']
        if act=='renew':
            extra.update({'next-'+n:k for n,k in d['backups'].items()})
        approve(cmd,sigs,{**policies,**extra})
        if 'founder' in sigs or (act=='restore' and d['target']=='founder'):
            founder.append(h)
        if act in ('earn','settle'):
            need('founder' not in sigs,'unexpected routine Founder request')
        if act=='restore':
            policies[d['target']]=d['policy']
        if act=='renew':
            policies.update({'backup-'+n:k for n,k in d['backups'].items()})
        if act=='appoint':
            need(d['seat'] not in appointments and 'founder' in sigs and 'incoming' in sigs,'appointment')
            appointments.add(d['seat'])
            policies[d['seat']]=d['policy']
        if act in ('loss','return'):
            absent=set(d['seats']) if act=='loss' else set()
        available=appointments-absent
        permits=set(sigs)
        if act in ('mandate','authorize','reuse','reissue','discharge','revoke','ratify','activate'):
            need(len(roster.available & permits)>=3,'review votes')
            if act!='reuse':
                need('founder' in permits,'missing strategic assent')
            if first is not None:
                need(len(permits & available)*3>len(appointments)*2,'Governor votes')
            else:
                need(retired is None and h<=x['terms']['foundingThrough']
                     and not (appointments & permits),'imputed votes')
            if act in ('ratify','activate'):
                need(len(permits & set(validators))>=3,'ratifier votes')
        if act=='mandate':
            need(d['id'] not in issued and d['payer'] in permits,'mandate')
            issued[d['id']]=[d,0,digest('os-approval',cmd)]
        if act in ('authorize','reuse','reissue'):
            mandate=issued[d['mandate']]
            mandate[1]+=d['cap']
            need(mandate[1]<=mandate[0]['ceiling'] and d['payer'] in permits
                 and all(d[k]==mandate[0][k] for k in ('payer','purpose','recipient')),'aggregate scope')
            if act=='reuse':
                need(d==mandate[0]['advance'] and 'founder' not in permits and
                     cmd['admission']['founderAssent']==mandate[2] and mandate[2] not in founderReuse,'prior assent')
                founderReuse.append(mandate[2])
            if act=='reissue':
                need(d['previous'] in grants and d['until']>grants[d['previous']][0]['until'],'renewal')
            need(d['id'] not in grants and d['payer'] in ('frontier','security','ecosystem','treasury'),
                 'invalid reserve')
            grants[d['id']]=[d,0]
        if act=='earn':
            claim=d['claim']
            g=grants[d['id']]
            need(claim not in claims and d['service'] not in services and all(
                d[k]==g[0][k] for k in ('amount','recipient','fee','purpose')),'duplicate or changed service')
            g[1]+=d['amount']+d['fee']
            need(g[1]<=g[0]['cap'],'gross cap')
            services.add(d['service'])
            need({'examiner','operator','provider'}<=permits and h<=g[0]['until'],'service admission')
            claims[claim]=(g[0]['payer'],d)
            orders[claim]=[[40,4],[60,5]] if g[0]['installments'] else [[100,9]]
            remaining[claim]=[100,9]
            queue[g[0]['payer']].append(claim)
        if act in ('discharge','settle','owner','delegated'):
            if act in ('discharge','settle'):
                need(not any(c['terms']['effect']==d['effect'] and
                             (c['held'] or c['material'] or c['prior'] or c['withheld'])
                             for c in previous_cases.values()),'blocked effect')
                claim=d['claim']
                payer,initial=claims[claim]
                need(payer in sigs and claim not in paid and queue[payer][0]==claim,'custody or priority')
                grant=grants[initial['id']][0]
                if act=='settle':
                    need(h<=grant['until'],'expired')
                    if len(available)*3<=len(appointments)*2 and first is not None:
                        need(grant['independence'] and cmd['admission']['capacity']=='prior-independent-execution',
                             'no independent execution')
                        independent.append(h)
                amount,fee=orders[claim].pop(0)
                number=1+sum(v['claim']==claim for v in effects.values())
                ref=claim+':'+str(number)
                need(d==dict(claim=claim,effect=ref,amount=amount,fee=fee,recipient=initial['recipient'])
                     and ref not in effects,'duplicated or altered effect')
                effects[ref]=dict(d)
                remaining[claim][0]-=amount
                remaining[claim][1]-=fee
                if not orders[claim]:
                    need(remaining[claim]==[0,0],'unpaid installment')
                    queue[payer].pop(0)
                    paid.add(claim)
                checks.append(dict(height=h,**d,remaining=remaining[claim][:]))
                data=d
            else:
                payer,data='personal',d
                need(d['ref'] not in refs,'duplicate payment')
                refs.add(d['ref'])
            funds[payer]-=data['amount']+data['fee']
            nonce[payer]+=1
            funds['fees']+=data['fee']
            funds[data['recipient']]+=data['amount']
        pd=state['operating']
        need(raw(pd['openingProof'])==raw(proof),'opening changed')
        if act.startswith('case'):
            need(raw(previous_accounts)==raw(state['accounts']),'case changed account')
            case_checks.append(h)
        previous_accounts=state['accounts']
        previous_cases=pd['distributionCases']
        if act=='activate':
            need(pd['revision']==len(changes)+1 and cmd['revision']==len(changes),'revision')
            changes.append(h)
        need(set(pd['effects'])==set(effects),'effect index')
        for k,v in effects.items():
            need(pd['effects'][k]['terms']==v,'changed installment')
        for k,v in remaining.items():
            c=pd['claims'][k]
            need([c['principalDue'],c['feeRoom']]==v and claims[k][1]==c['order'],'unpaid drift')
        if act=='appoint' and d['ready']:
            need(first is None,'second handoff')
            first=h
        if retired is None and (first is not None or act=='terminate' or h>x['terms']['foundingThrough']):
            retired=h
        need(pd['first']==first and pd['retired']==retired,'authority history')
        need(set(claims)==set(pd['claims']) and all(pd['claims'][k]['status']==('paid' if k in paid else 'due')
                                                    for k in claims),'debt drift')
        need(sum(funds.values())==10**18 and min(funds.values())>=0,'supply')
        actual={n:(a['balance'],a['nonce'],a['policy']) for n,a in state['accounts'].items()}
        need(raw(actual)==raw({n:(funds[n],nonce[n],policies[n]) for n in funds}),'account mismatch')
    need(parent==tip,'tip')
    with ThreadPoolExecutor(max_workers=3) as workers:
        list(workers.map(verify,jobs))
    report=dict(profile=profile,edition=edition,origin=origin,tip=tip,height=height,
                openingMode=proof['mode'],openingPrior=proof['prior'],
                predecessorChecks=len(x['opening']['signatures']),caseNoDebit=case_checks,
                first=first,retirement=retired,dualSignatureChecks=len(jobs),founderHeights=founder,
                founderRecordsIncludingOpening=len(founder)+1,earned=len(claims),paid=len(paid),fees=funds['fees'],
                activations=changes, installmentChecks=checks, preservedExecution=independent,
                reusedAssents=len(founderReuse),effects=len(effects),supply=str(sum(funds.values())),status='TEST-RECEIPTS-VERIFIED')
    if roster.plan:
        report.update(reviewerPlan=roster.plan,reviewerEvents=roster.events)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('--edition',required=True)
    parser.add_argument('--origin',required=True)
    parser.add_argument('--height',required=True,type=int)
    parser.add_argument('--tip',required=True)
    parser.add_argument('--profile',required=True)
    print(json.dumps(audit(**vars(parser.parse_args())),indent=2))
