"""Shared wire formats and frozen experiment definitions. No private state."""
import hashlib
import importlib.metadata
import os
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
ENGINE = Path(importlib.metadata.distribution('cryptogenesis-omega').locate_file('')).resolve(strict=True)
LIB = Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']).resolve(strict=True)
U4 = HERE.parent / 'ubuntu184/u4'
SOURCE = '9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e'
PROVIDER = '95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab'
TREE = 'd3d7e1c10700910bbe6eaa6906c7c4c74ae82ed8af9d5d1f1e6359ae5f9e0ab3'
sys.path[:0] = [str(ENGINE), str(U4)]
import contract as c
import native
import plan
import rotating
from contract import check, encode, pin, loads, NS
from cryptogenesis import ledger
from qualification.component_consensus import ComponentCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.distributed_peer import leader

PHASES = ('proposal', 'prevote', 'precommit', 'application')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def build():
    files = [p for d in ('cryptogenesis', 'qualification', 'sovereign_compute')
             for p in sorted((ENGINE/d).rglob('*.py'))]
    tree = hashlib.sha256(b''.join(str(p.relative_to(ENGINE)).encode() + b'\0' +
                          bytes.fromhex(sha(p)) for p in files)).hexdigest()
    check(tree == TREE and sha(LIB) == PROVIDER and Path(ledger.__file__).is_relative_to(ENGINE),
          'engine or provider drift')
    check(platform.python_version() == '3.12.16' and
          importlib.metadata.version('wasmtime') == '51.0.0', 'environment drift')
    drivers = [HERE/'common.py', HERE/'service.py', HERE/'project.py', HERE/'run.py']
    helpers = [p for d in (U4, U4.parent, c.W1, U4.parent/'u3') for p in d.glob('*.py')]
    return dict(engine=SOURCE, modules=tree, libcrypto=PROVIDER, python='3.12.16', wasmtime='51.0.0',
                driver=pin({p.name:sha(p) for p in drivers}),
                helpers=pin({str(p.relative_to(HERE.parent)):sha(p) for p in helpers}))


def placement(n, nodes, workers, committee=None):
    """Role assignments and operator/site inventory are explicit, not inferred from n."""
    names = native.names(n)
    return dict(n=n, committee=n if committee is None else committee,
                nodes=[dict(site='local', operator='owner') for _ in range(nodes)],
                workers=[dict(site='local', operator='owner') for _ in range(workers)],
                routes={r:[i % nodes, i % workers] for i,r in enumerate(names)})


def validate(p):
    n,k = p['n'],p['committee']
    check(type(n) == type(k) == int and 4 <= k <= min(n,49), 'committee range')
    check(k == n or n >= 7 and k >= 5 and n >= k+4, 'coverage needs a disjoint standby')
    check(sorted(p['routes']) == sorted(native.names(n)), 'role map')
    for pair in p['routes'].values():
        check(type(pair) is list and len(pair)==2 and all(type(i) is int for i in pair),'route')
    for i,name in enumerate(('nodes','workers')):
        slots = p[name]
        check({z[i] for z in p['routes'].values()} == set(range(len(slots))), 'empty or unknown placement')
        for s in slots:
            check(set(s)=={'site','operator'} and all(type(v) is str and v for v in s.values()),
                  'placement metadata')
    check(len({s['site'] for s in p['nodes']+p['workers']}) == 1,
          'local transport cannot attest multiple sites')
    return p


def workload(kind, repeat):
    if kind in ('compact','fault','loss'):
        check(type(repeat) is int and 0 <= repeat <= 3, 'repeat')
        rows = [c.ladder.offer(f'flex-{repeat}-{k}', k, i, i*NS)
                for i,k in enumerate(c.WORK)]
        return rows, 8
    return c.offers(kind,repeat), (256 if repeat else 64)


def schedule(p, rows):
    n,k = p['n'],p['committee']
    rotating_mode = k != n
    left = 0
    if rotating_mode:
        for i in range(4,n):
            yield 'sponsor',i
            yield 'register',i
        for count in (k,4):
            yield 'commit',count
            yield 'handoff',count
        left = (n-4+k-1)//k
    for i,row in enumerate(rows):
        for j,step in enumerate(plan.native_actions(row)):
            yield 'work',(i,step)
            if j==0 and left:
                yield 'commit',k
                yield 'handoff',k
                left -= 1
    if rotating_mode:
        for _ in range(left+1):
            yield 'commit',k
            yield 'handoff',k


def proof(kind, tip, signatures):
    return dict(round=0, phase=kind, proposal=tip, signatures=signatures)


def proposal(role, tip):
    return dict(kind='proposal',validator=role,round=0,proposal=tip,prior=-1)


def selected(members, height):
    roles = sorted(members)
    start = (height-1) % len(roles)
    return (roles[start:] + roles[:start])[:2*len(roles)//3+1]


def survivors(members, h, absent):
    ordered = sorted(members)
    pos = (h-1)%len(ordered)
    eligible = [r for r in ordered[pos:]+ordered[:pos] if r not in absent]
    q = 2*len(members)//3+1
    check(len(eligible)>=q and leader(ordered,0,h) in eligible,'round zero unavailable')
    return eligible[:q]


def seal_for(anchor, body, votes, members, absent=()):
    from qualification.unified_network import SUSTAINED_SEAL_FORMAT
    tip = ledger.block_id(body)
    h = anchor['height']
    who = leader(sorted(members),0,h)
    subset = survivors(members,h,absent)
    def quorum(phase):
        return {role:votes[phase][role] for role in subset}
    return dict(format=SUSTAINED_SEAL_FORMAT, anchor=anchor, candidates=[body], timeouts=[],
                proposal=dict(**proposal(who,tip), signatures=votes['proposal'][who]),
                prior_prevotes=None, lock_observations=[],
                prevotes=proof('prevote',tip,quorum('prevote')),
                precommits=proof('precommit',tip,quorum('precommit')),
                native_block=dict(body=body,certificate=quorum('application')))
