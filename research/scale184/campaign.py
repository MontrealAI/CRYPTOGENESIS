"""Scale184 v1. No service launch, external endpoints or credentials."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'ubuntu184'))
import ladder

NS = 10**9
BLOCK = 320
PHASE = (0, 40, 56, 16, 32, 8, 24, 48)
RUNGS = (25, 64, 128, 256, 512, 1024, 2048)
KINDS = ('payment', 'job', 'refund', 'mix')
START = dict(payment=160, job=16, refund=16, mix=160)
ARMS = ('sovereign', 'ethereum')
PIN = '3d65d2e187af0c0790f342128b1c7adfbec83507'
REGISTRATION=json.loads((HERE/'registration.json').read_text())


def require(cond, message):
    if not cond:
        raise ValueError(message)


def admission():
    # No approved evidence is present in this revision. Never accept caller booleans.
    return dict(dispatch=False, scoring=False, state='ZERO-COST HOLD',
                missing=REGISTRATION['missing'])


def spec(n, kind, count, pair):
    require(type(n) is int and n in RUNGS and kind in KINDS, 'matrix')
    require(type(count) is int and count > 0 and (kind != 'mix' or count % 10 == 0), 'rate')
    require(type(pair) is int and 0 <= pair < 8, 'pair')
    rare = count // 10 if kind == 'mix' else count
    blocks = max(10, (100 + rare - 1) // rare)
    seed = sha256(f'scale184-v1/{kind}/{pair}'.encode()).hexdigest()[:16]
    return dict(n=n, kind=kind, count=count, pair=pair, seed=seed, blocks=blocks,
                phase=PHASE[pair], interval_s=BLOCK*(1+blocks)+64)


def check_spec(s):
    expected = spec(*(s[k] for k in ('n','kind','count','pair')))
    if s.get('confirmation') is True:
        expected['confirmation']=True
    require(ladder.encode(s)==ladder.encode(expected),'schedule drift')


def offers(s):
    check_spec(s)
    k, m = s['kind'], s['count']
    for i in range(m*(s['blocks']+1)):
        kind = k
        if k == 'mix':
            kind = {3:'job', 8:'refund'}.get(i % 10, 'payment')
        due = s['phase']*NS + i*BLOCK*NS//m
        yield ladder.offer(f"s{s['seed']}-{i}", kind, i, due)


def pair_plan(s):
    check_spec(s)
    rows = list(offers(s))
    order = ARMS[::-1] if (s['pair'] + KINDS.index(s['kind'])) % 2 else ARMS
    if s.get('confirmation'):
        order=order[::-1]
    return [dict(method='one' if arm=='sovereign' else 'eth', arm=arm, kind=s['kind'],
                 repeat=s, interval_s=s['interval_s'], offered=len(rows), schedule=ladder.pin(rows),
                 category='diagnostic') for arm in order]


def budget_check(s):
    # Finite TEST fixtures must never be treated as protocol saturation.
    actions = 0
    debits = {}
    for row in offers(s):
        job = row['kind'] in ('paid','refund')
        actions += {'paid':5,'refund':2}.get(row['kind'],1)
        a = row['actor']
        debits[a] = debits.get(a,0) + row['amount'] + (10 if job else 2)
    overhead = 0 if s['n']==25 else 2*s['n'] + 2*((s['n']+4)//5) + 8
    # Single sync-committee period and fixed escrow expiry are hard fixture limits.
    return dict(actions=actions, max_debit=max(debits.values()), height_bound=actions+overhead,
                fixture_hold=s['interval_s']+300>=256*64 or max(debits.values()) >= 100000 or
                (s['kind']!='payment' and actions+overhead >= 10000))


def next_load(kind, trials):
    """One arm, one fresh pair index. Only independently classified evidence enters."""
    unit = 10 if kind == 'mix' else 1
    lo = hi = None
    target = START[kind]
    for index, (attempted, result) in enumerate(trials):
        require(type(attempted) is int and target is not None and attempted == target, 'skipped or repeated step')
        if result == 'PASS':
            lo = attempted
        elif result == 'OVERLOAD':
            hi = attempted
        else:
            require(result in ('INVALID','SAFETY HOLD','COST HOLD','HOST HOLD','HARNESS HOLD'),
                    'unknown stop')
            require(len(trials) == index+1, 'continued after stop')
            return dict(low=lo, high=hi, next=None, state='LOWER BOUND' if lo and result not in ('INVALID','SAFETY HOLD') else 'HOLD', reason=result)
        if hi is None:
            target = lo*2
        elif lo is None:
            target = max(unit, (hi//(2*unit))*unit) if hi>unit else None
        elif hi-lo <= unit or 20*(hi-lo)<=lo:
            target = None
        else:
            target = ((lo+hi)//(2*unit))*unit
    return dict(low=lo, high=hi, next=target,
                state='CONTINUE' if target else 'BRACKET' if lo and hi else 'NO PASS')


def manifest():
    require(REGISTRATION['parent']==PIN and REGISTRATION['fixed']==list(RUNGS)
            and REGISTRATION['start_per_block']==START and REGISTRATION['offsets_s']==list(PHASE)
            and REGISTRATION['deadline_s']==ladder.DEADLINES and REGISTRATION['block_s']==BLOCK
            and REGISTRATION['ladder_sha256']==sha256(Path(ladder.__file__).read_bytes()).hexdigest(),
            'registration drift')
    return dict(REGISTRATION, approval=admission(),
                initial=[pair_plan(spec(n,k,START[k],i)) for n in (25,64) for k in KINDS for i in range(8)])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['manifest','schedule','preflight','dispatch'])
    p.add_argument('--n', type=int, default=25)
    p.add_argument('--work', choices=KINDS, default='payment')
    p.add_argument('--count', type=int)
    p.add_argument('--pair', type=int, default=0)
    a = p.parse_args()
    if a.mode=='manifest':
        print(ladder.encode(manifest()).decode())
    elif a.mode=='schedule':
        s = spec(a.n,a.work,START[a.work] if a.count is None else a.count,a.pair)
        print(ladder.encode(dict(arms=pair_plan(s),bounds=budget_check(s),offers=list(offers(s)))).decode())
    else:
        print(json.dumps(admission(),indent=2))
        sys.exit(3)
