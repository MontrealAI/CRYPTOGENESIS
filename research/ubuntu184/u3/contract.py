"""Serial private TEST comparison. A plan describes intent only."""
import ast
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
U1, W1 = HERE.parent, HERE.parents[1] / 'workload184'
sys.path[:0] = [str(U1), str(W1)]

import ladder
import pilot
import sovereign
import operations
sys.path.append(str(HERE.parent/'u2'))
from host import GIB, check, sha
from ladder import NS, encode, pin

RUNGS = (7, 25, 37, 64, 100, 256, 512, 1024, 2048)
SYSTEMS = ('sovereign', 'ethereum')
WORK = ('payment', 'job', 'refund')
VERSION = 'docket184.ubuntu.v3'
BASE = '64433d2fa9e618b029d5defa1b7b1a404f7fcc5a'
# Keep all U1 bytes intact. No source file in either legacy folder is rewritten.
ETH_PINS, = [ast.literal_eval(n.value) for n in ast.parse((W1/'eth_net.py').read_bytes()).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'PINS']
BUILDS = dict(ethereum=ETH_PINS, sovereign=dict(source=sovereign.SOURCE, wheel=sovereign.WHEEL,
              provider=pilot.PROVIDER), python='3.12.16',
              requirements='a1a0f18f36a3af44a93a8b9ecf20499d97b7a98345a697f7f603aad836c0fca7')


def unique(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), 'duplicate JSON member')
    return result


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: check(False, 'nonfinite JSON number'))


def read(path):
    check(path.is_file() and not path.is_symlink(), 'missing or redirected evidence')
    return loads(path.read_bytes())


def write(path, value):
    with path.open('xb') as f:
        f.write(encode(value)+b'\n')


def sources():
    original = pilot.source_pins()
    check(sha(W1/'requirements.txt') == BUILDS['requirements'], 'dependency drift')
    for line in (U1/'SHA256SUMS').read_text().splitlines():
        digest, rel = line.split('  ', 1)
        check(sha(U1/rel) == digest, 'U1 drift '+rel)
    return dict(parent=BASE, legacy=pin(original),
                beacon=sha(HERE.parent/"u2/beacon.py"),
                u3={p.name: sha(p) for p in sorted(HERE.glob('*.py'))})


def layout(n, stacks, signers, system, adapter="full"):
    check(system in SYSTEMS and type(n) is int and n >= 4, 'positive TEST population of at least four required')
    check(all(type(x) is int and 1 <= x <= n for x in (stacks, signers)), 'layout')
    native = system == SYSTEMS[0]
    # A replica means an independent validating state, never an RPC endpoint.
    supported = not operations.assess(n,stacks,1,signers,1,adapter) if native else (
        stacks==signers==1 and n<2*operations.SLOTS_PER_EPOCH*operations.TARGET_COMMITTEE_SIZE)
    return dict(system=system, identities=n, stacks=stacks, signer_processes=signers,
                execution_services=stacks, consensus_services=stacks, state_replicas=stacks,
                combined_execution_consensus_signer=native, shared_execution_state=stacks < n,
                shared_public_proofs=native, shared_public_page_cache=native,
                stack_map=[i % stacks for i in range(n)], signer_map=[i % signers for i in range(n)],
                implemented=supported)


def classification(a, b):
    check(a['system'] == SYSTEMS[0] and b['system'] == SYSTEMS[1], 'arm order')
    if not a['implemented'] or not b['implemented']:
        return 'NOT COMPARABLE'
    equal = ('identities','stacks','state_replicas','signer_processes','signer_map','stack_map')
    return 'matched candidate' if all(a[k] == b[k] for k in equal) else 'NOT COMPARABLE'


def config(n=25, native=None, eth=1, native_signers=None, eth_signers=1, cpus=16, ram=96,
           adapter="full", committee=None, pool_sizes=None, proof_bytes=None, series_proof_bytes=1<<30, series_committee=5, extend=None):
    extend=[] if extend is None else extend
    check(type(extend) is list and all(type(k) is int and a<k<=2*a
          for a,k in zip((RUNGS[-1],*extend),extend)), 'extensions must strictly increase by at most 2x')
    native = n if native is None else native
    a = layout(n, native, native if native_signers is None else native_signers, SYSTEMS[0], adapter)
    b = layout(n, eth, eth_signers, SYSTEMS[1])
    check(type(cpus) is type(ram) is int and cpus > 0 and ram > 0, 'allocation')
    limits = dict(logical_cpus=cpus, memory=ram*GIB, swap=0, quota='max',
                  min_available_outside_budget=16*GIB, min_free=50*GIB,
                  growth=32*GIB, stop_free=12*GIB, writes=256*GIB, tx=128*GIB)
    issues = operations.assess(n,native,eth,a['signer_processes'],eth_signers,adapter)
    pools = [n] if pool_sizes is None else pool_sizes
    check(isinstance(pools,list) and all(type(x) is int and x>0 for x in pools) and sum(pools)==n,
          'pool sizes must partition eligible identities')
    size = (5 if adapter=='rotating' else n) if committee is None else committee
    check(type(size) is int and size>0,'committee must be positive')
    layout_start=len(issues)
    if len(pools)!=1:
        issues.append('multi-pool workload ingress unavailable. Cross-pool replay only')
    if adapter=='rotating':
        if not 5<=size<=13:
            issues.append('rotating expansion requires 5..13 seats under the installed dynamic policy')
        if n < size+4:
            issues.append(f'epoch 2 requires four identities disjoint from the {size} outgoing seats')
        if proof_bytes is None:
            issues.append('rotating adapter requires an explicit prospective shared proof reservation')
    elif size!=n:
        issues.append('full committee must equal the enrolled population')
    if proof_bytes is not None:
        check(type(proof_bytes) is int and 0<proof_bytes<limits['growth'],'proof reservation or SSD envelope')
        if adapter=='full':
            issues.append('component peer has no separate shared proof reservation option')
    if len(issues)>layout_start:
        a['implemented']=False
    check(type(series_proof_bytes) is int and 0<series_proof_bytes<limits['growth'] and
          type(series_committee) is int and 5<=series_committee<=13,'prospective series envelope')
    topology=dict(adapter=adapter,committee=size,pool_sizes=pools,proof_bytes=proof_bytes,
                  pool_count=len(pools),operator_domains=1,founding=4 if adapter=='rotating' else n,
                  eligibility='single-pool-coverage' if adapter=='rotating' else 'full',
                  batch_pages=False)
    issues+=[] if n in (*RUNGS,*extend) else ['unregistered milestone. Register the extension in the initial plan']
    return dict(schema=VERSION, n=n,topology=topology,holds=issues,
                series=[dict(n=k,adapter='full' if k<=37 else 'rotating',
                             committee=k if k<=37 else series_committee,
                             proof_bytes=None if k<=37 else series_proof_bytes) for k in (*RUNGS[1:],*extend)],extend=extend, purpose='unscored calibration' if n==7 else 'supported layouts',
                builds=BUILDS, layouts=[a,b], comparison=classification(a,b), limits=limits,
                policy=dict(service_s=256, idle_s=64, smoke_s=64, drain_s=300, repeats=3,
                            deadline_s=ladder.DEADLINES, require_all_duties=True, max_meter_gap_s=2,
                            fresh_genesis=True, max_phase_slip_s=1, no_late=True, no_residual=True,
                            backlog_sample_s=64, max_growth_last_window=0,
                            max_background_busy_pct=5,max_io_pressure_pct=2,
                            refund_credit=False, consecutive=True, one_arm_at_a_time=True))


def validate(cfg):
    a, b = cfg['layouts']
    t=cfg['topology']
    m, rem = divmod(cfg['limits']['memory'], GIB)
    check(not rem and encode(cfg) == encode(config(cfg['n'], a['stacks'], b['stacks'],
          a['signer_processes'], b['signer_processes'], cfg['limits']['logical_cpus'], m, t['adapter'],
          t['committee'], t['pool_sizes'], t['proof_bytes'],
          cfg['series'][-1]['proof_bytes'],cfg['series'][-1]['committee'],cfg['extend'])),
          'configuration drift')


def offers(kind, repeat):
    check(kind in WORK and type(repeat) is int and 0 <= repeat <= 3, 'case')
    if repeat == 0:
        return ladder.schedule(kind, 1, pilot=True)
    # Fixed U1 rates, four consecutive 64 s epochs. Keep the U1 prefix unchanged.
    return [r for r in ladder.schedule(kind, repeat) if r['due_ns'] < 256*NS]


def programme(cfg):
    validate(cfg)
    for rep in range(1 if cfg['n']==7 else 4):
        for pos, kind in enumerate(WORK):
            rows = offers(kind, rep)
            for arm in SYSTEMS[::-1 if (rep+pos)%2 else 1]:
                yield dict(arm=arm, kind=kind, repeat=rep,
                           interval_s=64 if not rep else 256,
                           schedule=pin(rows), offered=len(rows),
                           category='smoke' if not rep else 'control' if kind=='refund' else 'diagnostic')


def freeze(cfg):
    return dict(config=cfg, sources=sources(), cells=list(programme(cfg)),
                score_eligible=False, observed_identities=None)


def plan_entry(frozen, index):
    check(encode(frozen)==encode(freeze(frozen['config'])), 'changed source, build or schedule')
    check(type(index) is int and 0 <= index < len(frozen['cells']), 'invalid attempt')
    return frozen['cells'][index]


def binding(cfg, cell, roster, chain, pids):
    """The roster is ordered from genesis, bound to the installed process map before offers."""
    spec = cfg['layouts'][SYSTEMS.index(cell['arm'])]
    n = len(roster)
    check(spec['implemented'] and n == spec['identities'] == len(set(roster)), 'roster mismatch')
    check(all(type(k) is str and k for k in roster) and chain, 'empty identity')
    expected = n if cell['arm']=='sovereign' else 3
    check(len(pids)==len(set(pids))==expected and all(type(p) is int and p>0 for p in pids),
          'process mismatch')
    return dict(config=pin(cfg), cell=cell, chain=chain, members=roster, pids=pids,
                layout=spec, active_observed=None)


def ensure_serial(history, plan):
    chains = set()
    end = 0
    for i, record in enumerate(history):
        check(record['plan']==pin(plan) and record['cell']==plan['cells'][i], 'arm order')
        check(record['start']>end and record['end']>record['start'], 'overlapping arms')
        check(record['chain'] and record['chain'] not in chains, 'history reuse')
        check(record['host']==history[0]['host'], 'resource or machine drift')
        check(record['qualification']=='verified' and record['active']==plan['config']['n'],
              'prior arm incomplete')
        chains.add(record['chain'])
        end = record['end']
    return len(history)


def advance(prior, next_n, extend=()):
    series=(*RUNGS,*extend)
    check(next_n in series[2:] and prior['n']==series[series.index(next_n)-1], 'skipped rung')
    check(prior['complete'] and prior['verified_arms']==24 and
          prior['verified_repeats']==3 and prior['replay_verified'], 'prior rung HOLD')
    if next_n >= 1024:
        check(prior['headroom_ok'] is True, 'exploratory headroom HOLD')
