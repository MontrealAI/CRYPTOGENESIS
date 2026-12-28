"""Non-signing Article 18 rehearsal. Never loads code or authority from a proposal."""
from dataclasses import dataclass, replace
from hashlib import sha256
from inspect import getsource
import json
from clocks import full_days_after


def require(ok):
    if not ok:
        raise ValueError('hold transition')


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(',',':'),
                             allow_nan=False).encode()).hexdigest()


def identity(fn):
    # A local rehearsal identifier. Dependency and native build pins remain separate.
    return digest(getsource(fn))


@dataclass(frozen=True)
class State:
    origin: str
    procedure: str
    economy: str
    revision: int = 0
    height: int = 0
    tip: str = 'initial'
    used: tuple = ()


@dataclass(frozen=True)
class Proposal:
    name: str
    origin: str
    predecessor: str
    revision: int
    successor: str
    published: int
    expiry: int
    at_height: int
    specification: str
    interpretation: str
    migration: str
    reconstruction: str
    evidence_policy: str


@dataclass(frozen=True)
class Review:
    terms: str
    generation: int
    voters: tuple
    consents: frozenset
    signals: tuple


@dataclass(frozen=True)
class Context:
    generation: int
    rosters: tuple
    eligible: frozenset
    required: frozenset
    validators: frozenset
    ratified: int
    now: int
    blockers: frozenset = frozenset()


def authorize(s, p, approval, live, implementations, before, after):
    # Model input sets are synthetic. No signature, real clock or control proof.
    require(p.origin == s.origin and p.revision == s.revision+1 and p.name not in s.used)
    require(p.predecessor == s.procedure and p.successor != s.procedure)
    require(p.at_height == s.height+1 and all(vars(p).values()))
    require(digest(before) == s.economy == digest(after))
    require(approval.terms == digest(vars(p)) and approval.generation == live.generation)
    require(not live.blockers and 'founder' in live.required and live.required <= approval.consents)
    require(all(type(t) is int and t >= 0 for t in (p.published,live.ratified,live.now,p.expiry)))
    require(full_days_after(p.published) <= live.ratified <= live.now < p.expiry)
    require(len(approval.voters)==len(live.rosters)==3)
    for roster,votes in zip(live.rosters,approval.voters):
        require(type(roster) is frozenset and type(votes) is frozenset)
        require(votes <= (roster & live.eligible) and 3*len(votes)>2*len(roster))
    # Explicitly supplied trusted implementations only. Never invoke successor here.
    require(s.procedure in implementations and p.successor in implementations)
    old = implementations[s.procedure]
    require(identity(old)==s.procedure and identity(implementations[p.successor])==p.successor)
    require(old(p, approval.signals) is True)
    return digest([s.tip, s.origin, approval.terms, s.economy, p.at_height,
                   approval.generation, [sorted(v) for v in approval.voters],
                   sorted(approval.consents), approval.signals, live.ratified,
                   [sorted(v) for v in live.rosters], sorted(live.validators),
                   sorted(live.eligible), sorted(live.required)])


def certify(s, p, approval, live, implementations, before, after, certificate, finalizers):
    decision = authorize(s,p,approval,live,implementations,before,after)
    require(certificate == decision and type(finalizers) is frozenset and
            len(live.validators)==4 and finalizers <= live.validators and len(finalizers)>=3)
    return replace(s, procedure=p.successor, revision=p.revision, height=p.at_height,
                   tip=decision, used=s.used+(p.name,))
