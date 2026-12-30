"""Fixed, isolated TEST opening. The predecessor and the seal are different signed objects.

A common controller supplies the synthetic role keys. An origin pin identifies those
assumptions. This module cannot recognize legal power, qualify people, or issue SOV.
"""
from copy import deepcopy

from cryptogenesis import codec, ledger as L
from cryptogenesis.ledger import _object, _integer


# Fixed independently of requested balances and of the spending model.
UNITS = dict(frontier=500_000_000, security=200_000_000, ecosystem=150_000_000,
             treasury=97_800_000, personal=52_200_000)
OWNERS = tuple('owner-'+account for account in UNITS)
ENROLLMENT = dict(zero=0, partial=2, ordinary=4)
PRIOR_WITNESSES = ('identity', 'witness')


def require(ok, reason):
    if not ok:
        raise L.LedgerError(reason)


def equal(left, right):
    return codec.canonical(left) == codec.canonical(right)


def mode(x):
    evidence = _object(x.get('opening'), {'prior','record','signatures','request'})
    label = _object(evidence['record']).get('mode')
    require(type(label) is str and label in ENROLLMENT, 'UNKNOWN_OPENING_PROFILE')
    return label


def admission(rule, roles, payers, bodies, validators, label):
    """The ordinary branch has a certified electorate at the starting boundary."""
    require(label in ENROLLMENT, 'UNKNOWN_OPENING_PROFILE')
    facts = rule(action='open', phase='ordinary' if label=='ordinary' else 'founding',
                 counts={**{k:len(v) for k,v in bodies.items()}, 'governors':ENROLLMENT[label]})
    # Fixed fixture requirements. The four validator seal approvals are separate
    # from three-of-four consensus. Prior seat acceptance does not cast a vote.
    facts['roles'] = sorted(set(roles+payers+OWNERS+validators+('fees',)) - set(bodies['review']))
    return facts


def allocations(x, owners):
    accounts = x['genesis']['accounts']
    rows = []
    for a,units in UNITS.items():
        require(_integer(accounts[a]['balance']) == units*10**9, 'FIXED_QUANTITY')
        rows.append(dict(
            account=a, beneficiary='original-founder' if a=='personal' else 'restricted-'+a,
            atoms=units*10**9, owner=codec.digest('os-owner', owners['owner-'+a]),
            custody=codec.digest('os-custody', accounts[a]['policy']),
            recovery=codec.digest('os-recovery', x['roles']['backup-'+a])))
    require(sum(r['atoms'] for r in rows)==10**18, 'FIXED_SUPPLY')
    return rows


def predecessor(x, label, owners, seats):
    """The signed mandate covers a commitment to proposed keys, never its own later seal."""
    ordinary = label == 'ordinary'
    anchor = {k:x[k] for k in ('edition','profile','build','terms','roles','genesis')}
    if 'reviewPlan' in x:
        anchor['reviewPlan']=x['reviewPlan']
    return dict(
        kind='TEST-prior-instrument-v1', mode=label, sequence=0, opened=False,
        edition=x['edition'], profile=x['profile'], scope=codec.digest('os-test-scope',anchor),
        units='valueless-TEST', foundingRecognized=not ordinary, liveThrough=0 if ordinary else 1,
        terminated=ordinary, constituted=ordinary, seats=seats, owners=owners,
        entries=allocations(x,owners), purposes=x['terms']['purposes'],
        review='examiner-and-full-roster-review-quorum', unanimousSeal=sorted(x['genesis']['validators']),
        appointment='prior-acceptance-only', feeCollector='fees', releaseAllowed=False,
        instruction='record-fixed-table-once', controls='synthetic-common-administration')


def request(prior, label):
    return dict(boundary=1, prior=prior,
                component='governors' if label=='ordinary' else 'founding',
                office='founder', active=True, disputed=False, conflict=False,
                examiner='examiner', personalOwner='owner-personal', termsCertain=True,
                linkedBenefits=[], release=False, financial=False)


def prepare(trial, x, label):
    """Persist the scoped signed instrument before assembling any seal signatures."""
    owners = {name:trial.new(name) for name in OWNERS}
    seats = {'gov'+str(i):trial.new('gov'+str(i)) for i in range(1, ENROLLMENT[label]+1)}
    record = predecessor(x,label,owners,seats)
    signed = trial.approve(record, [*PRIOR_WITNESSES,*seats])
    prior = codec.digest('os-test-prior',record)
    detached = dict(prior=prior, record=record, signatures=signed)
    with (trial.root/'opening-prior').open('xb') as out:
        out.write(codec.canonical(detached))
    x['opening'] = dict(**detached, request=request(prior,label))


def compare_prior(envelope, detached):
    evidence = envelope['instrument']['opening']
    require(equal({k:evidence[k] for k in ('record','signatures','prior')},detached),
            'DIFFERENT_PREDECESSOR')


def install(ledger, x, pd, signatures, message):
    """Install one immutable pre-authorized table while constructing the isolated ledger.

    The caller subsequently checks every seal signature with the native verifier.
    A failed constructor returns no ledger. Only the supplied genesis is read.
    """
    require('openingProof' not in pd and ledger.height==0, 'OPENING_ALREADY_RECORDED')
    label = mode(x)
    e = x['opening']
    r = _object(e['record'])
    s = _object(e['request'])
    ordinary = label=='ordinary'
    seats = _object(r.get('seats'), {'gov'+str(i) for i in range(1, ENROLLMENT[label]+1)})
    owners = _object(r.get('owners'),set(OWNERS))
    require(r.get('opened') is False, 'OPENING_ALREADY_RECORDED')
    require(r.get('kind')=='TEST-prior-instrument-v1' and r.get('sequence')==0 and
            s.get('boundary')==1 and r.get('constituted') is ordinary, 'NO_PRIOR_INSTRUMENT')
    if ordinary:
        require(s.get('component')=='governors' and r.get('terminated') is True and
                r.get('foundingRecognized') is False, 'GOVERNORS_REQUIRED')
    else:
        require(s.get('component')=='founding' and r.get('foundingRecognized') is True,
                'NO_RECOGNIZED_COMPONENT')
        require(r.get('terminated') is False and _integer(r.get('liveThrough'))>=1,
                'FOUNDING_COMPONENT_ENDED')
    require(s.get('office')=='founder' and s.get('active') is True and s.get('disputed') is False,
            'UNRESOLVED_HOLDER')
    require(s.get('linkedBenefits')==[] and s.get('conflict') is False and
            s.get('termsCertain') is True, 'REFER_CONFLICT')
    require(s.get('examiner')=='examiner' and s.get('personalOwner')=='owner-personal',
            'DISTINCT_CAPACITIES_REQUIRED')
    require(s.get('release') is False and s.get('financial') is False and
            r.get('releaseAllowed') is False, 'NO_RELEASE_OR_VALUE')
    expected = predecessor(x,label,owners,seats)
    require(equal(r.get('entries'),expected['entries']), 'FIXED_ENTRIES_REQUIRED')
    require(equal(r,expected), 'UNRECOGNIZED_INSTRUMENT')
    prior = codec.digest('os-test-prior',r)
    require(e['prior']==prior and equal(s,request(prior,label)), 'PRIOR_BINDING_REQUIRED')
    attestations = _object(e['signatures'])
    require(set(attestations)==set(PRIOR_WITNESSES)|set(seats), 'PRIOR_ATTESTATIONS_REQUIRED')
    seal = set(_object(signatures))
    require('owner-personal' in seal, 'PERSONAL_OWNER_REQUIRED')
    require(set(OWNERS)<=seal and set(UNITS)<=seal and {'backup-'+n for n in UNITS}<=seal,
            'OWNER_CUSTODY_RECOVERY_REQUIRED')
    require({'founder','operator','examiner','fees'}<=seal, 'SEPARATE_OPENING_CONSENTS_REQUIRED')
    require(set(expected['unanimousSeal'])<=seal, 'UNANIMOUS_TEST_SEAL_REQUIRED')
    require(not (set(seats)&seal) if not ordinary else len(set(seats)&seal)>=3, 'WRONG_OPENING_VOTE')
    pool = {**x['roles'],**seats}
    for person, signatures in attestations.items():
        ledger._policy(pool[person], [], 1, admitted=L.PQ_ONLY_ALGORITHMS)
        ledger._authorize(pool[person],signatures,message(person,r),[],all_keys=True)
    # These owner policies record consent to the fixed table only. The existing
    # native account policy remains the authority for subsequent account use.
    pd.update(roles={**pd['roles'],**deepcopy(owners)}, seats=deepcopy(seats),
              roster=len(seats), openingProof=dict(prior=prior,mode=label,financialEffect=False))
    if ordinary:
        pd.update(first=0,retired=0,terminal='constituted')
