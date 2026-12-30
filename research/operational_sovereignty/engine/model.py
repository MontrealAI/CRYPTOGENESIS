"""One isolated TEST state machine. Uses the native ledger and dual-family wallet.
No installed network, release, admission instrument or financial authority is loaded.
"""
import re
from . import opening, reviewers
from functools import lru_cache
import subprocess
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from cryptogenesis import chartered_procedure as procedure, codec, ledger as L, reserve_mandates, sov_constitution as money
from cryptogenesis.ledger import _identifier, _integer, _object

EDITION = 'ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843'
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
# covered in the union of the two reports. Proposals supply new programs, without a list of allowed successors.
UNION = [['nand',0,0],['nand',1,1],['nand',2,3]]
GRANT = 'id payer method purpose recipient amount fee cap until mandate installments independence previous service'
DRAW = 'claim effect recipient amount fee'
INSTITUTIONAL = ('mandate','authorize','reissue','reuse','revoke','discharge')
TERMS = dict(name='isolated-operating-test/7', openingDirection='automatic-at-final-qualified-addition',
             readiness='independent-review+operator+witness+individual-seat-acceptances',
             evidenceMachine=procedure.VM, evidenceProgram=UNION, procedureRule='strict-subset-of-predecessor-v1', units='valueless-TEST', opening=4, foundingThrough=24,
             continuityThrough=100, renewal='same-trust-anchors', standing='named-service-v2', exact='exact-order-v1',
             survivesTemporaryLoss='previously-earned-only-unchanged-roster-and-custody',
             serviceVerification='operator-provider-examiner', priority='certified-order-per-payer',
             split=[[40,4],[60,5]], challenge='individual-effect-hold',
             distributionReview=dict(subject='provider', jurisdiction='specific-scheduled-unpaid-installment-only',
                 hold='review-and-governors-or-initial-cert-and-confirm', emergency=False,
                 petition='protected-record-commitment', intake='witness',
                 hearing=['hearing'], appeal=['appeal'], threshold='one-of-one-per-distinct-panel',
                 interim='sustain-until-certified-lift', appealEffect='no-automatic-stay-or-release',
                 resolution='recheck-current-payment-authority', days=[7,30], time='simulated-UTC-calendar-days',
                 escalation='local-referral-only', notices='test-inbox-receipt-v1',
                 dispute='specific-grounds-one-effect', verifier='operator', reconciliation='examiner',
                 disputedFields=['amount','authority','entitlement','priority']),
             purposes=PURPOSE, beneficiary='provider', fee=9, foundingBudget=2000, initialAmendments=[],
             foundingActs=['mandate','authorize','reissue','revoke','discharge'], commitment='fully-funded-first-earned',
             assumption='one-test-controller-synthetic-evidence', publication='simulated-utc',
             conflicts={'review4':'provider', 'gov4':'provider'}, baseNoticeDays=14, firstBook='limited-rekey-only-no-succession-or-steward')
SHAPES = {**reviewers.ACTIONS,
    'casecontest': 'case claim effect reservation received evidence material prior',
    'casewithhold': 'case evidence', 'caseconsent': 'case evidence',
    'casereconcile': 'case evidence original outcomeHeight outcomeHash',
    'casenotice': 'case evidence',
    'casefile': 'case claim effect reservation received evidence',
    'caseassign': 'case evidence', 'casestatus': 'case evidence', 'casehold': 'case evidence',
    'casehearing': 'case result evidence', 'caseappeal': 'case result evidence',
    'appoint': 'seat policy linked eligible ready', 'terminate': '',
    'mandate': 'id payer purpose recipient ceiling until advance',
    'authorize': GRANT, 'reissue': GRANT, 'reuse': GRANT, 'revoke': 'id',
    'intervene': 'id effect', 'earn': 'id claim service amount fee purpose recipient evidence',
    'settle': DRAW, 'discharge': DRAW, 'freeze': 'case', 'restore': 'target policy case',
    'renew': 'case backups', 'loss': 'seats', 'return': 'seats',
    'governorvacancies':'losses evidence',
    'owner': 'ref recipient amount fee', 'grant': 'id cap until recipient',
    'delegated': 'id agent ref amount fee recipient', 'withdraw': 'id', 'strategy': 'direction',
    'observe': '', 'publish': 'id noticeDays activation expires program reports successor', 'ratify': 'id', 'activate': 'id'
}


def require(ok, why):
    if not ok:
        raise L.LedgerError(why)


def build():
    files = [Path(__file__), ROOT/'rules.js', ROOT/'decision.cjs', ROOT/'opening.py', ROOT/'reviewers.py', Path(L.__file__), Path(money.__file__),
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
    return {**BODIES, **reviewers.electorates(pd), 'ratifiers': list(VALIDATORS), 'governors': list(pd['seats']), 'readiness': list(pd['seats'])}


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


def opening_rule(mode='zero',threshold=3):
    facts=opening.admission(rule, ROLES, PAYERS, BODIES, VALIDATORS, mode)
    require(type(threshold) is int and threshold in (3,4),'WRONG_BINDING_THRESHOLD')
    facts['thresholds']['review']=threshold
    return facts


def gross(data):
    return _integer(data['amount'], 1) + _integer(data['fee'])


def fetch(table, key):
    require(_identifier(key) in table, 'UNKNOWN_REFERENCE')
    return table[key]


def move(accounts, payer, data):
    require(data['recipient'] == TERMS['beneficiary'] and data['fee'] <= TERMS['fee'], 'BAD_PAYMENT_SCOPE')
    total = gross(data)
    source = accounts[payer]
    require(source['balance'] >= total, 'UNFUNDED')
    source['balance'] -= total
    source['nonce'] += 1
    accounts[data['recipient']]['balance'] += data['amount']
    accounts['fees']['balance'] += data['fee']


def retire(pd, height, reason):
    if pd['retired'] is None:
        pd['retired'] = height
        pd['terminal'] = reason
        pd['epoch'] += 1
    for g in pd['grants'].values():
        if g['route'] == 'founding':
            g['active'] = False


def retained(pd, g, h):
    return (g['active'] and h <= g['terms']['until'] and g['revision'] == pd['revision']
            and (g['route'] == 'founding' and state_phase(pd, h) == 'founding'
                 or g['route'] == 'ordinary' and state_phase(pd, h) in ('ordinary', 'first', 'lost')
                 and g['roster'] == pd['roster']))


def live_grant(pd, g, h):
    return retained(pd, g, h) and (state_phase(pd,h) != 'lost' or g['terms']['independence'])


def effect_held(pd, effect):
    return any(x['held'] and x['terms']['effect']==effect for x in pd['distributionCases'].values())


def restrictions(pd, effect):
    """Only case facts from the certified predecessor enter the decision rule."""
    return [dict(held=x['held'], withheld=x['withheld'], material=x['material'], prior=x['prior'])
            for x in pd['distributionCases'].values() if x['terms']['effect']==effect]


def notice_for(origin, pd, key):
    """A minimum synthetic notice for the two affected TEST accounts."""
    x=pd['distributionCases'][key]
    t=x['terms']
    return dict(schema='test-inbox/1', origin=origin, case=key, effect=t['effect'],
                recipient=t['recipient'], payer=pd['claims'][t['claim']]['payer'],
                received=x['received'], assignmentDue=x['assignmentDue'], reasonsDue=x['reasonsDue'],
                article=10, route='protected-review-and-appeal', held=x['held'],
                material=x['material'][:], prior=x['prior'], withheld=x['withheld'],
                permission=False)


def notice_id(payload):
    return sha256(codec.canonical(payload)).hexdigest()


def distribution_alerts(pd):
    """Read-only position. Neither a notice nor an objection grants payment authority."""
    out=[]
    for key,x in pd['distributionCases'].items():
        c=pd['claims'][x['terms']['claim']]
        rows=restrictions(pd,x['terms']['effect'])
        causes=set()
        for row in rows:
            if row['held']:
                causes.add('EFFECT_UNDER_REVIEW')
            if row['material']:
                causes.add('MATERIAL_DISPUTE')
            if row['withheld']:
                causes.add('CUSTODY_CONSENT_WITHHELD')
            if row['prior']:
                causes.add('PRIOR_EFFECT_UNCERTAIN')
        out.append(dict(case=key, effect=x['terms']['effect'], held=x['held'],
                        blocked=bool(causes), reasons=sorted(causes),
                        principalDue=c['principalDue'], feeRoom=c['feeRoom'],
                        reserved=c['principalDue']+c['feeRoom'], reservation=c['reservation'],
                        action='RESOLVE_OUTSTANDING_GROUNDS' if causes else 'CHECK_CASE_AND_CURRENT_AUTHORITY',
                        escalated=sorted(x['escalated']), beneficiary=x['terms']['recipient'],
                        delivery=x['delivery'], arrears='NO_INVOICE_DUE_DATE', permission=False))
    return sorted(out,key=lambda r:r['case'])


def check_case_clocks(pd, now):
    # The original receipt persists through every authority and custody transition.
    for x in pd['distributionCases'].values():
        if x['appeal'] or x['finding']:
            continue
        for missed,limit in [('assignment', x['assignmentDue'] if not x['assigned'] else None),
                             ('status', x['updateDue']), ('reasons', x['reasonsDue'])]:
            if limit is not None and now//86400>limit:
                x['escalated'].setdefault(missed,now)


def scheduled_effect(c, effect):
    """Resolve one existing unpaid installment without changing its place in the queue."""
    order=c['order']
    for i,(amount,fee) in enumerate(c['plan'],1):
        ref=order['claim']+':'+str(i)
        if ref==effect and ref not in c['settled']:
            return dict(claim=order['claim'],effect=ref,recipient=order['recipient'],amount=amount,fee=fee)
    raise L.LedgerError('NO_OPEN_EFFECT')


def distribution_case(pd, b, height):
    """Narrow TEST jurisdiction. Adjudicators may remove restrictions, never move funds."""
    a,d,now=b['action'],b['data'],b['utc']
    for field in ('case','evidence'):
        require(type(d[field]) is str and re.fullmatch('[0-9a-f]{64}',d[field]),'PROTECTED_REFERENCE_REQUIRED')
    key=d['case']
    table=pd['distributionCases']
    policy=TERMS['distributionReview']
    week,month=policy['days']
    if a in ('casefile','casecontest'):
        c=fetch(pd['claims'],d['claim'])
        expected=scheduled_effect(c,d['effect'])
        require(key not in table and d['effect']==expected['effect'] and d['reservation']==c['reservation']
                and expected['recipient']==policy['subject'],'WRONG_CASE_SCOPE')
        received=_integer(d['received'],0,now)
        day=received//86400
        material=d.get('material',[])
        prior=d.get('prior')
        if a=='casecontest':
            require(type(material) is list and all(k in policy['disputedFields'] for k in material)
                    and material==sorted(set(material)) and (material or prior is not None),'NO_SPECIFIC_GROUND')
            if prior is not None:
                # The preceding installment must belong to this same claim. For
                # this installment, an uncertain prior attempt keeps the original ID.
                require(type(prior) is str and (prior in c['settled'] or prior==next_effect(c)['effect']==expected['effect']),
                        'UNRELATED_ORIGINAL_EFFECT')
        table[key]=dict(terms=expected,reservation=c['reservation'],received=received,
            petition=d['evidence'],filed=height,assignmentDue=day+week,updateDue=day+week,
            reasonsDue=day+month,assigned=None,held=False,hold=None,finding=None,appeal=None,
            material=material[:],reportedGrounds=material[:],prior=prior,reconciled=None,
            withheld=False,withheldBy=None,consentHistory=[],notice=None,
            route='article-10',referral='verification' if a=='casecontest' else 'intake',
            updates=[],escalated={},delivery='NOT_SENT')
        check_case_clocks(pd,now)
        return
    require(key in table,'UNKNOWN_CASE')
    x=table[key]
    c=pd['claims'][x['terms']['claim']]
    record=dict(at=height,utc=now,evidence=d['evidence'])
    if a in ('casewithhold','caseconsent'):
        # Only the current affected payer may withdraw or restore its own consent.
        # Neither event is a custody signature for the eventual payment.
        require(c['status']=='due' and scheduled_effect(c,x['terms']['effect'])==x['terms'],'NO_OPEN_EFFECT')
        require(x['withheld']==(a=='caseconsent'),'NO_CONSENT_CHANGE')
        x['withheld']=a=='casewithhold'
        x['withheldBy']=c['payer'] if x['withheld'] else None
        x['consentHistory'].append(dict(**record, action=a, payer=c['payer']))
        return
    if a=='casenotice':
        payload=notice_for(b['origin'],pd,key)
        require(not x['notice'] and d['evidence']==notice_id(payload),'NOTICE_MISMATCH')
        x.update(notice=record,delivery='TEST_INBOX_ATTESTED')
        return
    if a=='casereconcile':
        ref=x['prior']
        require(ref and d['original']==ref,'WRONG_PRIOR_EFFECT')
        old=pd['effects'].get(ref)
        if old:
            require(old['reservation']==x['reservation'] and old['terms']['claim']==x['terms']['claim']
                    and ref in c['settled'],'PRIOR_RESERVATION_MISMATCH')
            expected=(old['height'], pd['effectReceipts'][ref])
            status='CERTIFIED_PRIOR_PART'
        else:
            # In this one-tx-per-block profile each signed command expires at
            # its intended height. Only the latest unique parent can cover absence.
            require(ref==x['terms']['effect'] and scheduled_effect(c,x['terms']['effect'])==x['terms'],'ORIGINAL_RESULT_UNPROVEN')
            expected=(height-1,b['parent'])
            status='ABSENT_AT_CERTIFIED_PARENT'
        require((_integer(d['outcomeHeight'],1),d['outcomeHash'])==expected,'ORIGINAL_RESULT_UNPROVEN')
        x.update(prior=None,reconciled=dict(**record,original=ref,outcomeHeight=expected[0],
                                           outcomeHash=expected[1],status=status))
        return
    require(not x['appeal'],'FINAL_APPEAL_RECORDED')
    if a=='casehold':
        require(pd['first'] is not None or height<=TERMS['continuityThrough'], 'COVERAGE_EXPIRED')
        require(not x['hold'] and not x['finding'] and c['status']=='due'
                and scheduled_effect(c,x['terms']['effect'])==x['terms'] and c['reservation']==x['reservation'],'NO_OPEN_EFFECT')
        x.update(held=True,hold=record)
    elif a=='caseassign':
        require(not x['assigned'] and not x['finding'],'ALREADY_ASSIGNED')
        x.update(assigned=record,updateDue=now//86400+week)
    elif a=='casestatus':
        require(x['assigned'] and not x['finding'],'NO_PENDING_HEARING')
        x['updates'].append(record)
        x['updateDue']=now//86400+week
    else:
        require(x['assigned'],'ASSIGNMENT_REQUIRED')
        if x['referral']=='verification':
            require(x['notice'],'NOTICE_REQUIRED')
        options=(('sustain','resolve-both') if x['material'] and x['held'] else
                 ('sustain','lift') if x['held'] else
                 ('sustain','dismiss') if x['material'] else ('dismiss',))
        require(d['result'] in options,'OUTSIDE_REMEDY')
        if a=='casehearing':
            require(not x['finding'] and 'reasons' not in x['escalated'],'REFER_TO_APPEAL')
            field='finding'
        else:
            require(a=='caseappeal' and (x['finding'] or 'reasons' in x['escalated']),'NO_APPEAL_BASIS')
            field='appeal'
        x[field]=dict(**record,result=d['result'])
        if d['result'] in ('lift','resolve-both'):
            x['held']=False
        if d['result'] in ('dismiss','resolve-both'):
            x['material']=[]


def next_effect(c):
    t = c['order']
    n = len(c['settled'])
    require(n < len(c['plan']), 'ALREADY_SETTLED')
    amount,fee = c['plan'][n]
    return dict(claim=t['claim'],effect=t['claim']+':'+str(n+1),
                recipient=t['recipient'],amount=amount,fee=fee)


@lru_cache(maxsize=16)
def outcomes(encoded):
    """Finite admission check across every possible pair of nonempty one-byte reports."""
    program=codec.loads(encoded)
    # First call checks syntax, operand bounds and instruction limits.
    require(procedure.accepts(program,[255,255]),'SUCCESSOR_REJECTS_FULL')
    return bytes(procedure.accepts(program,[a,b]) for a in range(1,256) for b in range(1,256))


def binding(pd,d):
    old,new=outcomes(codec.canonical(pd['program'])),outcomes(codec.canonical(d['program']))
    require(new!=old and all(not a or b for a,b in zip(new,old)),'RULE_NOT_STRICTER')
    return dict(predecessor=codec.digest('os-policy',[pd['revision'],pd['program'],pd['noticeDays']]),
        revision=pd['revision']+1,implementation=build(),interpretation='identity-except-review-and-notice',
        specification=codec.digest('os-next',[d['program'],d['noticeDays']]),
        comparison=dict(previous=sum(old),proposed=sum(new),domain=len(new)),
        scope='unchanged-money-rights-and-roles',evidence='public-VM-exhaustive-replay')


def coverage(pd, payer):
    owed = sum(c['principalDue'] + c['feeRoom'] for c in pd['claims'].values() if c['payer'] == payer and c['status'] == 'due')
    usable = sum(g['terms']['cap'] - g['used'] for g in pd['grants'].values()
                 if g['active'] and g['terms']['payer'] == payer)
    return owed + usable


class OperatingLedger(L.Ledger):
    """Preserves native finality. Every height has one checked decision."""
    def __init__(self, envelope, origin, edition, crypto=None):
        _object(envelope, {'instrument', 'signatures'})
        x = _object(deepcopy(envelope['instrument']),
                    {'genesis', 'roles', 'edition', 'build', 'profile', 'terms', 'admission', 'opening'} | ({'reviewPlan'} & set(_object(envelope['instrument']))))
        require(re.fullmatch(r'[a-f0-9]{64}', edition) and edition == x['edition'] == EDITION
                and origin == codec.digest('os-instrument', x)
                and x['profile'] in PROFILES and x['build'] == build()
                and codec.canonical(x['terms']) == codec.canonical(TERMS)
                and codec.canonical(x['admission']) == codec.canonical(opening_rule(opening.mode(x),x.get('reviewPlan',{}).get('threshold',3))), 'UNTRUSTED_INSTRUMENT')
        genesis = x['genesis']
        require(genesis == L.make_genesis(genesis['accounts'], genesis['validators'], x['profile'], pq_only=True)
                and set(genesis['validators']) == set(VALIDATORS)
                and {k: a['balance'] for k, a in genesis['accounts'].items()} == OPENING, 'BAD_ORIGIN')
        super().__init__(genesis, crypto)
        self._tip = self._chain_id = origin
        self.edition, self.profile = edition, x['profile']
        pd = self._state['operating'] = dict(
            roles=deepcopy(_object(x['roles'], set(ROLES))), seats={}, absent=[], used=[], first=None, retired=None, terminal=None,
            roster=0, epoch=0, distributionCases={}, effectReceipts={}, mandates={}, grants={}, claims={}, effects={}, services={}, queue={p: [] for p in PURPOSE},
            recovery=None, frozen=[], coverage=1, history=[], revision=0, noticeDays=TERMS['baseNoticeDays'],
            clock=0, program=deepcopy(UNION), proposals={}, veto=[], delegations={}, payments={}, direction='initial', foundingCharged=0)
        reviewers.install(x,pd)
        opening.install(self,x,pd,envelope['signatures'],message)
        for pol in [*pd['roles'].values(), *pd['seats'].values(), *genesis['validators'].values(),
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
        unavailable=set(reviewers.unavailable(pd))
        # A returning member proves possession only for their own return.
        if body.get('action')=='reviewreturn':
            unavailable.discard(body['data']['seat'])
        if body.get('action')=='reviewrestart':
            unavailable.update(facts['excluded'])
        require(signers.isdisjoint(set(pd['frozen'] + inactive)|unavailable), 'INELIGIBLE_SIGNER')
        if body.get('action') in INSTITUTIONAL + ('settle','casehold'):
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
        if action in ('caseconsent','casewithhold'):
            require(type(data['case']) is str and data['case'] in pd['distributionCases'],'UNKNOWN_CASE')
            x=pd['distributionCases'][data['case']]
            payer=pd['claims'][x['terms']['claim']]['payer']
        if action == 'revoke':
            payer = fetch(pd['grants'], data['id'])['terms']['payer']
        preserved = False
        cases = []
        reused = None
        if action in ('settle', 'discharge'):
            claim = fetch(pd['claims'], data['claim'])
            cases = restrictions(pd,data['effect'])
            payer = claim['payer']
            g = pd['grants'][claim['order']['id']]
            preserved = (phase == 'lost' and action == 'settle' and live_grant(pd,g,h)
                         and not pd['frozen'] and g['custody'] == self._state['accounts'][payer]['policy']['version'])
        if action == 'reuse':
            base = fetch(pd['mandates'], data['mandate'])
            require(base['terms']['advance'] == data and not base['usedAssent']
                    and base['epoch']==pd['epoch'] and base['roster']==pd['roster']
                    and base['revision']==pd['revision'] and h<=base['terms']['until'], 'NO_MATCHING_ASSENT')
            reused = base['approval']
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
                     agent=agent, amounts=amounts, cases=cases, mirrored=pd['revision']>0, preserved=preserved, reused=bool(reused),
                     opens=pd['first'] is None and len(pd['seats'])+1==TERMS['opening'])
        reviewers.admission(pd,action,data,h,utc,facts)
        if 'reviewRepair' in pd and 'review' in facts['thresholds']:
            facts['thresholds']['review']=pd['reviewRepair']['threshold']
        if reused:
            facts['founderAssent'] = reused
        if action in ('settle','discharge'):
            facts['originalApproval'] = g['approval']
            facts['reservation'] = claim['reservation']
        if action in INSTITUTIONAL + ('settle','casehold'):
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
        check_case_clocks(pd,pd['clock'])
        reviewers.advance_clock(pd,pd['clock'])
        # A previous payment's certified block hash is available on its successor.
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1:
                pd['effectReceipts'][ref]=b['parent']
        if phase == 'gap' and pd['retired'] is None:
            retire(pd, height, 'expired')
        for g in pd['grants'].values():
            if not retained(pd, g, height):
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
        if a in reviewers.ACTIONS:
            reviewers.apply(pd,b,height)
        elif a.startswith('case'):
            distribution_case(pd,b,height)
        elif a == 'strategy':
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
        elif a=='governorvacancies':
            # The origin admits evidence of permanent unavailability only.
            # There is no Governor reserve pool, panel appointment, or emergency seat here.
            losses=_object(d['losses'])
            require('reviewRepair' in pd and pd['first'] is not None and not pd['absent'] and losses
                    and set(losses)<=set(pd['seats']) and all(v in reviewers.PERMANENT for v in losses.values())
                    and d['evidence']==reviewers.receipt('governor-loss',[self.chain_id,pd['roster'],losses]),
                    'NO_PERMANENT_GOVERNOR_EVIDENCE')
            pd['governorVacancies']=deepcopy(losses)
            pd['absent']=sorted(losses)
            pd['epoch']+=1
        elif a in ('loss', 'return'):
            # Temporary unavailability and return of the original seats. Never
            # permanent vacancy adjudication or admission of new Governors.
            seats = d['seats']
            require(pd['first'] is not None and type(seats) is list and seats and all(type(x) is str for x in seats)
                    and seats == sorted(set(seats)) and set(seats) <= set(pd['seats']), 'BAD_ROSTER')
            if a == 'loss':
                require(not pd['absent'], 'ALREADY_UNAVAILABLE')
                pd['absent'] = deepcopy(seats)
            else:
                require(not pd.get('governorVacancies'),'PERMANENT_GOVERNOR_VACANCY')
                require(pd['absent'] == seats, 'WRONG_ORIGINAL_SEATS')
                for n in seats:
                    require(n in item['signatures'], 'MISSING_RETURN_PROOF')
                pd['absent'] = []
            pd['epoch'] += 1
        elif a in ('freeze', 'restore', 'renew'):
            require(pd['first'] is not None or height <= TERMS['continuityThrough'], 'COVERAGE_EXPIRED')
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
                    if 'reviewRepair' in pd:
                        pd['reviewRepair'].update(holderLost=False,revoked=True)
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
        elif a == 'mandate':
            key,payer=_identifier(d['id']),d['payer']
            require(key not in pd['mandates'] and d['purpose']==PURPOSE[payer]
                    and d['recipient']==TERMS['beneficiary'], 'INVALID_MANDATE')
            _integer(d['until'],height+2)
            _integer(d['ceiling'],1,accounts[payer]['balance'])
            if d['advance'] is not None:
                advance=_object(d['advance'],set(GRANT.split()))
                require(advance['mandate']==key and phase=='ordinary'
                        and advance['previous'] is None and advance['payer']==payer,'ASSENT_SCOPE')
            if phase=='founding':
                require(d['until']<=TERMS['foundingThrough'] and d['ceiling']<=TERMS['foundingBudget'],
                        'FOUNDING_SCOPE')
            pd['mandates'][key] = dict(terms=deepcopy(d), usedAssent=False, committed=0,
                epoch=pd['epoch'], revision=pd['revision'], roster=pd['roster'],
                route=phase, approval=codec.digest('os-approval',b))
        elif a in ('authorize','reissue','reuse'):
            key, payer = _identifier(d['id']), d['payer']
            base=fetch(pd['mandates'],d['mandate'])
            mandate=base['terms']
            require(base['roster']==pd['roster'] and base['revision']==pd['revision']
                    and base['epoch']==pd['epoch'] and base['route']==phase
                    and all(mandate[k]==d[k] for k in ('purpose','payer','recipient'))
                    and height < d['until'] <= mandate['until']
                    and base['committed'] + _integer(d['cap'],1) <= mandate['ceiling'],'MANDATE_SCOPE')
            if a=='reuse':
                require(not base['usedAssent'] and b['admission']['founderAssent']==base['approval'],'SPENT_ASSENT')
                base['usedAssent']=True
            if a=='reissue':
                old = fetch(pd['grants'],d['previous'])
                require(old['terms']['mandate']==d['mandate'] and not old.get('renewed')
                        and old['terms']['method']==TERMS['standing']
                        and d['until']>old['terms']['until'] and old['active']
                        and all(d[k]==old['terms'][k] for k in GRANT.split() if k not in ('id','previous','until')),
                        'RENEWAL_CHANGED')
                old.update(active=False,renewed=key)
            else:
                require(d['previous'] is None,'NOT_A_RENEWAL')
            base['committed'] += d['cap']
            require(type(d['installments']) is bool and type(d['independence']) is bool
                    and (not d['independence'] or phase=='ordinary')
                    and d['amount']==100 and type(d['amount']) is int,'LIMITS')
            if d['method']==TERMS['exact']:
                require(_identifier(d['service']) and d['cap']==gross(d),'EXACT_ORDER')
            else:
                require(d['method']==TERMS['standing'] and d['service'] is None and d['cap']>=2*gross(d),
                        'STANDING_AUTHORITY_REQUIRED')
            require(key not in pd['grants'] and key not in pd['proposals']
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
            require((t['service'] is None or t['service']==service)
                    and all(t[k] == d[k] for k in ('recipient','purpose','amount','fee'))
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
            plan = deepcopy(TERMS['split']) if t['installments'] else [[d['amount'],d['fee']]]
            require(sum(i[0] for i in plan)==d['amount'] and sum(i[1] for i in plan)==d['fee'],'SPLIT_SCOPE')
            pd['claims'][ref] = dict(order=deepcopy(d), payer=t['payer'], status='due', earned=height,
                reservation=codec.digest('os-reservation',[self.chain_id,ref,d]), plan=plan, settled=[],
                principalDue=d['amount'],feeRoom=d['fee'])
            pd['queue'][t['payer']].append(ref)
        elif a in ('settle', 'discharge'):
            ref = d['claim']
            c = fetch(pd['claims'], ref)
            order, payer = c['order'], c['payer']
            require(c['status'] == 'due' and pd['queue'][payer][0] == ref, 'NOT_DUE_OR_OUT_OF_ORDER')
            # proposal() was rederived above with the predecessor's full set of objections.
            require(d['effect'] not in pd['effects'],'DUPLICATE_EFFECT')
            require(codec.canonical(next_effect(c))==codec.canonical(d),'EFFECT_MISMATCH')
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
            require(d['amount']<=c['principalDue'] and d['fee']<=c['feeRoom'],'EXCEEDS_RESERVATION')
            move(accounts,payer,d)
            pd['effects'][d['effect']]=dict(terms=deepcopy(d),height=height,reservation=c['reservation'],
                permission=grant['approval'] if a=='settle' else codec.digest('os-approval',b))
            c['settled'].append(d['effect'])
            c['principalDue']-=d['amount']
            c['feeRoom']-=d['fee']
            if c['principalDue']==0:
                require(not c['feeRoom'],'FEE_EXCESS')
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
            if not retained(pd, g, height):
                g['active'] = False
        for payer in PURPOSE:
            require(coverage(pd, payer) <= accounts[payer]['balance'], 'OVERCOMMITTED')
        held = sum(g['terms']['cap'] - g['used'] for g in pd['delegations'].values()
                   if g['active'] and g['terms']['until'] >= height)
        require(held <= accounts['personal']['balance'], 'OVERCOMMITTED')

    def _evolve(self, pd, b, h):
        a, d, now = b['action'], b['data'], b['utc']
        key = _identifier(d['id'])
        if a == 'publish':
            require(key not in pd['proposals'] and key not in pd['grants'], 'PROPOSAL_REUSE')
            require(procedure.accepts(pd['program'], d['reports']), 'PREDECESSOR_COVERAGE')
            require(codec.canonical(d['successor'])==codec.canonical(binding(pd,d)), 'WRONG_PROCEDURE_BINDING')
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
            require(p['terms']['successor']==binding(pd,p['terms']), 'WRONG_PROCEDURE_BINDING')
            pd['program'] = deepcopy(p['terms']['program'])
            pd['noticeDays'] = p['terms']['noticeDays']
            pd['revision'] += 1
            pd['epoch'] += 1
