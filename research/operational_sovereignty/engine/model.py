"""One isolated TEST state machine. Uses the native ledger and dual-family wallet.
No installed network, release, admission instrument or financial authority is loaded.
"""
import re
import subprocess
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from cryptogenesis import chartered_procedure as procedure, codec, ledger as L, reserve_mandates, sov_constitution as money
from cryptogenesis.ledger import _identifier, _integer, _object

ROOT = Path(__file__).resolve().parent
PROFILES = ('constitutional-test', 'inert-comparison-test')
PURPOSE = dict(frontier='discovery', security='operations', ecosystem='builders', treasury='continuity')
PAYERS = (*PURPOSE, 'personal')
OPENING = {a: money.OPENING_ATOMS * bps // 10000 for a, (_, bps) in zip(PAYERS, money.ALLOCATION_BPS, strict=True)}
OPENING.update(provider=0, fees=0)
BODIES = {label: [label + str(i) for i in range(1, 5)] for label in ('review', 'cert', 'confirm')}
VALIDATORS = ('v1', 'v2', 'v3', 'v4')
ROLES = ('founder', 'operator', 'witness', 'identity', 'hearing', 'appeal', 'examiner', 'agent1', 'agent2',
         *('backup-' + x for x in PAYERS), *(v for body in BODIES.values() for v in body))
# Exercise parameters only. An unsupported route cannot be introduced in a transaction.
# Existing evidence virtual machine. At opening every bit must be
# covered in the union of the two reports. Each successor requires both.
UNION = [['nand',0,0],['nand',1,1],['nand',2,3]]
BOTH = [['nand',0,1],['nand',2,2]]
TERMS = dict(name='isolated-operating-test/2', openingDirection='automatic-at-final-qualified-addition',
             readiness='independent-review+operator+witness+individual-seat-acceptances',
             evidenceMachine=procedure.VM, evidenceProgram=UNION, successors=[BOTH, BOTH+[['rotate',3,1]]], units='valueless-TEST', opening=4, foundingThrough=24,
             continuityThrough=100, renewal='same-trust-anchors', standing='named-service-v1',
             purposes=PURPOSE, beneficiary='provider', fee=9, foundingBudget=2000, initialAmendments=[],
             foundingActs=['authorize', 'revoke', 'discharge'], commitment='fully-funded-first-earned',
             assumption='one-test-controller-synthetic-evidence', publication='simulated-utc',
             conflicts={'review4':'provider', 'gov4':'provider'}, baseNoticeDays=14, firstBook='limited-rekey-only-no-succession-or-steward')
SHAPES = {
    'appoint': 'seat policy linked eligible ready', 'terminate': '',
    'authorize': 'id payer method purpose recipient amount fee cap until', 'revoke': 'id',
    'intervene': 'id effect', 'earn': 'id claim service amount fee purpose recipient evidence',
    'settle': 'claim', 'discharge': 'claim', 'freeze': 'case', 'restore': 'target policy case',
    'renew': 'case backups', 'loss': 'seats', 'return': 'seats',
    'owner': 'ref recipient amount fee', 'grant': 'id cap until recipient',
    'delegated': 'id agent ref amount fee recipient', 'withdraw': 'id', 'strategy': 'direction',
    'observe': '', 'publish': 'id noticeDays activation expires program reports', 'ratify': 'id', 'activate': 'id'
}


def require(ok, why):
    if not ok:
        raise L.LedgerError(why)


def build():
    files = [Path(__file__), ROOT/'rules.js', ROOT/'decision.cjs', Path(L.__file__), Path(money.__file__),
             Path(procedure.__file__), Path(reserve_mandates.__file__), Path(codec.__file__)]
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in files}


def message(role, body):
    return b'OS/isolated-test/1\0' + codec.canonical([role, body])


def rule(**params):
    # Only nonsecret scalar facts cross the process boundary. Inputs come from
    # the candidate action and current ledger. The browser is never trusted.
    p = subprocess.run(['node', str(ROOT/'decision.cjs')], input=codec.canonical(params),
                       check=True, capture_output=True, timeout=10)
    facts = codec.loads(p.stdout)
    require(facts['code'] == 'OK', facts['code'])
    return facts


def bodies(pd):
    return {**BODIES, 'ratifiers': list(VALIDATORS), 'governors': list(pd['seats']), 'readiness': list(pd['seats'])}


def policy_digest(action, data, generation, epoch):
    return codec.digest('os-fixture-evidence-v1', [action, data, generation, epoch])


def state_phase(pd, height):
    if pd['first'] is not None:
        if 3 * (len(pd['seats']) - len(pd['absent'])) <= 2 * len(pd['seats']):
            return 'lost'
        return 'first' if height == pd['first'] else 'ordinary'
    return 'gap' if pd['retired'] or height > TERMS['foundingThrough'] else 'founding'


def roster_count(pd):
    return {name: len(v) for name, v in bodies(pd).items()}


def opening_rule():
    facts = rule(action='open', phase='founding', counts={k: len(v) for k, v in BODIES.items()})
    # Acceptance of this narrow disposable test role. No unappointed seat.
    facts['roles'] = sorted(set(ROLES + PAYERS) - set(BODIES['review']))
    return facts


def gross(data):
    return _integer(data['amount'], 1) + _integer(data['fee'])


def fetch(table, key):
    require(_identifier(key) in table, 'UNKNOWN_REFERENCE')
    return table[key]


def move(accounts, payer, data):
    require(data['recipient'] == TERMS['beneficiary'] and data['fee'] == TERMS['fee'], 'BAD_PAYMENT_SCOPE')
    total = gross(data)
    source = accounts[payer]
    require(source['balance'] >= total, 'UNFUNDED')
    source['balance'] -= total
    source['nonce'] += 1
    accounts[data['recipient']]['balance'] += data['amount']
    accounts['fees']['balance'] += data['fee']


def retire(pd, height, reason):
    if not pd['retired']:
        pd['retired'] = height
        pd['terminal'] = reason
        pd['epoch'] += 1
    for g in pd['grants'].values():
        if g['route'] == 'founding':
            g['active'] = False


def live_grant(pd, g, h):
    return (g['active'] and h <= g['terms']['until'] and g['revision'] == pd['revision']
            and (g['route'] == 'founding' and state_phase(pd, h) == 'founding'
                 or g['route'] == 'ordinary' and state_phase(pd, h) in ('ordinary', 'first')
                 and g['roster'] == pd['roster']))


def coverage(pd, payer):
    owed = sum(gross(c['order']) for c in pd['claims'].values() if c['payer'] == payer and c['status'] == 'due')
    usable = sum(g['terms']['cap'] - g['used'] for g in pd['grants'].values()
                 if g['active'] and g['terms']['payer'] == payer)
    return owed + usable


class OperatingLedger(L.Ledger):
    """Preserves native finality. Every height has one checked decision."""
    def __init__(self, envelope, origin, edition, crypto=None):
        _object(envelope, {'instrument', 'signatures'})
        x = _object(deepcopy(envelope['instrument']),
                    {'genesis', 'roles', 'edition', 'build', 'profile', 'terms', 'admission'})
        require(re.fullmatch(r'[a-f0-9]{64}', edition) and edition == x['edition']
                and origin == codec.digest('os-instrument', x)
                and x['profile'] in PROFILES and x['build'] == build()
                and codec.canonical(x['terms']) == codec.canonical(TERMS)
                and codec.canonical(x['admission']) == codec.canonical(opening_rule()), 'UNTRUSTED_INSTRUMENT')
        genesis = x['genesis']
        require(genesis == L.make_genesis(genesis['accounts'], genesis['validators'], x['profile'], pq_only=True)
                and set(genesis['validators']) == set(VALIDATORS)
                and {k: a['balance'] for k, a in genesis['accounts'].items()} == OPENING, 'BAD_ORIGIN')
        super().__init__(genesis, crypto)
        self._tip = self._chain_id = origin
        self.edition, self.profile = edition, x['profile']
        pd = self._state['operating'] = dict(
            roles=_object(x['roles'], set(ROLES)), seats={}, absent=[], used=[], first=None, retired=None, terminal=None,
            roster=0, epoch=0, grants={}, claims={}, services={}, queue={p: [] for p in PURPOSE},
            recovery=None, frozen=[], coverage=1, history=[], revision=0, noticeDays=TERMS['baseNoticeDays'],
            clock=0, program=deepcopy(UNION), proposals={}, veto=[], delegations={}, payments={}, direction='initial', foundingCharged=0)
        for pol in [*pd['roles'].values(), *genesis['validators'].values(),
                    *(a['policy'] for a in genesis['accounts'].values())]:
            self._fresh(pd, pol, 1)
        self._check(self._state, x, envelope['signatures'], x['admission'])

    def _fresh(self, pd, policy, version):
        self._policy(policy, [], version, admitted=L.PQ_ONLY_ALGORITHMS)
        for key in policy['keys'].values():
            h = sha256(key.encode('ascii')).hexdigest()
            require(h not in pd['used'], 'COMMON_OR_RETIRED_KEY')
            pd['used'].append(h)
        pd['used'].sort()

    def _check(self, state, body, signatures, facts, incoming=None):
        pd = state['operating']
        signers, required = set(_object(signatures)), set(facts['roles'])
        permitted = required.copy()
        for name, number in facts['thresholds'].items():
            electorate = set(bodies(pd)[name])
            require(len(signers & electorate) >= number, 'QUORUM_MISSING_'+name)
            permitted.update(electorate)
        require(required <= signers <= permitted, 'MISSING_OR_UNEXPECTED_CAPACITY')
        inactive = [] if body.get('action') == 'return' else pd['absent']
        require(signers.isdisjoint(pd['frozen'] + inactive), 'INELIGIBLE_SIGNER')
        if body.get('action') in ('authorize','revoke','settle','discharge'):
            require(signers.isdisjoint(TERMS['conflicts']), 'CONFLICT_OF_INTEREST')
        policies = {name: record['policy'] for name, record in state['accounts'].items()}
        policies.update(pd['roles'])
        policies.update(pd['seats'])
        policies.update(state['validators'])
        if body.get('action') == 'renew':
            policies.update({'next-'+k: v for k, v in body['data']['backups'].items()})
        if incoming:
            policies['incoming'] = incoming
        for signer in signers:
            self._authorize(policies[signer], signatures[signer], message(signer, body), [], all_keys=True)

    def proposal(self, action, data, utc):
        require(_identifier(action) in SHAPES, 'ACTION_OUTSIDE_PROFILE')
        _object(data, set(SHAPES[action].split()))
        pd, h = self._state['operating'], self.height+1
        _integer(utc, pd['clock'])
        phase = state_phase(pd, h)
        payer = data.get('payer')
        if action == 'revoke':
            payer = fetch(pd['grants'], data['id'])['terms']['payer']
        if action in ('settle', 'discharge'):
            payer = fetch(pd['claims'], data['claim'])['payer']
        if payer is not None:
            require(_identifier(payer) in PURPOSE, 'NOT_A_RESERVE')
        amounts = None
        if action in ('earn', 'delegated'):
            grant = fetch(pd['grants'] if action == 'earn' else pd['delegations'], data['id'])
            gross(data)
            amounts = dict(amount=str(data['amount']), fee=str(data['fee']), used=str(grant['used']),
                           limit=str(grant['terms']['cap']))
        agent = data.get('agent')
        if action == 'delegated':
            require(agent in ('agent1', 'agent2'), 'UNKNOWN_AGENT')
        facts = rule(action=action, phase=phase, counts=roster_count(pd), payer=payer, target=data.get('target'),
                     agent=agent, amounts=amounts, mirrored=pd['revision']>0,
                     opens=pd['first'] is None and len(pd['seats'])+1==TERMS['opening'])
        if action in ('authorize','revoke','settle','discharge'):
            facts['excluded'] = sorted(TERMS['conflicts'])
        if action == 'renew':
            facts['roles'] += ['backup-' + n for n in PAYERS] + ['next-' + n for n in PAYERS] + list(PAYERS)
        if action == 'return':
            facts['roles'] += pd['absent']
        return dict(kind='isolated-operating', origin=self.chain_id, network=self.profile, edition=self.edition,
                    revision=pd['revision'], parent=self.tip, height=h, through=h, utc=utc, action=action,
                    phase=phase, epoch=pd['epoch'], roster=pd['roster'], admission=facts, data=deepcopy(data),
                    evidence=policy_digest(action, data, pd['coverage'], pd['epoch']))

    def _execute(self, transactions, height, **kwargs):
        require(type(transactions) is list and len(transactions) == 1, 'ONE_ACTION_PER_BLOCK')
        return super()._execute(transactions, height, **kwargs)

    def commit(self, block):
        # Require the full authorization check again at the certified boundary.
        self._proposal_execution = None
        return super().commit(block)

    def _apply(self, state, item, height):
        _object(item, {'body', 'signatures'})
        b = _object(item['body'])
        a, d = _identifier(b.get('action')), _object(b.get('data'))
        require(codec.canonical(b) == codec.canonical(self.proposal(a, d, b.get('utc'))), 'STALE_DECISION')
        pd, accounts, phase = state['operating'], state['accounts'], b['phase']
        pd['clock'] = b['utc']
        if phase == 'gap' and not pd['retired']:
            retire(pd, height, 'expired')
        for g in pd['grants'].values():
            if not live_grant(pd, g, height):
                g['active'] = False
        if phase == 'founding' and b['admission']['capacity'] == 'Founder+founding':
            require(a in TERMS['foundingActs'], 'SCOPE_NOT_ADMITTED')
        if a == 'appoint':
            require(re.fullmatch('gov[1-9][0-9]*', _identifier(d['seat'])) and d['seat'] not in pd['seats']
                    and d['eligible'] is True and d['linked'] is False, 'NOT_PURE_ADDITION')
            opens = pd['first'] is None and len(pd['seats'])+1 == TERMS['opening']
            require(d['ready'] is opens and (not opens or not pd['recovery']), 'READINESS_MISMATCH')
            self._fresh(pd, d['policy'], 1)
        elif a == 'restore':
            target = _identifier(d['target'])
            require(target in pd['frozen'] and d['case'] == pd['recovery'], 'NO_ACTIVE_CASE')
            policy = pd['roles']['founder'] if target == 'founder' else accounts[target]['policy']
            self._fresh(pd, d['policy'], policy['version']+1)
        elif a == 'renew':
            for n, policy in _object(d['backups'], set(PAYERS)).items():
                self._fresh(pd, policy, pd['roles']['backup-'+n]['version']+1)
        self._check(state, b, item['signatures'], b['admission'], d.get('policy'))
        if a == 'strategy':
            pd['direction'] = _identifier(d['direction'])
        elif a == 'appoint':
            pd['seats'][d['seat']] = deepcopy(d['policy'])
            pd['roster'] += 1
            if d['ready']:
                # The precommitted, independently attested condition and the
                # admission of the final needed seat are one certified effect.
                retire(pd, height, 'constituted')
                pd['first'] = height
                pd['epoch'] += 1
        elif a == 'terminate':
            require(phase == 'founding', 'ALREADY_RETIRED')
            retire(pd, height, 'terminated')
        elif a in ('loss', 'return'):
            # Temporary unavailability and return of the original seats. Never
            # permanent vacancy adjudication or admission of new Governors.
            seats = d['seats']
            require(pd['first'] and type(seats) is list and seats and all(type(x) is str for x in seats)
                    and seats == sorted(set(seats)) and set(seats) <= set(pd['seats']), 'BAD_ROSTER')
            if a == 'loss':
                require(not pd['absent'], 'ALREADY_UNAVAILABLE')
                pd['absent'] = deepcopy(seats)
            else:
                require(pd['absent'] == seats, 'WRONG_ORIGINAL_SEATS')
                for n in seats:
                    require(n in item['signatures'], 'MISSING_RETURN_PROOF')
                pd['absent'] = []
            pd['epoch'] += 1
        elif a in ('freeze', 'restore', 'renew'):
            require(pd['first'] or height <= TERMS['continuityThrough'], 'COVERAGE_EXPIRED')
            if a == 'freeze':
                case = _identifier(d['case'])
                require(not pd['recovery'] and case not in pd['history'], 'CASE_REUSE_OR_UNRENEWED')
                pd['recovery'] = case
                pd['frozen'] = ['founder', *PAYERS]
                for g in list(pd['grants'].values()) + list(pd['delegations'].values()):
                    g['active'] = False
            elif a == 'restore':
                if target == 'founder':
                    pd['roles']['founder'] = deepcopy(d['policy'])
                else:
                    accounts[target]['policy'] = deepcopy(d['policy'])
                pd['frozen'].remove(target)
            else:
                require(not pd['frozen'] and pd['recovery'] and d['case'] == pd['recovery'], 'NOT_READY_TO_RENEW')
                for n in PAYERS:
                    pd['roles']['backup-'+n] = deepcopy(d['backups'][n])
                pd['history'].append(pd['recovery'])
                pd['recovery'] = None
                pd['coverage'] += 1
            pd['epoch'] += 1
        elif a == 'authorize':
            key, payer = _identifier(d['id']), d['payer']
            require(key not in pd['grants'] and key not in pd['proposals'] and d['method'] == TERMS['standing']
                    and d['purpose'] == PURPOSE[payer] and d['recipient'] == TERMS['beneficiary']
                    and d['fee'] == TERMS['fee'], 'STANDING_AUTHORITY_REQUIRED')
            _integer(d['until'], height+1)
            _integer(d['cap'], gross(d), accounts[payer]['balance'])
            if phase == 'founding':
                require(d['until'] <= TERMS['foundingThrough'] and
                        pd['foundingCharged'] + d['cap'] <= TERMS['foundingBudget'], 'FOUNDING_SCOPE')
                pd['foundingCharged'] += d['cap']
            pd['grants'][key] = dict(terms=deepcopy(d), used=0, active=True, fromHeight=height+1,
                                     route='founding' if phase == 'founding' else 'ordinary',
                                     revision=pd['revision'], roster=pd['roster'], custody=accounts[payer]['policy']['version'], approval=codec.digest('os-approval', b))
        elif a in ('intervene', 'revoke'):
            key = _identifier(d['id'])
            if a == 'intervene':
                require(d['effect'] in ('veto','suspend'), 'UNKNOWN_INTERVENTION')
            if key in pd['grants']:
                pd['grants'][key]['active'] = False
            else:
                require(d.get('effect') == 'veto' and key in pd['proposals'], 'UNKNOWN_REFERENCE')
            if d.get('effect') == 'veto':
                require(key not in pd['veto'], 'ALREADY_VETOED')
                pd['veto'].append(key)
        elif a == 'earn':
            key, ref, service = (_identifier(d[k]) for k in ('id', 'claim', 'service'))
            g = fetch(pd['grants'], key)
            t = g['terms']
            require(live_grant(pd, g, height) and t['payer'] not in pd['frozen'], 'STANDING_INACTIVE')
            require(ref not in pd['claims'] and service not in pd['services'], 'DUPLICATE_SERVICE')
            require(all(t[k] == d[k] for k in ('recipient','purpose','amount','fee'))
                    and d['evidence'] == codec.digest('os-service', [service, t['purpose'], t['recipient']]),
                    'UNPROVEN_SERVICE')
            # Independent native spending predicate, gross including fee.
            shadow = dict(id=key, revoked=False, spent_atoms=g['used'], terms=dict(
                recipients=[t['recipient']], from_height=g['fromHeight'], through_height=t['until'],
                total_atoms=t['cap'], per_payment_atoms=gross(t)))
            reserve_mandates.charge(shadow, dict(kind='transfer', payload={
                'to': d['recipient'], 'amount': d['amount'], 'fee': d['fee'], reserve_mandates.PAYMENT_FIELD: key}), height)
            g['used'] = shadow['spent_atoms']
            pd['services'][service] = ref
            pd['claims'][ref] = dict(order=deepcopy(d), payer=t['payer'], status='due', earned=height)
            pd['queue'][t['payer']].append(ref)
        elif a in ('settle', 'discharge'):
            ref = d['claim']
            c = fetch(pd['claims'], ref)
            order, payer = c['order'], c['payer']
            require(c['status'] == 'due' and pd['queue'][payer][0] == ref, 'NOT_DUE_OR_OUT_OF_ORDER')
            if a == 'settle':
                require(live_grant(pd, pd['grants'][order['id']], height), 'FRESH_DISPOSITION_REQUIRED')
            grant = pd['grants'][order['id']]
            terms = grant['terms']
            require((a == 'discharge' or grant['custody'] == accounts[payer]['policy']['version'])
                    and all(terms[k] == order[k] for k in ('recipient', 'purpose', 'amount', 'fee'))
                    and pd['services'][order['service']] == ref and grant['used'] <= terms['cap']
                    and order['evidence'] == codec.digest('os-service', [order['service'], terms['purpose'], terms['recipient']]),
                    'ENTITLEMENT_MISMATCH')
            # A fresh discharge carries exact institutional, custody and review
            # signatures. It cannot reopen the cancelled discretionary mandate.
            move(accounts, payer, order)
            c.update(status='paid', paid=height)
            pd['queue'][payer].pop(0)
        elif a == 'grant':
            key = _identifier(d['id'])
            require(key not in pd['delegations'] and d['recipient'] == TERMS['beneficiary'], 'BAD_GRANT')
            _integer(d['cap'], 1)
            _integer(d['until'], height+1)
            pd['delegations'][key] = dict(terms=deepcopy(d), used=0, active=True)
        elif a == 'withdraw':
            fetch(pd['delegations'], d['id'])['active'] = False
        elif a in ('owner', 'delegated'):
            ref = _identifier(d['ref'])
            require(ref not in pd['payments'] and 'personal' not in pd['frozen'], 'DUPLICATE_OR_FROZEN')
            if a == 'delegated':
                g = fetch(pd['delegations'], d['id'])
                require(g['active'] and height <= g['terms']['until'] and d['recipient'] == g['terms']['recipient'],
                        'DELEGATION_EXPIRED_OR_REVOKED')
                g['used'] += gross(d)
            move(accounts, 'personal', d)
            pd['payments'][ref] = dict(data=deepcopy(d), height=height)
        elif a in ('publish','ratify','activate'):
            self._evolve(pd, b, height)
        else:
            require(a == 'observe', 'ACTION_OUTSIDE_PROFILE')
        for g in pd['grants'].values():
            if not live_grant(pd, g, height):
                g['active'] = False
        for payer in PURPOSE:
            require(coverage(pd, payer) <= accounts[payer]['balance'], 'OVERCOMMITTED')
        held = sum(g['terms']['cap'] - g['used'] for g in pd['delegations'].values()
                   if g['active'] and g['terms']['until'] >= height)
        require(held <= accounts['personal']['balance'], 'OVERCOMMITTED')

    def _evolve(self, pd, b, h):
        # The precommitted predecessor restricts this experiment to two
        # monotone revisions of coverage review and notice delivery.
        a, d, now = b['action'], b['data'], b['utc']
        key = _identifier(d['id'])
        if a == 'publish':
            require(key not in pd['proposals'] and key not in pd['grants'], 'PROPOSAL_REUSE')
            require(pd['revision'] < len(TERMS['successors']) and
                    codec.canonical(d['program']) == codec.canonical(TERMS['successors'][pd['revision']]),
                    'UNSUPPORTED_EVIDENCE_PROCEDURE')
            require(procedure.accepts(pd['program'], d['reports']), 'PREDECESSOR_COVERAGE')
            require(procedure.accepts(d['program'],[255,255]) and not procedure.accepts(d['program'],[255,1]),
                    'BAD_COVERAGE_VECTOR')
            _integer(d['noticeDays'], pd['noticeDays']+1)
            _integer(d['activation'], h+2)
            _integer(d['expires'], d['activation'])
            pd['proposals'][key] = dict(terms=deepcopy(d), revision=pd['revision'], published=now, ratified=None)
            return
        p = fetch(pd['proposals'], key)
        require(p['revision'] == pd['revision'] and h <= p['terms']['expires'] and key not in pd['veto'],
                'STALE_OR_VETOED')
        require(procedure.accepts(pd['program'],p['terms']['reports']), 'PREDECESSOR_COVERAGE')
        if a == 'ratify':
            require(now >= (p['published']//86400+1+pd['noticeDays'])*86400, 'FULL_UTC_NOTICE')
            require(h < p['terms']['activation'] and not p['ratified'], 'BAD_RATIFICATION_BOUNDARY')
            p['ratified'] = [pd['epoch'], pd['roster']]
        else:
            require(h == p['terms']['activation'] and p['ratified'] == [pd['epoch'], pd['roster']],
                    'ACTIVATION_NOT_READY')
            pd['program'] = deepcopy(p['terms']['program'])
            pd['noticeDays'] = p['terms']['noticeDays']
            pd['revision'] += 1
            pd['epoch'] += 1
