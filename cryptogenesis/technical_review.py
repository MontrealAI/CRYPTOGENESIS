"""Detached technical decisions over an enrolled native work order and independently reproduced output."""

from . import ledger, omega_reserve as reserve, wallet
from .codec import canonical, digest


def statement(chain, job, offered, recomputed, previous=None):
    """Pass the output of the reviewer's own technical replay in recomputed."""
    ledger._identifier(job, "job")
    order = chain.state[reserve.FIELD]["commissions"].get(job)
    if order is None or "reward_height" in order or chain.height >= order["deadline"]:
        raise ValueError("technical adjudication requires a current unpaid order")
    fields = {"work_id", "criteria_sha256", "outcome_sha256", "evidence_sha256"}
    for evidence in (recomputed,) if offered is None else (recomputed, offered):
        ledger._object(evidence, fields, "technical commitments")
        for commitment in evidence.values():
            reserve._sha256(commitment)
    if recomputed["work_id"] != order.get("work_id") or recomputed["criteria_sha256"] != order["criteria"]:
        raise ValueError("independent replay must evaluate the commissioned work and original criteria")
    parent = None
    if previous is not None:
        if previous.get("previous") is not None or previous["statement"]["job"] != job:
            raise ValueError("appeal requires the original verdict for the same work")
        verify(chain, previous, recomputed)
        parent = digest("native-prior-technical-verdict-v1", previous)
    result = "held" if offered is None else ("accepted" if offered == recomputed else "rejected")
    return {"schema":"native-technical-verdict-v1", "phase":"appeal" if parent else "initial",
            "prior_decision":parent, "job":job, "submitted":offered, "expected":recomputed, "status":result,
            "chain_id":chain.chain_id, "tip":chain.tip, "state_root":chain.state_commitment(),
            "height":chain.height, "native_order":order, "native_authority":"none"}


def _endorsement(chain, decision, identity, disclosed, previous):
    config = chain.genesis[reserve.FIELD]
    if identity not in config['reviewers']:
        raise ValueError('adjudicator is outside the enrolled native review roster')
    order = decision['native_order']
    parties = [config['account'],order['payee'],order['beneficiary'],*order['commissioners']]
    if order.get('funding') == 'sponsored':
        parties.append(chain.genesis['contribution_pool']['account'])
    if previous:
        parties.extend(previous['endorsements'])
    enrollment = {**config['affiliations'], **chain.state[reserve.FIELD].get('governor_successors', {})}
    reserve._separate(config, [*parties,identity], enrollment)
    if type(disclosed) is not list or disclosed != sorted(set(disclosed)):
        raise ValueError('conflict disclosure must be a sorted, unique list of declared control domains')
    for interest in disclosed:
        ledger._identifier(interest,'disclosed control domain')
    conflict_domains = {enrollment[party] for party in parties}
    if previous:
        for vote in previous['endorsements'].values():
            conflict_domains.update(vote['disclosed_interests'])
    if ({enrollment[identity]} | set(disclosed)) & conflict_domains:
        raise ValueError('reviewer has a disclosed interest in a party or original adjudicator')
    detail = {'identity':identity,'enrolled_domain':config['affiliations'][identity],'disclosed_interests':disclosed}
    return detail, b'SOV/technical-adjudication/v1\x00'+canonical({'decision':decision,'disclosure':detail})


def endorse(chain, decision, recomputed, identity, keys, disclosed, previous=None):
    if decision != statement(chain, decision['job'], decision['submitted'], recomputed, previous):
        raise ValueError('refuse to sign a substituted technical verdict')
    detail, message = _endorsement(chain,decision,identity,disclosed,previous)
    state = chain.state
    policy = state['accounts'][identity]['policy']
    signatures = wallet.sign_message(chain.crypto,keys,message,retired=state['retired_families'],policy=policy)
    chain._authorize(policy,signatures,message,state['retired_families'])
    return {**detail,'signatures':signatures}


def verify(chain, record, recomputed):
    ledger._object(record,{'statement','endorsements','previous'},'adjudicated technical case')
    actual, votes, previous = record['statement'], record['endorsements'], record['previous']
    if previous is not None and (not isinstance(previous,dict) or previous.get('previous') is not None):
        raise ValueError('only one appeal of the frozen original decision is accepted')
    if actual != statement(chain, actual['job'], actual['submitted'], recomputed, previous):
        raise ValueError('recorded decision differs from original-charter scientific replay')
    config = chain.genesis[reserve.FIELD]
    ledger._object(votes,label='adjudicator endorsements')
    if not config['threshold'] <= len(votes) <= len(config['reviewers']):
        raise ValueError('insufficient adjudicator quorum')
    reserve._separate(config,list(votes))
    state = chain.state
    all_domains = set()
    for who,vote in votes.items():
        ledger._object(vote,{'identity','enrolled_domain','disclosed_interests','signatures'},'adjudicator vote')
        declaration,message = _endorsement(chain,actual,who,vote['disclosed_interests'],previous)
        if any(vote[key] != value for key,value in declaration.items()):
            raise ValueError('recorded affiliation disclosure differs from enrolled identity')
        control = {vote['enrolled_domain'], *vote['disclosed_interests']}
        if control & all_domains:
            raise ValueError('adjudicators disclosed a shared control interest')
        all_domains.update(control)
        chain._authorize(state['accounts'][who]['policy'],vote['signatures'],message,state['retired_families'])
    return actual['status']
