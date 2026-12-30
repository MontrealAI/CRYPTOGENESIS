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
            need(len({'review1','review2','review3','review4'} & permits)>=3,'review votes')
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
    return dict(profile=profile,edition=edition,origin=origin,tip=tip,height=height,
                openingMode=proof['mode'],openingPrior=proof['prior'],
                predecessorChecks=len(x['opening']['signatures']),caseNoDebit=case_checks,
                first=first,retirement=retired,dualSignatureChecks=len(jobs),founderHeights=founder,
                founderRecordsIncludingOpening=len(founder)+1,earned=len(claims),paid=len(paid),fees=funds['fees'],
                activations=changes, installmentChecks=checks, preservedExecution=independent,
                reusedAssents=len(founderReuse),effects=len(effects),supply=str(sum(funds.values())),status='TEST-RECEIPTS-VERIFIED')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('--edition',required=True)
    parser.add_argument('--origin',required=True)
    parser.add_argument('--height',required=True,type=int)
    parser.add_argument('--tip',required=True)
    parser.add_argument('--profile',required=True)
    print(json.dumps(audit(**vars(parser.parse_args())),indent=2))
