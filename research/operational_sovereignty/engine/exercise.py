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
    pins = codec.loads(raw)['exact_source_sha256']
    check(len(pins) == 4, 'four sources required')
    for name, pin in pins.items():
        check(Path(name).name == name and name.endswith('.md')
              and sha256((path.parent/name).read_bytes()).hexdigest() == pin, 'source mismatch')
    return sha256(raw).hexdigest()


def replay(root, edition, profile, origin, height, tip):
    ledger = m.OperatingLedger(read(root/'origin'), origin, edition)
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
    blocked = set(pd['absent'] + facts.get('excluded', []))
    for group, threshold in facts['thresholds'].items():
        eligible = [x for x in sorted(m.bodies(pd)[group]) if x not in blocked]
        roles += eligible[:threshold]
    check(len(roles) == len(set(roles)), 'role overlap')
    return roles


class Trial:
    def __init__(self, root, edition, profile):
        root.mkdir(mode=0o700)
        self.root, self.edition, self.profile, self.zero = root, edition, profile, monotonic()
        self.crypto, self.keys, self.events, self.failures = crypto.OpenSSLCrypto(), {}, [], []
        accounts = {n: dict(balance=v, policy=self.new(n)) for n, v in m.OPENING.items()}
        validators = {n: self.new(n) for n in m.VALIDATORS}
        x = dict(genesis=L.make_genesis(accounts, validators, profile, pq_only=True), roles={n:self.new(n) for n in m.ROLES},
                 edition=edition, profile=profile, build=m.build(), terms=m.TERMS, admission=m.opening_rule())
        self.origin = codec.digest('os-instrument', x)
        signers = select(x['admission'], dict(seats={}, absent=[]))
        envelope = dict(instrument=x, signatures=self.approve(x, signers))
        (root/'origin').write_bytes(codec.canonical(envelope))
        self.ledger = m.OperatingLedger(envelope, self.origin, edition, self.crypto)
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
        self.events.append(dict(height=height, action=action, roles=sorted(item['signatures']),
            workflow=item['body']['admission']['workflow'], capacity=item['body']['admission']['capacity'],
            phase=m.state_phase(pd,height), first=pd['first'], retired=pd['retired'], revision=pd['revision'],
            coverage=pd['coverage'], frozen=pd['frozen'], due=sum(m.gross(c['order']) for c in pd['claims'].values()
                if c['status']=='due'), balances={n:str(a['balance']) for n,a in state['accounts'].items()}))
        print(height, action, flush=True)
        return receipt

    def recover(self, name, disappear=False):
        t = monotonic()
        self.no('missing witness '+name,'freeze',dict(case=name),omit=['witness'],reason='MISSING_OR_UNEXPECTED')
        if not self.pd['first']:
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
        check(not workload['earn'] and not workload['settle'], 'routine Founder prompts')
        check(self.pd['first'] and self.pd['retired'] < self.pd['first'] and self.pd['revision']==2, 'lifecycle')
        check(not any(self.pd['queue'].values()), 'unpaid claims')
        result = dict(origin=self.origin, tip=self.ledger.tip, height=self.ledger.height, edition=self.edition,
            profile=self.profile, build=m.build(), events=self.events, refusals=self.failures, workload=dict(workload),
            founderActionRecords=sum(workload.values()), routineFounderRecords=0, recoveryElapsedMs=timings,
            elapsedMs=round(1000*(monotonic()-self.zero)), signatures='ML-DSA-65 + SLH-DSA-SHA2-128f',
            limit='Single-controller disposable fixture. Local timings, simulated UTC, synthetic service and identity.')
        (self.root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')


def terms(key,payer='treasury',until=24,cap=218):
    return dict(id=key,payer=payer,method='named-service-v1',purpose=m.PURPOSE[payer],recipient='provider',
                amount=100,fee=9,cap=cap,until=until)


def order(grant, name):
    service = 'job-'+name
    return dict(id=grant['id'],claim=name,service=service,recipient=grant['recipient'],purpose=grant['purpose'],
                amount=grant['amount'],fee=grant['fee'], evidence=codec.digest('os-service',
                    [service,grant['purpose'],grant['recipient']]))


def lifecycle(t):
    a = terms('first')
    t.no('budget alone','authorize',dict(a,method='budget'),reason='STANDING_AUTHORITY_REQUIRED')
    t.no('personal account is not a reserve','authorize',dict(a,payer='personal'),reason='NOT_A_RESERVE')
    t.no('no custody','authorize',a,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.no('interested reviewer','authorize',a,omit=['review3'],extra=['review4'],reason='CONFLICT')
    t.no('no initial amendment authority','ratify',dict(id='amend'),reason='PRIOR_RULE_REQUIRED')
    t.no('no self-extension','extend',reason='ACTION_OUTSIDE_PROFILE')
    t.no('no stewardship debit','steward-pay',reason='ACTION_OUTSIDE_PROFILE')
    t.do('authorize', a)
    t.do('earn', order(a,'first'))
    t.no('service twice','earn',dict(order(a,'first'),claim='other'),reason='DUPLICATE_SERVICE')
    t.no('missing per-use custody','settle',dict(claim='first'),omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.do('settle',dict(claim='first'))
    t.no('one atom over','earn',dict(order(a,'bad'),amount=101),reason='EXCEEDS_LIMIT')
    t.do('earn',order(a,'owed'))
    old = t.item('settle',dict(claim='owed'))
    t.do('intervene',dict(id='first',effect='veto'))
    t.no('preserved debt after veto','settle',dict(claim='owed'),reason='FRESH_DISPOSITION_REQUIRED')
    t.do('terminate')
    t.no('expired institutional debit','discharge',dict(claim='owed'),reason='NO_AUTHORITY')
    timings = {'before':t.recover('pre')}
    t.no('no new spending after repair','authorize',a,reason='NO_AUTHORITY')
    for i in range(1,5):
        d = dict(seat='gov'+str(i), policy=t.new('incoming'), eligible=True, linked=False, ready=i==4)
        if i == 1:
            t.no('linked appointment','appoint',dict(d,linked=True),reason='NOT_PURE')
        if i == 4:
            t.no('cannot delay qualified appointment','appoint',dict(d,ready=False),reason='READINESS_MISMATCH')
            t.no('missing readiness witness','appoint',d,omit=['witness'],reason='MISSING_OR_UNEXPECTED')
        t.do('appoint',d,interrupt=(i==4))
        t.keys[d['seat']] = t.keys.pop('incoming')
    check(t.pd['first']==t.ledger.height, 'automatic first handoff')
    t.restart()
    t.refuse('old founding permit', lambda: t.ledger.prepare_block([old]), 'STALE_DECISION')
    t.no('second handoff','constitute',reason='ACTION_OUTSIDE_PROFILE')
    t.no('no revival','terminate',reason='ALREADY_RETIRED')
    t.no('conflicting Governor','discharge',dict(claim='owed'),omit=['gov2'],extra=['gov4'],reason='CONFLICT')
    pending = t.item('discharge',dict(claim='owed'))
    t.do('appoint',dict(seat='gov5',policy=t.new('incoming'),eligible=True,linked=False,ready=False))
    t.keys['gov5'] = t.keys.pop('incoming')
    t.refuse('obsolete votes after addition',lambda: t.ledger.prepare_block([pending]),'STALE_DECISION')
    t.no('three of five insufficient','discharge',dict(claim='owed'),omit=['gov5'],reason='QUORUM_MISSING')
    timings['after'] = t.recover('post',disappear=True)
    check(t.pd['claims']['owed']['status']=='due' and 'first' in t.pd['veto'], 'lost claim or veto')
    paid = t.do('discharge',dict(claim='owed'))
    t.restart()
    check(reconcile(t.ledger,t.root,'owed',order(a,'owed')) == paid, 'lost response')
    t.no('duplicate settlement','discharge',dict(claim='owed'),reason='NOT_DUE')
    t.do('owner',dict(ref='personal',amount=1,fee=9,recipient='provider'))
    for payer in m.PURPOSE:
        grant = terms('routine-'+payer,payer,until=100)
        t.do('authorize',grant)
        offline = t.keys.pop('founder')
        t.no('reserved decision while offline '+payer,'strategy',dict(direction='unavailable'),
             omit=['founder'],reason='MISSING_OR_UNEXPECTED')
        t.do('earn',order(grant,payer))
        t.do('settle',dict(claim=payer))
        t.keys['founder'] = offline
    for effect in ('suspend','revoke','expire'):
        g = terms(effect,until=t.ledger.height+(2 if effect=='expire' else 10))
        t.do('authorize',g)
        t.do('earn',order(g,effect))
        if effect=='revoke':
            t.do('revoke',dict(id=effect))
        elif effect=='suspend':
            t.do('intervene',dict(id=effect,effect=effect))
        t.no('held '+effect,'settle',dict(claim=effect),reason='FRESH_DISPOSITION_REQUIRED')
        t.do('discharge',dict(claim=effect))
    t.do('grant',dict(id='AI',cap=100,until=100,recipient='provider'))
    transfer = dict(id='AI',agent='agent1',ref='A',amount=43,fee=9,recipient='provider')
    other = dict(transfer,ref='B',agent='agent2')
    concurrent = t.item('delegated',other)
    t.do('delegated',transfer)
    t.refuse('same predecessor race',lambda:t.ledger.prepare_block([concurrent]))
    t.no('second copied delegate','delegated',other,reason='EXCEEDS_LIMIT')
    t.do('withdraw',dict(id='AI'))
    t.no('revoked delegate','delegated',dict(other,amount=1),reason='REVOKED')
    for key,days in (('vetoed',15),('next',15),('again',16)):
        vetoed = key=='vetoed'
        at = t.ledger.height+(4 if vetoed else 3)
        proposal = dict(id=key,noticeDays=days,activation=at,expires=at+1,
                        program=m.TERMS['successors'][t.pd['revision']],
                        reports=[255,255] if t.pd['revision'] else [15,240])
        if t.pd['revision']:
            t.no('old coverage no longer enough','publish',dict(proposal,reports=[15,240]),
                 reason='PREDECESSOR_COVERAGE')
            t.no('missing mirrored notice','publish',proposal,omit=['examiner'],reason='MISSING_OR_UNEXPECTED')
        t.no('cannot substitute unchecked program '+key,'publish',dict(proposal,program=m.UNION),
             reason='UNSUPPORTED_EVIDENCE_PROCEDURE')
        t.do('publish',proposal)
        t.utc = (t.utc//86400+1+t.pd['noticeDays'])*86400-1
        t.no('short notice '+key,'ratify',dict(id=key),reason='FULL_UTC_NOTICE')
        t.utc += 1
        t.do('ratify',dict(id=key))
        check(t.pd['noticeDays']==days-1, 'ratification activated')
        if vetoed:
            t.do('intervene',dict(id=key,effect='veto'))
            t.no('vetoed activation','activate',dict(id=key),reason='STALE_OR_VETOED')
        else:
            t.do('activate',dict(id=key))
    edited = t.item('strategy', dict(direction='proposal'))
    edited['signatures']['founder']['ml-dsa-65'] = 'AAAA'
    t.refuse('false signature', lambda:t.ledger.prepare_block([edited]),'signature')
    changed = t.item('strategy',dict(direction='proposed'))
    changed['body']['data']['direction'] = 'changed'
    t.refuse('material change',lambda:t.ledger.prepare_block([changed]),'STALE_DECISION')
    t.finish(timings)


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
