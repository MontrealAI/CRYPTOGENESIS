"""Separate Python check of the selected forecast, admission, retiming and value."""

from collections import defaultdict
import csv
from io import StringIO
from math import ceil

from qualification.frontier_resilience import margin, oracle
from qualification.frontier_resilience.desk import controls

from . import audit, trial


CONFIGS = dict(retained=(65, 50, 50), shortest=(65, 50, 50), learned=(65, 65, 65),
               buffer=(85, 80, 80), compact=(50, 50, 50), idle=(65, 50, 50))


def draw(i, k, n):
    mask = 2**32 - 1
    value = (0x9e3779b9 ^ (i+1)*2654435761 ^ (k+1)*2246822519) & mask
    value = (value ^ (value >> 16)) * 0x7feb352d & mask
    value = (value ^ (value >> 15)) * 0x846ca68b & mask
    return (value ^ (value >> 16)) % n


def parse(q):
    def read(k):
        return list(csv.DictReader(StringIO(q[k])))

    def bucket(row):
        return (int(row['cores']) - 1).bit_length(), min(2, (int(row['limit'])-1) // 60)

    all_rows, groups, broad = [], defaultdict(list), defaultdict(list)
    for row in read('history'):
        c, t = bucket(row)
        a = tuple(int(row[k]) for k in ('seconds', 'watts', 'status', 'allocated'))
        all_rows.append(a)
        groups[c, t].append(a)
        broad[c].append(a)
    pool = {}
    for job in read('jobs'):
        c, t = bucket(job)
        pool[job['id']] = next(g for g in (groups[c, t], broad[c], all_rows) if len(g) >= 8)
    readings = [int(r['watts']) for r in read('meter')]
    week = [readings[i:i+144] for i in range(0, 1008, 144)]
    return pool, week


def quant(values, percent):
    x = sorted(values)
    return x[(len(x) * percent - 1) // 100]


def witness(q, record, parsed, *, curve=False):
    """Check one chosen candidate. JS replay separately checks portfolio selection."""
    pool, week = parsed
    stop, kind = record['stop'], record['kind']
    p, w, b = CONFIGS[kind]
    forecast, items = [], []
    for key, sample in pool.items():
        n = len(sample)
        wins = sum(r[2] == 1 for r in sample)

        def runtime(percent):
            return min(480, ceil(quant((a[0] for a in sample), percent)/60))

        duration = runtime(p)
        power = quant((a[1] for a in sample), w)
        forecast.append(dict(id=key, n=n, completed=wins, minutes=duration, watts=power,
                             upperMinutes=runtime(90), upperWatts=quant((a[1] for a in sample), 90)))
        price = (wins+1)/(n+2)*(q['value']+q['penalty']) - q['penalty'] - q['tariff']*duration*power/60000
        unit = kind in ('retained', 'shortest')
        if kind == 'idle' or (not unit and price <= 0):
            continue
        points = 1 if unit else max(1, min(100, int(100*price/max(1, q['value'])+0.5)))
        job = dict(id=key, ready=480, deadline=960, duration=duration, load_watts=power)
        items.append((job, points, price / duration))
    if kind == 'shortest':
        items.sort(key=lambda x: x[0]['duration'])
    elif kind != 'retained':
        items.sort(key=lambda x: -x[2])
    if 'forecast' in record:
        trial.require(trial.encode(record['forecast']) == trial.encode(forecast), 'forecast mismatch')
    predicted = [quant(column, b) for column in zip(*week) for _ in range(10)]
    jobs = [x[0] for x in items]
    points = [x[1] for x in items]
    queue = dict(jobs=jobs, import_limit_watts=q['cap']-150)
    score, witness_jobs = controls._admissions(predicted, queue, points, stop, 60)
    if curve and jobs:
        _, scores = oracle.optimum(predicted, queue, points, 60)
        optimum = max(range(600, 841), key=lambda t: (scores[t], -abs(t-q['proposed']), -t))
        trial.require((stop, score) == (optimum, scores[optimum]), 'outage optimum mismatch')
    index = {j['id']: j for j in jobs}
    selected = [index[j['id']] for j in witness_jobs]
    peak = margin.minimum(predicted, selected, stop, 60) if selected else None
    expected = controls._raw_plan(predicted, selected, peak, stop, 60)
    trial.require(trial.encode(expected) == trial.encode(record['jobs']), 'schedule mismatch')
    if 'peak' in record:
        trial.require(peak == record['peak'])
    estimate = 0
    for i in range(14):
        actual = {key: a[draw(i, k, len(a))] for k, (key, a) in enumerate(pool.items())}
        metrics = audit.score(record, actual, week[i % 7], q['cap'])
        estimate += audit.money(metrics, q['tariff'], q['kW'], q['value'], q['penalty'])
    trial.require(estimate == record['estimate'], 'scenario estimate mismatch')
    return len(selected)


def verify(folder=trial.ARCHIVE):
    packets = trial.sealed(folder)
    inputs = trial.inputs()
    count = schedules = 0
    for row in packets:
        _, _, q = trial.request(inputs, row['d'])
        trial.require(trial.digest(trial.encode(q)) == row['request_sha256'])
        parsed = parse(q)
        for r in row['results']:
            count += witness(q, r, parsed, curve=r['method'] in ('retained', 'shortest', 'learned'))
            schedules += 1
    return dict(status='PASS', schedules=schedules, appointments=count, projections=14*schedules,
                seal_sha256=trial.digest((folder / 'seal.json').read_bytes()),
                verifier_sha256=trial.digest(trial.HERE.joinpath('verify.py').read_bytes()))


if __name__ == '__main__':
    print(trial.encode(verify()).decode('ascii'))
