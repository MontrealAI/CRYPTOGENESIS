"""Matched kernel measurements for the preregistered FRONTIER TEST study."""

from functools import partial
from gc import collect
from statistics import median
import tracemalloc

from qualification import frontier_dispatch as dispatch
from qualification.frontier_resilience import alternatives, solver


_NAMES = ('retained', 'conventional', 'assisted')
_REPETITIONS = 9


def _check(result, expected, label):
    if (result != expected or type(result) is not tuple or type(result[0]) is not int
            or type(result[1]) is not tuple or any(type(point) is not int for point in result[1])):
        raise ValueError(f'{label} disagrees with the raw-row optimum')


def measure(profiles, queue, points, minutes, expected, repetitions=_REPETITIONS):
    """Time validated inputs, checking every answer outside the measured call.

    Order is ABC, BCA, CAB, repeated three times. Each route gets an extra
    untimed call after clearing Python free lists for its traced allocation
    peak. These peaks cover newly traced Python allocations, not process RSS.
    """
    if type(repetitions) is not int or repetitions != _REPETITIONS:
        raise ValueError('the frozen study requires nine repetitions')
    if (type(minutes) is not int or not 1 <= minutes <= solver.DAY
            or type(expected) is not tuple or len(expected) != 2
            or type(expected[1]) is not tuple or len(expected[1]) != solver.DAY - minutes + 1):
        raise ValueError('expected a nonempty maintenance interval and a complete oracle curve')
    _check(expected, expected, 'oracle')
    if tracemalloc.is_tracing():
        raise RuntimeError('use a fresh process without active allocation tracing')
    routes = (solver.solve, alternatives.conventional, alternatives.assisted)
    measurements = {}
    for stage, outage, target in (('g1', 0, (expected[0], ())), ('g2', minutes, expected)):
        actions = {name: partial(route, profiles, queue, points, outage)
                   for name, route in zip(_NAMES, routes, strict=True)}
        records = {name: {'ns': []} for name in _NAMES}
        for iteration in range(repetitions):
            offset = iteration % len(_NAMES)
            for name in _NAMES[offset:] + _NAMES[:offset]:
                result, costs = dispatch.observed(actions[name])
                _check(result, target, f'{stage} {name} repetition {iteration + 1}')
                records[name]['ns'].append(costs)
        for name, action in actions.items():
            collect()
            tracemalloc.start()
            try:
                result = action()
                records[name]['peak_bytes'] = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            _check(result, target, f'{stage} {name} allocation run')
        measurements[stage] = records
    return measurements


def _medians(record):
    samples = record['ns']
    if (type(samples) is not list or len(samples) != _REPETITIONS
            or any(type(pair) is not list or len(pair) != 2
                   or any(type(x) is not int or x <= 0 for x in pair) for pair in samples)
            or type(record['peak_bytes']) is not int or record['peak_bytes'] < 0):
        raise ValueError('invalid kernel measurements')
    return [median(column) for column in zip(*samples)]


def summary(measurements):
    """Apply the 10% gate independently per generation for one complete seed.

    Losses refer to zero-based case indices in the frozen generator order.
    A speed claim also requires the same gate to pass on the other seed.
    """
    if len(measurements) != 18:
        raise ValueError('expected exactly 18 cases per seed')
    report = {}
    for stage in ('g1', 'g2'):
        samples = {name: [_medians(case[stage][name]) for case in measurements] for name in _NAMES}
        sums = {name: [sum(column) for column in zip(*rows)] for name, rows in samples.items()}
        peaks = {name: max(case[stage][name]['peak_bytes'] for case in measurements) for name in _NAMES}
        losses = {}
        for name in _NAMES[1:]:
            losses[name] = {
                metric: [i for i, pair in enumerate(samples[name]) if samples['retained'][i][k] > pair[k]]
                for k, metric in enumerate(('wall', 'cpu'))
            }
        passed = all(10 * sums['retained'][k] <= 9 * sums[name][k]
                     for name in _NAMES[1:] for k in (0, 1))
        report[stage] = {'sum_of_medians_ns': sums, 'max_peak_bytes': peaks,
                         'per_task_losses': losses, 'speed_pass': passed}
    return report
