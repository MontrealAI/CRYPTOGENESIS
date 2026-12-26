"""Reproduce the multi-duration experiment directly from the raw readings."""

from hashlib import sha256
from itertools import batched
from pathlib import Path
from platform import python_version, system
from resource import getrusage, RUSAGE_SELF
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from qualification.frontier_resilience import batch_controls, durations, oracle, reproduce, solver


FREEZE = '75e3d75fd881e5941587ee52c0f2ccafe37e51a0'
PINS = {
    **reproduce.PINS,
    reproduce.HERE / 'transfer.json': '7f4d6c6fd723603d66cf6ddb32e8899136424dc3351824209c94426a877a1258',
    reproduce.HERE / 'reproduce.py': '8fa9c41aa5786c2ae6551b21e5b0957b9b076acb8bea32400ae4672058bf35ca',
    reproduce.HERE / 'durations.py': 'b346b0a182e6f4bbc5ec685d6dd303978829d3a8ae42f1cc5bd7ed40afb3c7ec',
    reproduce.HERE / 'batch_controls.py': '15f2f118e4ff27de13c452dab9638c7392757b5f5487197ce37fabbf1c419b7a',
}


def _cohort(seed, days, lengths):
    digest = sha256()
    starts = witnesses = 0
    recurring = []
    for group in batched(oracle.cases(seed), 3):
        if tuple(date for date, *_ in group) != oracle.DATES:
            raise ValueError('unexpected scenario group')
        answers = []
        for date, queue, points, _ in group:
            samples, profile = days[date]
            solver.validate(profile, queue, points, max(lengths))
            expected = tuple(oracle.optimum(samples, queue, points, m) for m in lengths)
            for route in (durations.solve_many, batch_controls.conventional_many, batch_controls.assisted_many):
                if route(profile, queue, points, lengths) != expected:
                    raise ValueError(f'{route.__name__} disagrees with raw oracle on {date}')
            for m, (base, curve) in zip(lengths, expected, strict=True):
                if len(curve) != 1441 - m or solver.solve(profile, queue, points, m) != (base, curve):
                    raise ValueError('single-duration result differs')
                digest.update(canonical({'base': base, 'curve': list(curve)}) + b'\n')
                starts += len(curve)
            answers.append(expected)

        common = []
        for m, trio in zip(lengths, zip(*answers, strict=True), strict=True):
            # Exhaustively rank starts from raw optima, independently of the candidate.
            losses = [[base - value for value in curve] for base, curve in trio]
            best = min((max(row), sum(row), t) for t, row in enumerate(zip(*losses, strict=True)))
            if solver.recurring(trio) != best:
                raise ValueError('incorrect common decision')
            common.append(list(best))
            for (date, queue, points, _), (_, curve) in zip(group, trio, strict=True):
                samples, profile = days[date]
                plan = solver.schedule(profile, queue, points, best[2], m)
                reproduce._check_plan(samples, queue, points, plan, curve[best[2]], best[2], m)
                witnesses += 1
        recurring.append(common)
    if len(recurring) != 6 or starts != 18 * sum(1441 - m for m in lengths):
        raise ValueError('incomplete multi-duration cohort')
    return {'seed': seed, 'results_sha256': digest.hexdigest(), 'recurring': recurring,
            'starts': starts, 'witnesses_verified': witnesses}


def replay():
    wall, cpu = perf_counter_ns(), process_time_ns()
    for path, expected in PINS.items():
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f'frozen study file differs: {path.name}')
    pins = loads((reproduce.DATA / 'source-pins.json').read_bytes())
    days = {date: reproduce._day(date, pins[date]) for date in oracle.DATES}
    lengths = tuple(loads((reproduce.HERE / 'transfer.json').read_bytes())['durations'])
    cohorts = [_cohort(int(FREEZE[i:i + 8], 16), days, lengths) for i in (0, 8)]
    return {'schema': 'sovereign.frontier-resilience.batch-reproduction.v1', 'freeze': FREEZE,
            'scope': 'Same-host software replay only. No external operator or commercial acceptance.',
            'checker_sha256': sha256(Path(__file__).read_bytes()).hexdigest(), 'cohorts': cohorts,
            'system': system(), 'python': python_version(), 'max_rss_native_units': getrusage(RUSAGE_SELF).ru_maxrss,
            'wall_ns': perf_counter_ns() - wall, 'cpu_ns': process_time_ns() - cpu}


if __name__ == '__main__':
    print(canonical(replay()).decode('ascii'))
