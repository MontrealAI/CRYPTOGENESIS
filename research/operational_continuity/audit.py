"""Standalone receipt audit. No model or ledger import. Requires the pinned #433 reader and OpenSSL."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy

READER = '2260cad9446595bc5ad502f9c1eec3d506c9a3e5b070e40e72ba4ecc5a0a607b'
EDITION = '2d8ac31983969e4b511ea172022b00c0e36a0fe6aff90fb53f8efe6a174941c5'


def need(valid, msg):
    if not valid:
        raise ValueError(msg)


def audit(reader, path, origin, tip, count):
    need(sha256(reader.read_bytes()).hexdigest() == READER, 'unexpected verification library')
    r = runpy.run_path(str(reader))
    same, digest, read = r['same'], r['digest'], r['read']
    need(r['inventory'](path) == count, 'missing or extra heights')
    doc = read(path/'origin')
    x = doc['instrument']
    g = x['genesis']
    need(digest('os-instrument',x) == origin and x['edition'] == EDITION, 'review or origin mismatch')
    need(x['profile'] == g['name'] and x['profile'] in ('constitutional-test','inert-comparison-test')
         and g['launch_profile'] == 'pq-only-valueless-v1', 'unsupported scope')
    accounts = {k:dict(v,nonce=0) for k,v in g['accounts'].items()}
    same({k:v['balance'] for k,v in accounts.items()}, {k:v*10**9 for k,v in r['OPENING'].items()}, 'allocations')
    validators = g['validators']
    need(set(validators) == {'v1','v2','v3','v4'}, 'validator roster')
    roles = {**x['roles'],**validators,**{k:v['policy'] for k,v in accounts.items()}}
    seen, seats, absent, frozen = set(), set(), set(), set()
    for policy in roles.values():
        r['register'](seen,policy)
    counters, founder = Counter(), Counter()
    counters['phase-transitions'] = 0
    parent = origin
    claims, grants, payments, delegations, fees = {}, {}, {}, {}, 0
    changes, events = [], []
    holder = {'reserved_or_replacement':[0], 'personal_or_replacement':[0]}
    old_phase = None
    first = retired = None
    migration = 0
    coverage = 1

    def verify_votes(body, votes, incoming=None):
        facts = body['admission']
        allowed = set(facts['roles'])
        need(allowed <= set(votes) and not set(votes).intersection(frozen), 'missing or frozen role')
        if body.get('action') != 'return':
            need(not set(votes).intersection(absent), 'unavailable role')
        groups = {group:{group+str(i) for i in range(1,5)} for group in ('review','cert','confirm')}
        groups.update(ratifiers=set(validators), governors=seats, readiness=seats)
        for k,val in facts['thresholds'].items():
            full = groups[k]
            need(full and val == len(full)*2//3+1 and len(set(votes)&full)>=val, 'bad full-body tally')
            allowed |= full
        need(set(votes) <= allowed and not set(votes).intersection(facts.get('excluded',[])), 'unlisted role')
        auth = {**roles, **(incoming or {})}
        for n,sig in votes.items():
            r['verify'](auth[n],sig,b'OS/isolated-test/1\0'+r['raw']([n,body]))
        counters['authorized-role-pairs'] += len(votes)

    verify_votes(x,doc['signatures'])
    need('founder' in doc['signatures'], 'missing founder enrollment')
    founder['origin'] += 1
    for h in range(1,count+1):
        block = read(path/str(h))
        current, tx = r['certified'](block,validators,origin,parent,h)
        counters['validator-pairs'] += len(block['block']['certificate'])
        state = block['state']
        op = state['operating']
        need(digest('state',state) == block['receipt']['state_root'], 'unexpected state')
        same(state['validators'],validators,'changed validators')
        b, votes = tx['body'], tx['signatures']
        a,d,phase = b['action'], b['data'], b['phase']
        if phase!=old_phase:
            changes.append([h,phase])
            old_phase = phase
        need(b['parent']==parent and b['height']==b['through']==h and b['edition']==EDITION
             and b['origin']==origin and b['network']==g['name'] and b['revision']==migration, 'stale envelope')
        additions = {}
        if a in ('appoint','restore'):
            role = d['seat'] if a=='appoint' else d['target']
            version = 1 if a=='appoint' else roles[role]['version']+1
            r['register'](seen,d['policy'],version)
            additions['incoming'] = d['policy']
        if a=='renew':
            for n,p in d['backups'].items():
                r['register'](seen,p,roles['backup-'+n]['version']+1)
                additions['next-'+n] = p
        verify_votes(b,votes,additions)
        if 'founder' in votes or (a=='restore' and role=='founder'):
            founder[a] += 1
            holder['reserved_or_replacement'].append(h)
        if 'personal' in votes or (a=='restore' and role=='personal'):
            holder['personal_or_replacement'].append(h)
        if a in ('earn','settle'):
            need('founder' not in votes, 'routine founder signature')
        gross = 0
        if a=='appoint':
            need(role not in seats and 'incoming' in votes, 'duplicate or unaccepted seat')
            seats.add(role)
            roles[role] = d['policy']
            if len(seats)==4:
                need(first is None and retired is not None and d['ready'] is True
                     and {'operator','witness'}<=set(votes), 'missing first readiness')
                need(not seats.intersection(votes), 'unconstituted ballot')
                first = h
        if a=='terminate':
            need(first is None and retired is None, 'repeat retirement')
            retired = h
        need(a!='constitute','separate discretionary handoff')
        if a=='loss':
            absent = set(d['seats'])
        if a=='return':
            need(absent==set(d['seats']) and absent<=set(votes), 'unproved return')
            absent.clear()
        if a=='freeze':
            frozen = {'founder','personal','security','treasury','ecosystem','frontier'}
        if a=='restore':
            need(role in frozen and 'incoming' in votes and 'witness' in votes, 'unproved restoration')
            frozen.remove(role)
            roles[role] = d['policy']
            if role!='founder':
                need('backup-'+role in votes, 'absent backup')
                accounts[role]['policy'] = d['policy']
        if a=='renew':
            need(not frozen and len(d['backups']) == 5, 'incomplete renewal')
            for n,p in d['backups'].items():
                need('next-'+n in votes, 'incomplete new backup')
                roles['backup-'+n] = p
            coverage += 1
        if a=='authorize':
            need(d['id'] not in grants and d['payer'] in votes and d['purpose']==r['PURPOSE'][d['payer']]
                 and 'founder' in votes and 'provider' in votes, 'bad standing authorization')
            grants[d['id']] = dict(terms=d,used=0)
        if a=='earn':
            grant = grants[d['id']]
            terms = grant['terms']
            need(d['claim'] not in claims and h<=terms['until'] and all(terms[k]==d[k] for k in
                 ('amount','fee','recipient','purpose')), 'wrong service')
            need(all(c['order']['service']!=d['service'] for c in claims.values()), 'duplicate service')
            grant['used'] += d['amount']+d['fee']
            need(grant['used']<=terms['cap'], 'over limit')
            claims[d['claim']] = dict(order=d,payer=terms['payer'],status='due',earned=h)
        if a=='grant':
            delegations[d['id']] = dict(cap=d['cap'],used=0)
        if a in ('settle','discharge','owner','delegated'):
            if a in ('settle','discharge'):
                claim = claims[d['claim']]
                payer, order = claim['payer'], claim['order']
                need(claim['status']=='due' and payer in votes, 'duplicate or uncustodied settlement')
                claim.update(status='paid',paid=h)
            else:
                payer,order = 'personal',d
                need(order['ref'] not in payments, 'duplicate personal payment')
                payments[order['ref']] = dict(data=d,height=h)
                if a=='delegated':
                    delegate = delegations[d['id']]
                    delegate['used'] += d['amount']+d['fee']
                    need(delegate['used']<=delegate['cap'], 'shared budget exceeded')
            need(payer not in frozen and order['recipient']=='provider' and order['fee']==9
                 and type(order['amount']) is int and order['amount']>0, 'bad debit')
            gross = order['amount']+order['fee']
            accounts[payer]['balance'] -= gross
            accounts[payer]['nonce'] += 1
            accounts['fees']['balance'] += 9
            accounts['provider']['balance'] += order['amount']
            fees += 9
        if a=='activate':
            migration += 1
        same(state['accounts'],accounts,'account reconciliation')
        need(sum(row['balance'] for row in accounts.values())==10**18
             and all(row['balance']>=0 for row in accounts.values()), 'supply mismatch')
        same(op['claims'],claims,'claim history')
        same(op['payments'],payments,'owner payments')
        same(op['roles'],{n:roles[n] for n in x['roles']},'role restoration')
        same(op['seats'],{k:roles[k] for k in seats},'roster')
        need(set(op['frozen'])==frozen and set(op['absent'])==absent and op['coverage']==coverage
             and op['first']==first and op['retired']==retired and op['revision']==migration, 'continuity mismatch')
        need(all(op['grants'][k]['used']==v['used'] for k,v in grants.items()), 'grant accounting')
        due = sum(c['order']['amount']+c['order']['fee'] for c in claims.values() if c['status']=='due')
        events.append(dict(height=h,action=a,phase=phase,votes=sorted(votes),gross=gross,due=due))
        parent=current
    need(parent==tip and first and retired < first and migration==2 and coverage==3 and not frozen
         and all(c['status']=='paid' for c in claims.values()), 'terminal mismatch')
    counters['phase-transitions'] = len(changes)-1
    return dict(edition=EDITION,origin=origin,profile=x['profile'],height=count,tip=tip,changes=changes,
                fees=fees,earned=len(claims),renewals=coverage-1,founder=dict(founder),tallies=dict(counters),
                retired=retired,first=first,potential_holder_records=holder,
                unique_boundaries_including_personal=len(set().union(*holder.values())),events=events,held='Fixture verification only. No field evidence or authority.')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reader',type=Path)
    p.add_argument('directory',type=Path)
    p.add_argument('origin')
    p.add_argument('tip')
    p.add_argument('height',type=int)
    args = p.parse_args()
    print(json.dumps(audit(args.reader,args.directory,args.origin,args.tip,args.height),indent=2))
