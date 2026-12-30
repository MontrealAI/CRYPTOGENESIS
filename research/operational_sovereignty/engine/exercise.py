"""Generate disposable isolated TEST histories or recheck retained receipts without signing."""
import argparse
import json
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import monotonic

from cryptogenesis import codec, crypto, ledger as L, wallet
from . import model as m


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    raw = path.read_bytes()
    obj = codec.loads(raw)
    check(codec.canonical(obj) == raw, 'noncanonical input')
    return obj


def manifest(path):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==m.EDITION,'wrong edition')
    pins = codec.loads(raw)['exact_source_sha256']
    check(len(pins) == 4, 'four sources required')
    for name, pin in pins.items():
        check(Path(name).name == name and name.endswith('.md')
              and sha256((path.parent/name).read_bytes()).hexdigest() == pin, 'source mismatch')
    return sha256(raw).hexdigest()


def replay(root, edition, profile, origin, height, tip):
    envelope = read(root/'origin')
    m.opening.compare_prior(envelope, read(root/'opening-prior'))
    ledger = m.OperatingLedger(envelope, origin, edition)
    check(ledger.profile == profile, 'profile mismatch')
    for h in range(1, height+1):
        row = read(root/str(h))
        receipt = ledger.commit(row['block'])
        check(codec.canonical(row) == codec.canonical(dict(receipt=receipt, block=row['block'], state=ledger.state)),
              'receipt or state mismatch')
    check(ledger.tip == tip, 'terminal mismatch')
    return ledger


def reconcile(ledger, root, ref, order):
    """Use only after canonical replay of this same pinned archive."""
    claim = ledger.state['operating']['claims'][ref]
    check(claim['status'] == 'paid' and codec.canonical(claim['order']) == codec.canonical(order), 'wrong terms')
    receipt = read(root/str(claim['paid']))['receipt']
    check(receipt['height'] == claim['paid'], 'wrong height')
    return receipt


def select(facts, pd):
    roles = list(facts['roles'])
    blocked = set(pd['absent'] + facts.get('excluded', []) + m.reviewers.unavailable(pd))
    for group, threshold in facts['thresholds'].items():
        eligible = [x for x in sorted(m.bodies(pd)[group]) if x not in blocked]
        roles += eligible[:threshold]
    check(len(roles) == len(set(roles)), 'role overlap')
    return roles


class Trial:
    def __init__(self, root, edition, profile, opening_mode='zero', reviewer_plan=False):
        root.mkdir(mode=0o700)
        self.root, self.edition, self.profile, self.zero = root, edition, profile, monotonic()
        self.crypto, self.keys, self.events, self.failures = crypto.OpenSSLCrypto(), {}, [], []
        accounts = {n: dict(balance=v, policy=self.new(n)) for n, v in m.OPENING.items()}
        validators = {n: self.new(n) for n in m.VALIDATORS}
        x = dict(genesis=L.make_genesis(accounts, validators, profile, pq_only=True), roles={n:self.new(n) for n in m.ROLES},
                 edition=edition, profile=profile, build=m.build(), terms=m.TERMS, admission=m.opening_rule(opening_mode))
        if reviewer_plan:
            m.reviewers.enroll(self,x,reviewer_plan)
            x['admission']=m.opening_rule(opening_mode,x['reviewPlan']['threshold'])
        m.opening.prepare(self,x,opening_mode)
        self.origin = codec.digest('os-instrument', x)
        signers = select(x['admission'], dict(seats=x['opening']['record']['seats'], absent=[]))
        envelope = dict(instrument=x, signatures=self.approve(x, signers))
        m.opening.compare_prior(envelope, read(root/'opening-prior'))
        self.ledger = m.OperatingLedger(envelope, self.origin, edition, self.crypto)
        with (root/'origin').open('xb') as out:
            out.write(codec.canonical(envelope))
        self.refuse('wrong origin', lambda: m.OperatingLedger(envelope, 'bad', edition))
        self.refuse('wrong edition', lambda: m.OperatingLedger(envelope, self.origin, 'f'*64))
        self.utc = 1780000010

    @property
    def pd(self):
        return self.ledger.state['operating']

    def new(self, n, version=1):
        check(n not in self.keys, 'duplicate key request')
        self.keys[n] = wallet.new_keys(self.crypto, L.PQ_ONLY_ALGORITHMS)
        return L.make_policy(self.keys[n].values(), version=version)

    def approve(self, b, names):
        return {n:wallet.sign_message(self.crypto, self.keys[n], m.message(n, b)) for n in names}

    def item(self, action, d=None, omit=(), extra=()):
        body = self.ledger.proposal(action, d or {}, self.utc)
        signers = set(select(body['admission'], self.pd)).difference(omit).union(extra)
        return dict(body=body, signatures=self.approve(body, sorted(signers)))

    def refuse(self, label, attempt, reason=None):
        before = (self.ledger.height, self.ledger.tip, self.ledger.state)
        try:
            attempt()
        except L.LedgerError as err:
            check(before == (self.ledger.height, self.ledger.tip, self.ledger.state), 'partial change')
            check(not reason or reason in str(err), f'{label} unexpected reason {err}')
            self.failures.append(dict(height=self.ledger.height, test=label, reason=str(err)))
            return
        raise ValueError('unexpected acceptance '+label)

    def no(self, label, action, d=None, omit=(), extra=(), reason=None):
        self.refuse(label, lambda: self.ledger.prepare_block([self.item(action, d, omit, extra)]), reason)

    def restart(self):
        l = self.ledger
        self.ledger = replay(self.root, self.edition, self.profile, self.origin, l.height, l.tip)
        check(self.ledger.state == l.state, 'restart mismatch')

    def do(self, action, d=None, interrupt=False):
        item = self.item(action, d)
        block = self.ledger.prepare_block([item])
        votes = {v:wallet.sign_message(self.crypto, self.keys[v], self.ledger.finality_message(block))
                 for v in m.VALIDATORS[:3]}
        if interrupt:
            self.refuse('interrupted incomplete finality', lambda: self.ledger.commit(
                dict(body=block, certificate={n:votes[n] for n in ('v1','v2')})))
            self.restart()
        cert = dict(body=block, certificate=votes)
        receipt = self.ledger.commit(cert)
        state, height, pd = self.ledger.state, self.ledger.height, self.pd
        (self.root/str(height)).write_bytes(codec.canonical(dict(block=cert, receipt=receipt, state=state)))
        bridge=pd['claims'].get('bridge',{})
        principal,fees=bridge.get('principalDue',0),bridge.get('feeRoom',0)
        self.events.append(dict(height=height, action=action, roles=sorted(item['signatures']),
            principalDue=principal, feeRoom=fees, paidPrincipal=100-principal if bridge else 0,
            paidFees=9-fees if bridge else 0, claim=(d or {}).get('claim'), effect=(d or {}).get('effect'),
            standing=item['body']['admission']['capacity']=='prior-independent-execution',
            workflow=item['body']['admission']['workflow'], capacity=item['body']['admission']['capacity'],
            phase=m.state_phase(pd,height), first=pd['first'], retired=pd['retired'], revision=pd['revision'],
            coverage=pd['coverage'], frozen=pd['frozen'], due=sum(c['principalDue']+c['feeRoom'] for c in pd['claims'].values()
                if c['status']=='due'), balances={n:str(a['balance']) for n,a in state['accounts'].items()}))
        print(height, action, flush=True)
        return receipt

    def recover(self, name, disappear=False):
        t = monotonic()
        self.no('missing witness '+name,'freeze',dict(case=name),omit=['witness'],reason='MISSING_OR_UNEXPECTED')
        if self.pd['first'] is None:
            self.no('missing second panel '+name,'freeze',dict(case=name),omit=['confirm1'],reason='QUORUM_MISSING')
        self.do('freeze',dict(case=name))
        old = {n:self.keys.pop(n) for n in ('founder', *m.PAYERS)}
        if disappear:
            self.do('loss', dict(seats=['gov1','gov2']))
            self.no('unavailable quorum', 'authorize', terms('blocked'), reason='NO_AUTHORITY')
            self.no('no mandate revival','terminate',omit=['founder'],reason='MISSING_OR_UNEXPECTED')
            self.do('return',dict(seats=['gov1','gov2']))
        for n in ('founder', *m.PAYERS):
            replacement = self.new('incoming', self.pd['coverage']+1)
            d = dict(target=n, policy=replacement, case=name)
            if n == 'treasury':
                self.no('missing owner policy '+name,'restore',d,omit=['backup-treasury'],reason='MISSING_OR_UNEXPECTED')
            self.do('restore',d)
            self.keys[n] = self.keys.pop('incoming')
        self.no('coverage consumed '+name,'freeze',dict(case='not-renewed'),reason='CASE_REUSE')
        good, self.keys['founder'] = self.keys['founder'], old['founder']
        self.no('obsolete Founder keys '+name,'strategy',dict(direction='obsolete'),reason='signature')
        self.keys['founder'] = good
        backups = {n:self.new('next-'+n,self.pd['coverage']+1) for n in m.PAYERS}
        self.do('renew',dict(case=name,backups=backups))
        for n in m.PAYERS:
            self.keys['backup-'+n] = self.keys.pop('next-'+n)
        return round(1000*(monotonic()-t))

    def finish(self, timings):
        self.restart()
        workload = Counter(e['action'] for e in self.events if 'founder' in e['roles'] or
                           e['action']=='restore' and 'founder' not in e['frozen'] and len(e['frozen'])==5)
        workload['origin'] = 1
        routine=sum(workload[k] for k in ('earn','settle','owner','delegated'))
        check(not routine,'routine Founder prompts')
        check(self.pd['first'] and self.pd['retired'] <= self.pd['first'], 'lifecycle')
        check(not any(self.pd['queue'].values()), 'unpaid claims')
        roleActions = Counter()
        roleActions.update(read(self.root/'origin')['signatures'].keys())
        for event in self.events:
            roleActions.update(event['roles'])
        prior = read(self.root/'opening-prior')
        result = dict(roleActions=dict(roleActions),priorRoleActions=dict.fromkeys(prior['signatures'],1),
            prior=prior['prior'],origin=self.origin, tip=self.ledger.tip, height=self.ledger.height, edition=self.edition,
            profile=self.profile, build=m.build(), events=self.events, refusals=self.failures, workload=dict(workload),
            founderActionRecords=sum(workload.values()), routineFounderRecords=routine, recoveryElapsedMs=timings,
            elapsedMs=round(1000*(monotonic()-self.zero)), signatures='ML-DSA-65 + SLH-DSA-SHA2-128f',
            limit='Single-controller disposable fixture. Local timings, simulated UTC, synthetic service and identity.')
        (self.root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


def mandate(g,advance=False,until=None,ceiling=None):
    return dict(id=g['mandate'],payer=g['payer'],purpose=g['purpose'],recipient=g['recipient'],
                ceiling=ceiling or g['cap'],until=until or g['until'],advance=deepcopy(g) if advance else None)


def terms(key,payer='treasury',until=24,cap=218,split=False,independent=False,service=None):
    return dict(id=key,payer=payer,method=m.TERMS['exact' if service else 'standing'],mandate='base-'+key,
                installments=split,independence=independent,previous=None,service=service,purpose=m.PURPOSE[payer],recipient='provider',
                amount=100,fee=9,cap=109 if service else cap,until=until)


def order(grant, name):
    service = 'job-'+name
    return dict(id=grant['id'],claim=name,service=service,recipient=grant['recipient'],purpose=grant['purpose'],
                amount=grant['amount'],fee=grant['fee'], evidence=codec.digest('os-service',
                    [service,grant['purpose'],grant['recipient']]))


def check_effect(ledger,root,instruction):
    ref=instruction['effect']
    item=ledger.state['operating']['effects'][ref]
    check(codec.canonical(item['terms'])==codec.canonical(instruction),'EFFECT_DISCREPANCY')
    row=read(root/str(item['height']))
    cert=row['block']['body']
    check(row['receipt']['height']==item['height'] and row['receipt']['block_hash']==codec.digest('block',cert)
          and cert['transactions'][0]['body']['data']==instruction,'RECEIPT_DISCREPANCY')
    return row['receipt']


def pay(t,ref,action='settle'):
    return t.do(action,m.next_effect(t.pd['claims'][ref]))


def add(t,n,ready=False):
    seat='gov'+str(n)
    d=dict(seat=seat, policy=t.new('incoming'),eligible=True,linked=False,ready=ready)
    if n==1:
        t.no('linked appointment','appoint',dict(d,linked=True),reason='NOT_PURE')
    if ready:
        t.no('cannot delay qualified appointment','appoint',dict(d,ready=False),reason='READINESS_MISMATCH')
        t.no('missing readiness witness','appoint',d,omit=['witness'],reason='MISSING_OR_UNEXPECTED')
    t.do('appoint',d,interrupt=ready)
    t.keys[seat]=t.keys.pop('incoming')


def split_claim(t):
    a=terms('first',split=True)
    t.no('no initial amendment authority','ratify',dict(id='amend'),reason='PRIOR_RULE_REQUIRED')
    t.no('no self-extension','extend',reason='ACTION_OUTSIDE_PROFILE')
    t.no('no stewardship debit','steward-pay',reason='ACTION_OUTSIDE_PROFILE')
    t.no('over founding ceiling','mandate',mandate(a,ceiling=2001),reason='FOUNDING_SCOPE')
    t.do('mandate',mandate(a))
    t.no('budget alone','authorize',dict(a,method='budget'),reason='STANDING_AUTHORITY_REQUIRED')
    t.no('mandate does not issue grant','authorize',a,omit=['founder'],reason='MISSING_OR_UNEXPECTED')
    t.no('undeclared exception','authorize',dict(a,independence=True),reason='LIMITS')
    t.no('scope expansion','authorize',dict(a,cap=a['cap']+1),reason='MANDATE_SCOPE')
    t.no('personal account is not a reserve','authorize',dict(a,payer='personal'),reason='NOT_A_RESERVE')
    t.no('no custody','authorize',a,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.no('interested reviewer','authorize',a,omit=['review3'],extra=['review4'],reason='CONFLICT')
    t.do('authorize',a)
    t.no('no proof','earn',dict(order(a,'bridge'),evidence='false'),reason='UNPROVEN')
    t.do('earn',order(a,'bridge'))
    t.no('service twice','earn',dict(order(a,'bridge'),claim='other'),reason='DUPLICATE_SERVICE')
    instruction=m.next_effect(t.pd['claims']['bridge'])
    t.no('missing per-use custody','settle',instruction,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.no('unauthorized split','settle',dict(instruction,amount=20),reason='EFFECT_MISMATCH')
    t.do('settle',instruction)
    t.restart()
    # No success response was used. Re-execute from certified receipts.
    check(check_effect(t.ledger,t.root,instruction)['height']==t.ledger.height,'first effect missing')
    t.no('attempt first effect twice','settle',instruction,reason='DUPLICATE_EFFECT')
    c=t.pd['claims']['bridge']
    check((c['principalDue'],c['feeRoom'])==(60,5),'lost remainder')
    return instruction,m.next_effect(c)


def close_bridge(t,first,second,first_height=4):
    t.restart()
    check(check_effect(t.ledger,t.root,first)['height']==first_height,'earlier effect lost')
    t.no('unused founding capacity','settle',second,reason='FRESH_DISPOSITION')
    t.no('governor interest','discharge',second,omit=['gov2'],extra=['gov4'],reason='CONFLICT')
    t.no('changed recipient','discharge',dict(second,recipient='personal'),reason='EFFECT_MISMATCH')
    t.no('second costs 66','discharge',dict(second,fee=6),reason='EFFECT_MISMATCH')
    t.no('new reference cannot split again','discharge',dict(second,amount=30,effect='new'),reason='EFFECT_MISMATCH')
    t.no('fresh custody required','discharge',second,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.do('discharge',second)
    check(check_effect(t.ledger,t.root,second)['height']==t.ledger.height,'missing final payment')
    t.no('duplicate settlement','discharge',second,reason='NOT_DUE')


def lifecycle(t):
    first,second=split_claim(t)
    for i in range(1,4):
        add(t,i)
    old=t.item('settle',second)
    add(t,4,True)
    check(t.pd['first']==t.pd['retired']==t.ledger.height==8,'automatic first handoff')
    t.refuse('old founding permit',lambda:t.ledger.prepare_block([old]),'STALE_DECISION')
    t.no('second handoff','constitute',reason='ACTION_OUTSIDE_PROFILE')
    t.no('no revival','terminate',reason='ALREADY_RETIRED')
    pending=t.item('discharge',second)
    add(t,5)
    t.refuse('obsolete votes after addition',lambda:t.ledger.prepare_block([pending]),'STALE_DECISION')
    t.no('three of five insufficient','discharge',second,omit=['gov5'],reason='QUORUM_MISSING')
    timings={'after':t.recover('post',disappear=True)}
    close_bridge(t,first,second)
    a=terms('prior','security',until=80,independent=True)
    t.do('mandate',mandate(a,advance=True,until=120,ceiling=436))
    t.no('changed previous assent','reuse',dict(a,until=81),reason='NO_MATCHING_ASSENT')
    t.no('unchanged terms no vote','reuse',a,omit=['gov1'],reason='QUORUM_MISSING')
    t.no('unchanged terms no custody','reuse',a,omit=['security'],reason='MISSING_OR_UNEXPECTED')
    t.no('unchanged terms no review','reuse',a,omit=['review1'],reason='QUORUM_MISSING')
    t.do('reuse',a)
    t.no('consent consumed','reuse',a,reason='NO_MATCHING_ASSENT')
    for name in ('routine-1','routine-2'):
        t.do('earn',order(a,name))
        pay(t,name)
    b=dict(a,id='renewed',until=120,previous=a['id'])
    t.no('renewal needs fresh assent','reissue',b,omit=['founder'],reason='MISSING_OR_UNEXPECTED')
    t.no('renewal needs current custody','reissue',b,omit=['security'],reason='MISSING_OR_UNEXPECTED')
    t.no('renewal needs review','reissue',b,omit=['review2'],reason='QUORUM_MISSING')
    t.no('renewal expansion','reissue',dict(b,cap=219),reason='MANDATE_SCOPE')
    t.do('reissue',b)
    t.no('prior grant retired','earn',order(a,'reused'),reason='EXCEEDS_LIMIT')
    g=terms('specific','frontier',until=120,service='job-known')
    t.do('mandate',mandate(g))
    t.no('missing explicit advance','reuse',g,reason='NO_MATCHING_ASSENT')
    t.do('authorize',g)
    t.no('wrong exact service','earn',order(g,'unknown'),reason='UNPROVEN')
    t.do('earn',order(g,'known'))
    exact=m.next_effect(t.pd['claims']['known'])
    t.no('installments forbidden','settle',dict(exact,amount=40,fee=4),reason='EFFECT_MISMATCH')
    for name in ('independent','later'):
        t.do('earn',order(b,name))
    earlier=m.next_effect(t.pd['claims']['independent'])
    later=m.next_effect(t.pd['claims']['later'])
    t.no('priority bypass','settle',later,reason='NOT_DUE_OR_OUT_OF_ORDER')
    pending=t.item('settle',exact)
    seats=dict(seats=['gov1','gov2'])
    t.do('loss',seats)
    t.no('new vote unavailable','discharge',exact,reason='NO_AUTHORITY')
    t.no('prior grant cannot admit new work during loss','earn',order(b,'third-work'),reason='NO_AUTHORITY')
    t.no('temporary loss cannot certify permanent vacancy','loss',dict(seats=['gov1','gov2'],permanent=True))
    t.no('dependent prior order suspended','settle',exact,reason='NO_AUTHORITY')
    t.no('missing independent custody','settle',earlier,omit=['security'],reason='MISSING_OR_UNEXPECTED')
    t.no('no founding return','terminate',reason='ALREADY_RETIRED')
    offline=t.keys.pop('founder')
    t.no('reserved decision while offline','strategy',dict(direction='unavailable'),
         omit=['founder'],reason='MISSING_OR_UNEXPECTED')
    t.do('settle',earlier)
    t.no('duplicate independent settlement','settle',earlier,reason='NOT_DUE')
    t.do('owner',dict(ref='personal',amount=1,fee=9,recipient='provider'))
    t.no('return requires seats','return',seats,omit=['gov1'],reason='MISSING_OR_UNEXPECTED')
    t.do('return',seats)
    t.refuse('stale request after return',lambda:t.ledger.prepare_block([pending]),'STALE_DECISION')
    t.do('settle',exact)
    t.do('settle',later)
    t.no('spent order after return','settle',exact,reason='NOT_DUE')
    t.keys['founder']=offline
    for i,effect in enumerate(('suspend','revoke','expire','veto')):
        payer='ecosystem' if not i else 'treasury'
        g=terms(effect,payer,until=t.ledger.height+(3 if effect=='expire' else 10))
        t.do('mandate',mandate(g))
        t.do('authorize',g)
        if not i:
            t.no('duplicate service under changed grant','earn',
                 dict(order(g,'bridge'),claim='rebilled'),reason='DUPLICATE_SERVICE')
        t.do('earn',order(g,effect))
        if effect=='revoke':
            t.do('revoke',dict(id=effect))
        elif effect!='expire':
            t.do('intervene',dict(id=effect,effect=effect))
        t.no('held '+effect,'settle',m.next_effect(t.pd['claims'][effect]),reason='FRESH_DISPOSITION_REQUIRED')
        pay(t,effect,'discharge')
    t.do('grant',dict(id='AI',cap=100,until=100,recipient='provider'))
    transfer = dict(id='AI',agent='agent1',ref='A',amount=43,fee=9,recipient='provider')
    other = dict(transfer,ref='B',agent='agent2')
    concurrent = t.item('delegated',other)
    t.do('delegated',transfer)
    t.refuse('same predecessor race',lambda:t.ledger.prepare_block([concurrent]))
    t.no('second copied delegate','delegated',other,reason='EXCEEDS_LIMIT')
    t.do('withdraw',dict(id='AI'))
    t.no('revoked delegate','delegated',dict(other,amount=1),reason='REVOKED')
    procedures(t)
    t.finish(timings)


def procedures(t):
    for key,days,mask,reports in [('vetoed',15,1,[15,240]),('next',15,1,[15,240]),
                                   ('again',16,15,[15,241]),('third',17,255,[15,255])]:
        # Candidate programs are ordinary proposal data. The installed predecessor
        # does not consult these examples or pre-enumerate any successor.
        program=m.UNION+[['nand',0,1],['mask',5,mask],['nand',6,6],['nand',4,7],['nand',8,8]]
        at=t.ledger.height+4
        proposal=dict(id=key,noticeDays=days,activation=at,expires=at+1,
                      program=program,reports=reports)
        proposal['successor']=m.binding(t.pd,proposal)
        if t.pd['revision']:
            prior=[15,240] if key=='again' else [15,241]
            t.no('old coverage no longer enough '+key,'publish',dict(proposal,reports=prior),
                 reason='PREDECESSOR_COVERAGE')
            t.no('missing mirrored notice '+key,'publish',proposal,omit=['examiner'],reason='MISSING_OR_UNEXPECTED')
        t.no('cannot weaken procedure '+key,'publish',dict(proposal,program=m.UNION),reason='RULE_NOT_STRICTER')
        t.no('altered policy commitment '+key,'publish',dict(proposal,successor={}),reason='WRONG_PROCEDURE_BINDING')
        t.do('publish',proposal)
        t.no('duplicate submission '+key,'publish',proposal,reason='PROPOSAL_REUSE')
        t.do('observe')
        t.utc=(t.utc//86400+1+t.pd['noticeDays'])*86400-1
        t.no('short notice '+key,'ratify',dict(id=key),reason='FULL_UTC_NOTICE')
        t.utc+=1
        t.no('no ratifier quorum '+key,'ratify',dict(id=key),omit=['v1'],reason='QUORUM_MISSING')
        t.do('ratify',dict(id=key))
        check(t.pd['noticeDays']==days-1, 'ratification activated')
        if key=='vetoed':
            t.do('intervene',dict(id=key,effect='veto'))
            t.no('vetoed activation','activate',dict(id=key),reason='STALE_OR_VETOED')
        elif key!='third':
            t.no('missing activation approval '+key,'activate',dict(id=key),omit=['founder'],reason='MISSING_OR_UNEXPECTED')
            t.do('activate',dict(id=key))
            t.no('retired proposal '+key,'activate',dict(id=key),reason='STALE_OR_VETOED')
    check(t.pd['revision']==2 and t.pd['proposals']['third']['ratified'],'successive change proof')
    edited = t.item('strategy', dict(direction='proposal'))
    edited['signatures']['founder']['ml-dsa-65'] = 'AAAA'
    t.refuse('false signature', lambda:t.ledger.prepare_block([edited]),'signature')
    changed = t.item('strategy',dict(direction='proposed'))
    changed['body']['data']['direction'] = 'changed'
    t.refuse('material change',lambda:t.ledger.prepare_block([changed]),'STALE_DECISION')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('run','verify'))
    p.add_argument('root',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('--profile',choices=m.PROFILES,required=True)
    p.add_argument('--origin')
    p.add_argument('--tip')
    p.add_argument('--height',type=int)
    args = p.parse_args()
    edition = manifest(args.manifest)
    if args.mode == 'run':
        lifecycle(Trial(args.root,edition,args.profile))
    else:
        check(args.origin and args.tip and args.height and args.height>0,'provide independent pins')
        replay(args.root,edition,args.profile,args.origin,args.height,args.tip)
        print('Replay verified',args.height,args.tip)


if __name__ == '__main__':
    main()
