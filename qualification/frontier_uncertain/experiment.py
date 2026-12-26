"""Precommit untouched forecast and schedule decisions before joining observations."""

from argparse import ArgumentParser
from contextlib import contextmanager
from itertools import product
import json
from math import comb
from pathlib import Path
from subprocess import PIPE, Popen

from qualification.frontier_trace import audit, trial
from qualification.frontier_trace.trial import digest, encode, read, require, write
from . import data


HERE = Path(__file__).resolve().parent
FOLDER = trial.ROOT / 'evidence' / 'frontier-uncertain'
REGISTRATION = '3ec7bdf160a6c9a9f9b728fddc45a806b325b5fb'
CORE = '4fb6e6bcb17e6087b077b514c2250ab5846bdd41'
METHODS = trial.METHODS + ['direct', 'neighbor', 'cautious', 'guard']
ALL = METHODS + ['idle']
MODELS = ['simple', 'series', 'calibrated', 'neighbor']
CAD = 3_600_000_000_000_000
GROUPS = dict(A=range(70, 112), B=range(112, 154))


def pins():
    source = [HERE / n for n in ('protocol.json', 'SCOPE.md', 'experiment.py', 'data.py',
                                 'forecast.js', 'advisor.js', 'worker.cjs', 'MODEL.md')]
    source += [trial.HERE / n for n in ('policy.js', 'trial.py', 'audit.py', 'extract.py', 'meters.py')]
    source += [HERE.parent / 'frontier_resilience/desk/engine.js']
    source += list(data.DATA.glob('*.csv')) + [data.DATA / 'provenance.json']
    return {p.relative_to(trial.ROOT).as_posix(): digest(p.read_bytes()) for p in source}


@contextmanager
def worker(role):
    with Popen(['node', str(HERE / 'worker.cjs'), role], stdin=PIPE, stdout=PIPE) as proc:
        def ask(q):
            proc.stdin.write(encode(q) + b'\n')
            proc.stdin.flush()
            line = proc.stdout.readline()
            require(line, 'closed worker')
            return json.loads(line)
        try:
            yield ask
        finally:
            proc.stdin.close()
            require(proc.wait(timeout=60) == 0, 'failed worker')


def packets():
    source = data.load()
    with worker('plan') as ask:
        for i, d in enumerate(data.DAYS):
            q = data.request(source, d)
            result = ask(q)
            offset = i % len(METHODS)
            require([x['method'] for x in result['results']] == METHODS[offset:] + METHODS[:offset])
            require(all(r['cpu_ns'] >= 0 and r['wall_ns'] > 0 for r in result['results']))
            require([r[0] for r in result['jobs']] == [j[0] for j in source.offers[d]])
            yield dict(d=d, request_sha256=digest(encode(q)), **result)


def filename(week):
    return f'week-{week:02}.json'


def plan(folder):
    folder.mkdir(exist_ok=False, parents=True)
    start = trial.clock()
    hashes, block = {}, []
    for record in packets():
        block.append(record)
        if len(block) == 7:
            name = filename(len(hashes)+1)
            write(folder/name, block)
            hashes[name] = digest((folder/name).read_bytes())
            block = []
    require(len(hashes) == 12 and not block)
    seal = dict(registration=REGISTRATION, core=CORE, files=pins(), weeks=hashes,
                node=record['node'], schedules=len(data.DAYS)*len(METHODS), cost=trial.usage(start))
    write(folder/'seal.json', seal)
    return dict(seal_sha256=digest((folder/'seal.json').read_bytes()), cost=seal['cost'])


def sealed(folder, reproduce=False):
    seal = read(folder/'seal.json')
    require(seal['registration'] == REGISTRATION and seal['core'] == CORE)
    require(seal['files'] == pins() and seal['schedules'] == 840, 'source changed')
    require(set(seal['weeks']) == {filename(k) for k in range(1, 13)})
    records = []
    for name, expected in sorted(seal['weeks'].items()):
        require(digest((folder/name).read_bytes()) == expected, 'changed decision')
        records.extend(read(folder/name))
    require([r['d'] for r in records] == list(data.DAYS))
    if reproduce:
        for saved, new in zip(records, packets(), strict=True):
            new['node'] = saved['node']
            for x, y in zip(saved['results'], new['results'], strict=True):
                for field in ('wall_ns', 'cpu_ns'):
                    y[field] = x[field]
            require(encode(saved) == encode(new), 'different prediction, decision or report')
    return records


def metrics(pairs):
    """Accumulate unrounded errors. Divide by n (or 10*n for pinball)."""
    return dict(n=len(pairs), covered=sum(a <= h for a, _, h in pairs),
                absolute=sum(abs(a-m) for a, m, _ in pairs),
                pinball10=sum(9*(a-h) if a > h else h-a for a, _, h in pairs),
                width=sum(h-m for _, m, h in pairs))


def predictions(packets_with_targets):
    results = {}
    for k, model in enumerate(MODELS):
        seconds, watts, meter = [], [], []
        squared = 0
        for packet, observed, target in packets_with_targets:
            for row in packet['jobs']:
                t, w, s, _ = observed[row[0]]
                pt, pw, success, ht, hw = row[1+k]
                seconds.append((t, pt, ht))
                watts.append((w, pw, hw))
                squared += (1000*int(s == 1)-success)**2
            for obs, forecasts in zip(target[48:96], packet['meter'], strict=True):
                meter.append((obs, *forecasts[k]))
        results[model] = dict(runtime=metrics(seconds), power=metrics(watts),
                              demand=metrics(meter), brier_millionths_sum=squared)
    return results


def account(plan, actual, meter, cap):
    m = audit.score(plan, actual, meter, cap)
    net = audit.money(m, 15, 50, 100, 20) - 3_600_000*5*(plan['stop'] != 720)
    return dict(metrics=m, net=net)


def price(row, value=100, tariff=15, peak=50, move=5):
    """1 CAD = 3.6e15 units. At C$1/h + 0.1 kW, each ns costs 1000 + tariff units."""
    base = audit.money(row['metrics'], tariff, peak, value, 20)
    nominal = base - 3_600_000*move*(row['stop'] != 720)
    return nominal*10_000_000 - row['wall_ns']*(1000+tariff)


def total(rows, cap):
    ms = [r['metrics'] for r in rows]
    additive = {k: sum(m[k] for m in ms) for k in ms[0] if k not in ('peak', 'active_peak', 'base_peak')}
    active = max(m['active_peak'] for m in ms)
    times = sorted(r['wall_ns'] for r in rows)
    return dict(**additive, offered=sum(r['offered'] for r in rows), peak=max(m['peak'] for m in ms),
                active_peak=active, margin=cap-active if active else None,
                active_over_days=sum(m['excess_s'] > 0 for m in ms),
                incremental_peak_sum=sum(m['peak']-m['base_peak'] for m in ms),
                moved=sum(r['stop'] != 720 for r in rows),
                move_minutes=sum(abs(r['stop']-720) for r in rows),
                cpu_ns=sum(r['cpu_ns'] for r in rows), wall_ns=sum(times),
                median_wall_ns=(times[20]+times[21])//2, max_wall_ns=times[-1],
                after_compute=sum(price(r) for r in rows))


def compare(guard, other, weeks):
    delta = {k: guard[k]-other[k] for k in ('after_compute', 'clean', 'excess_s',
                                             'added_over_s', 'active_over_days', 'peak')}
    wins = sum(x > 0 for x in weeks)
    losses = sum(x < 0 for x in weeks)
    n = wins + losses
    tail = sum(comb(n, i) for i in range(wins, n+1))
    weekly = dict(wins=wins, losses=losses, ties=len(weeks)-n, deltas=weeks,
                  tail_numerator=tail, tail_denominator=2**n)
    checks = dict(higher_net=delta['after_compute'] > 0, clean=delta['clean'] >= 0,
                  active_seconds=delta['excess_s'] <= 0, added_seconds=delta['added_over_s'] <= 0,
                  active_days=delta['active_over_days'] <= 0, peak=delta['peak'] <= 0,
                  weekly=20*tail < 2**n)
    return dict(delta=delta, weeks=weekly, checks=checks, gate=all(checks.values()))


def cohort(rows, cap, targets):
    by = {m: [r for r in rows if r['method'] == m] for m in ALL}
    require(all(len(group) == 42 for group in by.values()))
    totals = {m: total(g, cap) for m, g in by.items()}
    others = [m for m in ALL if m != 'guard']
    best = max(others, key=lambda m: totals[m]['after_compute'])
    weekly = [sum(r['net']-s['net'] for r, s in zip(by['guard'][i:i+7], by[best][i:i+7], strict=True))
              for i in range(0, 42, 7)]
    grid = []
    for v, t, k, fee in [*product((25, 100, 300), (5, 15, 40), (0, 50, 200), (5,)), (100, 15, 50, 0)]:
        costs = {m: sum(price(r, v, t, k, fee) for r in group) for m, group in by.items()}
        winner = max(others, key=costs.get)
        grid.append(dict(value=v, tariff=t, peak=k, move=fee, after_compute=costs, best=winner,
                         delta=costs['guard']-costs[winner]))
    return dict(best=best, cap=cap, totals=totals, predictions=predictions(targets), prices=grid,
                **compare(totals['guard'], totals[best], weekly))


def evaluate(folder, reproduce=False):
    records = sealed(folder, reproduce)
    source, rows, targets = data.load(), [], {}
    with worker('score') as ask:
        for packet in records:
            d = packet['d']
            q = data.request(source, d)
            require(digest(encode(q)) == packet['request_sha256'])
            actual, meter = data.outcome(source, d)
            require([r[0] for r in packet['jobs']] == list(actual) and len(meter) == 144)
            targets[d] = (packet, actual, meter)
            idle = dict(method='idle', kind='idle', jobs=[], stop=720, wall_ns=0, cpu_ns=0)
            plans = {p['method']: p for p in packet['results']}
            require(len(packet['results']) == len(plans) and set(plans) == set(METHODS))
            require(plans['retained']['stop'] == plans['locked']['stop'])
            require(all(plans[m]['stop'] == 720 for m in ('proposal', 'direct', 'neighbor', 'cautious')))
            ordered = [plans[k] for k in METHODS]+[idle]
            checked = ask(dict(plans=ordered, actual=actual, meter=meter, cap=q['cap']))
            for p, js in zip(ordered, checked, strict=True):
                result = account(p, actual, meter, q['cap'])
                require(encode(js) == encode(result), 'accounting mismatch')
                metadata = {k:p[k] for k in ('method', 'kind', 'stop', 'wall_ns', 'cpu_ns')}
                rows.append(dict(d=d, offered=len(actual), **metadata, **result))
    cohorts = {k: cohort([r for r in rows if r['d'] in days], data.request(source, days.start)['cap'],
                         [targets[d] for d in days]) for k, days in GROUPS.items()}
    return rows, dict(cohorts=cohorts, gate=all(g['gate'] for g in cohorts.values()),
                      seal_sha256=digest((folder/'seal.json').read_bytes()), rows_sha256=digest(encode(rows)+b'\n'))


def run(mode, folder=FOLDER, output=None):
    if mode == 'plan':
        return plan(output)
    start = trial.clock()
    rows, report = evaluate(folder, mode == 'reproduce')
    if mode == 'score':
        output.mkdir(exist_ok=False, parents=True)
        write(output/'rows.json', rows)
        write(output/'summary.json', report)
        write(output/'cost.json', trial.usage(start))
    else:
        for key, obj in [('rows', rows), ('summary', report)]:
            require(encode(read(folder/(key+'.json'))) == encode(obj), 'recorded results changed')
    return dict(status='PASS', gate=report['gate'], schedules=840, rows=len(rows),
                summary_sha256=digest(encode(report)+b'\n'), rows_sha256=report['rows_sha256'])


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest='mode', required=True)
    for mode in ('plan', 'score', 'verify', 'reproduce'):
        sub = cmd.add_parser(mode)
        if mode in ('plan', 'score'):
            sub.add_argument('output', type=Path)
        if mode != 'plan':
            sub.add_argument('--folder', type=Path, default=FOLDER)
    print(encode(run(**vars(parser.parse_args()))).decode('ascii'))
