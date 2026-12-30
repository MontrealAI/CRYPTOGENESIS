"""Keyless comparison of the two isolated installed runs. No ledger or signing imports."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha384, sha3_384
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_test import check_pins, PROFILES, ROLES, save, HERE
from review_binding import EDITION, ARCHIVE, checked, need, encode, digest
from wheels import KITS, WHEEL, REGISTER


def load(path):
    return json.loads(path.read_bytes())


def commitment(name, value):
    b = b'CRYPTOGENESIS/digest/v1\0' + name.encode() + b'\0' + encode(value)
    return sha384(b).hexdigest() + ':' + sha3_384(b).hexdigest()


def project(folder, checkpoint):
    """Re-derive selected Q24 and Q25 observations from a history after signature checks."""
    summary = load(folder/'summary.json')
    root = load(folder/'origin')
    x = root['instrument']
    need(x['terms']['initialAmendments'] == [], 'absent or unrecognized starting selection')
    n = checkpoint['height']
    need(n == len(summary['events']) and summary['tip']==checkpoint['tip']
         and summary['origin']==checkpoint['origin'], 'summary mismatch')
    roles = Counter(root['signatures'].keys())
    earlier = load(folder/'opening-prior')
    preseal = Counter(earlier['signatures'].keys())
    need(dict(preseal) == summary['priorRoleActions'] == {'identity':1,'witness':1}
         and all(earlier[k] == x['opening'][k] for k in ('record','signatures')),
         'prior action records')
    need(len(earlier['record']['entries']) == 5 and
         all('owner-'+r['account'] in roles and r['account'] in roles for r in earlier['record']['entries'])
         and all(v in roles for v in x['genesis']['validators']), 'incomplete opening')
    per_action = defaultdict(Counter)
    per_action['opening'].update(root['signatures'].keys())
    submit = Counter()
    validators = Counter()
    office = {0}
    personal = {0}
    queue = defaultdict(list)
    starts, grants, claims, effects, seats = {}, {}, {}, {}, set()
    renewed, assents, independent, changes, restored = [], [], [], [], []
    records = []
    first = retirement = None
    revision = 0
    for h in range(1,n+1):
        row = load(folder/str(h))
        tx, = row['block']['body']['transactions']
        b, votes = tx['body'], set(tx['signatures'])
        state = row['state']['operating']
        a, d, phase = b['action'], b['data'], b['phase']
        event = summary['events'][h-1]
        need(event['action']==a and event['roles']==sorted(votes) and event['height']==h,
             'role display mismatch')
        need(int(b['revision'])==revision, 'changed procedure before activation')
        roles.update(votes)
        per_action[a].update(votes)
        validators.update(row['block']['certificate'].keys())
        submit[a] += 1
        if 'founder' in votes or a=='restore' and d['target']=='founder':
            office.add(h)
        if 'personal' in votes or a=='restore' and d['target']=='personal':
            personal.add(h)
        if a in ('earn','settle'):
            need('founder' not in votes and not votes.intersection(seats), 'ministerial reapproval')
        if a=='appoint':
            need(d['seat'] not in seats and {'incoming','founder'}<=votes, 'appointment')
            seats.add(d['seat'])
            if d['ready']:
                need(first is None and 'witness' in votes and not votes.intersection(seats)
                     and state['retired']==h==state['first'], 'handoff')
                first = retirement = h
        if a=='restore':
            target = d['target']
            need({'witness','incoming'}<=votes and (target=='founder' or 'backup-'+target in votes),
                 'unproved replacement')
            restored.append(target)
        if a in ('mandate','authorize','reissue','reuse','discharge','ratify','activate'):
            need(len(votes & {'review1','review2','review3','review4'})>=3, 'review threshold')
            if phase=='ordinary':
                need(len(votes & seats)>2*len(seats)//3, 'institutional threshold')
            else:
                need(phase=='founding' and not votes.intersection(seats), 'invented authority')
            if a!='reuse':
                need('founder' in votes,'missing original assent')
        if a=='mandate':
            need(d['id'] not in starts and d['payer'] in votes, 'mandate')
            starts[d['id']] = dict(data=d, consent=commitment('os-approval',b), used=False, capacity=0,
                                    epoch=b['epoch'], roster=b['roster'], revision=revision)
        if a in ('authorize','reissue','reuse'):
            m=starts[d['mandate']]
            need('operator' in votes and d['payer'] in votes and d['id'] not in grants
                 and d['until']<=m['data']['until'] and m['capacity']+d['cap']<=m['data']['ceiling']
                 and all(m['data'][f]==d[f] for f in ('payer','purpose','recipient'))
                 and all(m[k]==b[k] for k in ('epoch','roster','revision')), 'scope changed')
            if a=='reuse':
                need(d==m['data']['advance'] and not m['used'] and 'founder' not in votes
                     and b['admission']['founderAssent']==m['consent'], 'reused consent')
                m['used']=True
                assents.append(h)
            if a=='reissue':
                prior=grants[d['previous']]
                need(not state['grants'][d['previous']]['active'] and d['until']>prior['terms']['until']
                     and all(d[k]==v for k,v in prior['terms'].items() if k not in ('id','previous','until')),
                     'invalid renewal')
                renewed.append(h)
            m['capacity']+=d['cap']
            grants[d['id']] = dict(terms=d, approved=commitment('os-approval',b), phase=phase,
                                   roster=b['roster'], spent=0)
        if a=='earn':
            g = grants[d['id']]
            ref=d['claim']
            terms = g['terms']
            need(ref not in claims and {'provider','operator','examiner'}<=votes and h<=terms['until']
                 and all(d[k]==terms[k] for k in ('amount','fee','recipient','purpose'))
                 and (terms['service'] is None or terms['service']==d['service']), 'unsupported obligation')
            g['spent']+=d['amount']+d['fee']
            need(g['spent']<=terms['cap'], 'overcommitment')
            claims[ref] = dict(amount=d['amount'], fee=d['fee'], terms=terms,
                               reservation=commitment('os-reservation',[checkpoint['origin'],ref,d]),
                               parts=0, payee=d['recipient'])
            queue[terms['payer']].append(ref)
        if a in ('settle','discharge'):
            ref=d['claim']
            c=claims[ref]
            t=c['terms']
            payer=t['payer']
            g=grants[t['id']]
            plan = [(40,4),(60,5)] if t['installments'] else [(100,9)]
            need(queue[payer][0]==ref and d['effect']==f"{ref}:{c['parts']+1}"
                 and d['effect'] not in effects and (d['amount'],d['fee'])==plan[c['parts']]
                 and d['recipient']==c['payee'] and payer in votes
                 and b['admission']['reservation']==c['reservation'], 'effect mismatch')
            if a=='settle':
                need(h<=t['until'] and b['admission']['originalApproval']==g['approved']
                     and (g['phase']!='founding' or retirement is None), 'retired settlement')
                if phase=='lost':
                    need(t['independence'] and b['roster']==g['roster'] and 'founder' not in votes
                         and not votes.intersection(seats), 'lost body cannot approve')
                    independent.append(h)
            c['amount']-=d['amount']
            c['fee']-=d['fee']
            c['parts']+=1
            if not c['amount']:
                need(not c['fee'], 'unreconciled fees')
                queue[payer].pop(0)
            need(state['effects'][d['effect']]['terms']==d, 'uncommitted payment')
            effects[d['effect']]=dict(height=h,payer=payer,principal=d['amount'],fee=d['fee'],
                                      claim=ref,unpaid=c['amount'],fee_room=c['fee'])
        if a in ('activate','ratify'):
            need(len(votes.intersection(x['genesis']['validators']))>=3, 'ratifier threshold')
            changes.append([h,a,d['id'],revision])
            revision += int(a=='activate')
        for ref, c in claims.items():
            target=state['claims'][ref]
            need((target['principalDue'],target['feeRoom'])==(c['amount'],c['fee'])
                 and target['reservation']==c['reservation'], 'debt projection')
        due=sum(c['amount']+c['fee'] for c in claims.values())
        need(event['due']==due and event['revision']==revision and
             set(state['effects'])==set(effects), 'projection disagreement')
        records.append(dict(height=h,action=a,phase=phase,roles=sorted(votes),due=due))
    need(sorted(restored)==sorted(['founder','personal','treasury','security','ecosystem','frontier'])
         and state['coverage']>=2, 'recovery incomplete')
    need(assents and renewed and independent and revision==2 and changes[-1][1:]==['ratify','third',2]
         and state['proposals']['third']['ratified'] and not due, 'missing installed proof')
    need(effects['bridge:1']['unpaid']==60 and effects['bridge:1']['fee_room']==5
         and effects['bridge:1']['height']<first<effects['bridge:2']['height'], 'no handoff debt')
    need(summary['roleActions']==roles and summary['founderActionRecords']==len(office), 'workload mismatch')
    routine=sum(per_action[k]['founder'] for k in ('earn','settle','owner','delegated'))
    need(routine==summary['routineFounderRecords']==0, 'routine assent')
    return dict(prior_roles=dict(preseal),all_authority_records=sum(preseal.values())+sum(roles.values()),
                roles=dict(roles),actions=dict(submit),per_action={a:dict(r) for a,r in per_action.items()},
                validator_signatures=dict(validators), appointment_boundary=first, founder_records=len(office),
                owner_records=len(personal), combined_boundaries=len(office|personal),
                founder_routine=routine, effects=effects, restored=restored, renewals=renewed, reused=assents,
                independent_debits=independent, evolution=changes, observations=records,
                terminal_balances=event['balances'], refusals=summary['refusals'])


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--history',type=Path,required=True)
    p.add_argument('--cold',type=Path,required=True)
    p.add_argument('--pin',required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--reader',type=Path,default=HERE.parent/'engine/audit.py')
    args=p.parse_args()
    pins=check_pins(args.history,args.pin)
    args.out.mkdir(mode=0o700)

    def inspect(i):
        profile, producer, opposite=PROFILES[i],ROLES[i],ROLES[1-i]
        pin=pins['origins'][profile]
        for kit, path, mode in [(producer,args.history,'issue'),(opposite,args.cold,'verify')]:
            report=load(path/(kit+'-'+mode+'.json'))
            need(report['kit']==kit and report['zip_sha256']==KITS[kit] and report['base_wheel_sha256']==WHEEL
                 and report['edition']==EDITION and report['archive']==ARCHIVE and report['binding']==REGISTER
                 and report['derivative_sha256']==pin['wheel'] and report['profile']==profile
                 and report['summary_sha256']==pin['summary_sha256']
                 and all(report['history'][k]==pin[k] for k in ('height','origin','tip')), 'kit mismatch')
        folder=args.history/profile
        args_list=[s for k in ('height','origin','tip') for s in ('--'+k,str(pin[k]))]
        result=subprocess.check_output([sys.executable,'-IB',args.reader,folder,'--edition',EDITION,
                                        '--profile',profile,*args_list], text=True)
        audit=json.loads(result)
        save(args.out/(profile+'-audit.json'),audit)
        return project(folder,pin)

    with ThreadPoolExecutor(2) as pool:
        a,b=pool.map(inspect,range(2))
    x,y=[pins['origins'][k] for k in PROFILES]
    need(a==b and x['wheel']==y['wheel'] and x['origin']!=y['origin'] and x['tip']!=y['tip'],
         'different projections or repeated origin')
    save(args.out/'comparison.json',dict(common=a,pin=args.pin,derivative=x['wheel'],
         reader=digest(args.reader.read_bytes()),status='HOLD',
         scope='Matched selected effects on two valueless TEST origins. Refusals are issuer logs. Human effort is unobserved.'))
    print('Selected TEST projections match across two installations. No field authority.')


if __name__=='__main__':
    main()
