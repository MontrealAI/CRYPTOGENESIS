"""Prospective second experiment on multi-duration decisions, with matched setup."""

from functools import partial
from gc import collect
from hashlib import sha256
from itertools import batched
from statistics import median
import tracemalloc

from cryptogenesis.codec import canonical, loads
from qualification import frontier_dispatch as dispatch

from . import batch_controls, benchmark, durations, lifecycle, oracle, solver, study

TRANSFER = '7f4d6c6fd723603d66cf6ddb32e8899136424dc3351824209c94426a877a1258'
LENGTHS = (15, 30, 45, 60, 90, 120)


def repeated(profiles, queue, points, lengths):
    return tuple(solver.solve(profiles, queue, points, m) for m in lengths)


METHODS = {'shared': durations.solve_many, 'parent': repeated,
           'dense': batch_controls.conventional_many, 'packed': batch_controls.assisted_many}


def check(result, expected, name):
    if type(result) is not tuple or len(result) != len(LENGTHS):
        raise ValueError('missing batch result')
    for actual, gold in zip(result, expected, strict=True):
        benchmark._check(actual, gold, name)


def measure(profile, queue, points, expected):
    if tracemalloc.is_tracing():
        raise RuntimeError('run without existing allocation tracing')
    actions = {name: partial(fn, profile, queue, points, LENGTHS) for name, fn in METHODS.items()}
    names = list(actions)
    data = {k: {'ns': []} for k in names}
    for i in range(8):
        shift = i % len(names)
        for name in names[shift:] + names[:shift]:
            result, cost = dispatch.observed(actions[name])
            check(result, expected, name)
            data[name]['ns'].append(cost)
    for name, action in actions.items():
        collect()
        tracemalloc.start()
        try:
            result = action()
            data[name]['peak_bytes'] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        check(result, expected, name)
    return data


def summary(rows):
    if len(rows) != 18:
        raise ValueError('incomplete transfer')
    for row in rows:
        if set(row) != set(METHODS):
            raise ValueError('missing comparison')
        for record in row.values():
            if (len(record['ns']) != 8 or type(record['peak_bytes']) is not int or record['peak_bytes'] < 0
                    or any(len(pair) != 2 or any(type(x) is not int or x <= 0 for x in pair)
                           for pair in record['ns'])):
                raise ValueError('invalid transfer measurement')
    # Multiply by two before comparing to avoid rounding half nanoseconds.
    mid = {name: [[int(2 * median(col)) for col in zip(*r[name]['ns'])] for r in rows] for name in METHODS}
    sums = {name: list(map(sum, zip(*values))) for name, values in mid.items()}
    losses = {name: [[i for i, v in enumerate(mid[name]) if v[k] < mid['shared'][i][k]] for k in (0, 1)]
              for name in METHODS if name != 'shared'}
    return {'sum_of_medians_doubled_ns': sums,
            'max_peak_bytes': {n: max(r[n]['peak_bytes'] for r in rows) for n in METHODS},
            'losses_wall_cpu': losses,
            'speed_pass': all(10 * sums['shared'][k] <= 9 * sums[n][k] for n in losses for k in (0, 1))}


def evaluate(profiles, samples, seed, timed):
    results, costs = [], []
    fingerprint = sha256()
    for date, queue, points, _ in oracle.cases(seed):
        profile, rows = profiles[date], samples[date]
        solver.validate(profile, queue, points, LENGTHS[-1])
        expected = tuple(oracle.optimum(rows, queue, points, m) for m in LENGTHS)
        if timed:
            costs.append(measure(profile, queue, points, expected))
        else:
            for name, method in METHODS.items():
                check(method(profile, queue, points, LENGTHS), expected, name)
        for result in expected:
            fingerprint.update(canonical(study.result_record(result)) + b'\n')
        results.append(expected)
    common = [[list(solver.recurring(trio)) for trio in zip(*group, strict=True)]
              for group in batched(results, 3)]
    return {'seed': seed, 'results_sha256': fingerprint.hexdigest(), 'recurring': common,
            'starts': sum(len(curve) for group in results for _, curve in group)}, costs


def protocol():
    policy = loads(dispatch.parent._read_pin(lifecycle.HERE / 'transfer.json', TRANSFER))
    lifecycle.exact(policy['durations'], list(LENGTHS))
    lifecycle.exact(policy['parent_protocol'], lifecycle.PROTOCOL)
    lifecycle.discovery()
    return policy
