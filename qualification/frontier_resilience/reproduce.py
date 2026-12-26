"""Replay the frozen cohorts with a separate CSV reader and raw-row optimum."""

import csv
from decimal import Decimal
from gzip import open as open_gzip
from hashlib import sha256
from pathlib import Path
from platform import python_version, system
from resource import getrusage, RUSAGE_SELF
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from qualification import frontier_dispatch
from qualification.frontier_resilience import alternatives, oracle, solver


FREEZE = '9cc873516b6a9ac55675aa6bf2827fab14700ef1'
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'frontier_capture_inputs'
PINS = {
    HERE / 'solver.py': '0965b2d38ecbcf20f8264bce32e3d8135c8afed5fd17fc1d07fd5f5bdc5d2af3',
    HERE / 'oracle.py': '3506c9181fe9d1a44dcf954fb17a127718789c09180947c33e6369bee59a5bc4',
    HERE / 'alternatives.py': 'f4944c7d02158ddce2d813305d6e59d15c6079a5a37e65fca86f251caec5b309',
    HERE / 'protocol.json': '807674d923a1253b4e1e971348b21ffebe7b9a5e505a0c4e4d4e0ee398a6ea20',
    HERE.parent / 'frontier_dispatch.py': '8adfc8d69cbefe6b9ce57b0f1bd646d5855ab538ccca1ded8f51ef6de0b635e4',
    DATA / 'source-pins.json': '3ac1e3054626045435f806d680d0e09a14b407373c2c9aaef1898c2cc8308214',
}


def _day(date, digest):
    with open_gzip(DATA / (date.replace('/', '-') + '.csv.gz'), 'rb') as stream:
        raw = stream.read(131073)
    if sha256(raw).hexdigest() != digest:
        raise ValueError('raw day digest differs')
    rows = csv.reader(raw.decode('ascii').splitlines(), delimiter=';', strict=True)
    if next(rows) != ['Date', 'Time', 'Global_active_power']:
        raise ValueError('unexpected columns')
    samples = []
    for t, (day, clock, value) in enumerate(rows):
        if day != date or clock != f'{t // 60:02}:{t % 60:02}:00':
            raise ValueError('invalid timestamp')
        watts = None if value in ('', '?') else Decimal(value) * 1000
        if watts is not None and (watts < 0 or watts != int(watts)):
            raise ValueError('invalid watt precision')
        samples.append(None if watts is None else int(watts))
    if len(samples) != 1440:
        raise ValueError('incomplete day')
    masks = {limit - load: sum(1 << t for t, w in enumerate(samples) if w is not None and w <= limit - load)
             for limit in (1600, 2600, 4200) for load in (250, 500, 900)}
    return tuple(samples), masks


def _check_plan(samples, queue, points, plan, expected, start, duration):
    positions = {job['id']: i for i, job in enumerate(queue['jobs'])}
    previous = -1
    free = score = 0
    for item in plan:
        i = positions[item['id']]
        job = queue['jobs'][i]
        a, b = item['start'], item['end']
        if (i <= previous or type(a) is not int or type(b) is not int or a < max(free, job['ready'])
                or b > job['deadline'] or b - a != job['duration']
                or any(start <= t < start + duration or samples[t] is None
                       or samples[t] + job['load_watts'] > queue['import_limit_watts'] for t in range(a, b))):
            raise ValueError('illegal witness')
        previous, free, score = i, b, score + points[i]
    if score != expected:
        raise ValueError('incorrect witness score')


def _cohort(seed, days):
    results = sha256()
    cases = list(oracle.cases(seed))
    if len(cases) != 18:
        raise ValueError('incomplete cohort')
    starts = wins = base_sum = count_sum = 0
    recurring = []
    for offset in range(0, len(cases), 3):
        trio = cases[offset:offset + 3]
        answers = []
        for date, queue, points, minutes in trio:
            samples, profiles = days[date]
            solver.validate(profiles, queue, points, minutes)
            base, curve = oracle.optimum(samples, queue, points, minutes)
            if len(curve) != 1441 - minutes:
                raise ValueError('incomplete oracle curve')
            for route in (solver.solve, alternatives.conventional, alternatives.assisted):
                if (route(profiles, queue, points, 0) != (base, ())
                        or route(profiles, queue, points, minutes) != (base, curve)):
                    raise ValueError(f'{route.__name__} disagrees with raw oracle on {date}, group {offset // 3}')
            plan = solver.schedule(profiles, queue, points)
            _check_plan(samples, queue, points, plan, base, 0, 0)
            old = frontier_dispatch.plan(queue, frontier_dispatch.conventional_route(samples, queue))
            rewards = {job['id']: p for job, p in zip(queue['jobs'], points, strict=True)}
            score = sum(rewards[key] for key, _, _ in old)
            if score > base:
                raise ValueError('priority regression')
            wins += score < base
            base_sum += base
            count_sum += score
            starts += len(curve)
            answers.append((base, curve))
            results.update(canonical({'base': base, 'curve': list(curve)}) + b'\n')

        losses = [[base - v for v in curve] for base, curve in answers]
        choices = [(max(row), sum(row), t) for t, row in enumerate(zip(*losses, strict=True))]
        best = min(choices)
        if solver.recurring(answers) != best:
            raise ValueError('incorrect recurring decision')
        recurring.append({'start': best[2], 'worst': best[0], 'total': best[1], 'noon_worst': choices[720][0]})
        for (date, queue, points, minutes), (_, curve) in zip(trio, answers, strict=True):
            samples, profiles = days[date]
            plan = solver.schedule(profiles, queue, points, best[2], minutes)
            _check_plan(samples, queue, points, plan, curve[best[2]], best[2], minutes)
    return {'seed': seed, 'queues': len(cases), 'starts': starts, 'results_sha256': results.hexdigest(),
            'base_points': base_sum, 'count_first_points': count_sum, 'priority_wins': wins,
            'recurring': recurring, 'witnesses_verified': 2 * len(cases)}


def reproduce():
    wall, cpu = perf_counter_ns(), process_time_ns()
    for path, expected in PINS.items():
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f'frozen study file differs: {path.name}')
    pins = loads((DATA / 'source-pins.json').read_bytes())
    days = {date: _day(date, pins[date]) for date in oracle.DATES}
    cohorts = [_cohort(int(FREEZE[i:i + 8], 16), days) for i in (0, 8)]
    return {'schema': 'sovereign.frontier-resilience.reproduction.v1', 'freeze': FREEZE,
            'scope': 'Same-host software replay only. No external operator or commercial acceptance.',
            'checker_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'cohorts': cohorts,
            'system': system(), 'python': python_version(), 'max_rss_native_units': getrusage(RUSAGE_SELF).ru_maxrss,
            'wall_ns': perf_counter_ns() - wall, 'cpu_ns': process_time_ns() - cpu}


if __name__ == '__main__':
    print(canonical(reproduce()).decode('ascii'))
