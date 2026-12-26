"""Replay sparse TEST results and recompute the gates from recorded samples."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import batched
from pathlib import Path
from platform import python_version, system
from resource import getrusage, RUSAGE_SELF
from statistics import median
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded
from qualification import frontier_dispatch as dispatch

from . import alternatives, batch, oracle, reproduce, reproduce_batch, solver, sparse

HERE = reproduce.HERE
ROOT = HERE.parents[1] / 'evidence' / 'frontier-resilience'
FREEZE = '8c0a5a32a1dcfeda28d2e6679ca6c8e1291b4d1b'
PINS = {
    **reproduce_batch.PINS,
    HERE / 'reproduce_batch.py': '53ac7c2c26d21fc8036ecfb0085b02376695aa5cab78c4b5fe52307c09b997c7',
    HERE / 'batch.py': '664ed17987d5cd99deb3dc0133bdd5b8b002e91db94f610acdbe857403ab949c',
    HERE / 'qualification.py': '996ec479a4384ef7b373dab912226cd388b67d17702f128d662447ec3b05acd7',
    HERE / 'sparse.py': 'b675e6a8c526c63e232915d41d86b0a4bc4c962fd14cc52fd2472e5bb829f3d9',
    HERE / 'successor.json': '1fd146d41a8ca9aa475bc8942a5d513404778ba7e4a1e141fd5b325272636bd0',
}


def read(path):
    return loads(read_bounded(path, 512 * 1024))


def digest(data):
    return sha256(canonical(data)).hexdigest()


def same(a, b):
    if canonical(a) != canonical(b):
        raise ValueError('successor replay mismatch')


def gates(path, mode, seed, controls):
    packet = read(path / f'{seed}.json')
    rows = packet['rows']
    same([packet['mode'], packet['seed'], len(rows)], [mode, seed, 18])
    summary = {}
    for stage, rivals in controls.items():
        totals, peaks, mids = {}, {}, {}
        names = ['candidate', *rivals]
        for name in names:
            mids[name], peaks[name] = [], 0
            for row in rows:
                sample = row[stage][name]
                times, peak = sample['ns'], sample['peak_bytes']
                if (set(row) != set(controls) or set(row[stage]) != set(names)
                        or type(peak) is not int or peak <= 0 or len(times) != 3 * len(names)
                        or any(len(p) != 2 or any(type(x) is not int or x <= 0 for x in p) for p in times)):
                    raise ValueError('invalid timing record')
                mids[name].append([int(2 * median(c)) for c in zip(*times)])
                peaks[name] = max(peaks[name], peak)
            totals[name] = list(map(sum, zip(*mids[name])))
        losses = {n: [[i for i in range(18) if mids[n][i][axis] < mids['candidate'][i][axis]
                       ] for axis in (0, 1)] for n in rivals}
        passed = all(totals['candidate'][k] * 10 <= min(totals[n][k] for n in rivals) * 9 for k in (0, 1))
        summary[stage] = {'twice_sum_of_medians_ns': totals, 'peak_bytes': peaks,
                          'losses_wall_cpu': losses, 'pass': passed}
    same(summary, packet['summary'])
    return {stage: result['pass'] for stage, result in summary.items()}


def cohort(seed, days):
    # The prior checker rebuilds the raw optima, dense and packed results,
    # all repeated and shared curves, common choices and schedule witnesses.
    gold = reproduce_batch._cohort(seed, days, batch.LENGTHS)
    fingerprint = sha256()
    cases, common, gains = [], [], []
    for trio, choices in zip(batched(oracle.cases(seed), 3), gold['recurring'], strict=True):
        noon = [[] for _ in batch.LENGTHS]
        for date, queue, points, m in trio:
            raw, profile = days[date]
            args = profile, queue, points
            all_scores = sparse.solve_many(*args, batch.LENGTHS)
            for (base, curve), losses in zip(all_scores, noon, strict=True):
                fingerprint.update(canonical({'base': base, 'curve': list(curve)}) + b'\n')
                losses.append(base - curve[720])
            single = all_scores[batch.LENGTHS.index(m)]
            for route in (sparse.solve, solver.solve, alternatives.conventional, alternatives.assisted):
                if route(*args, 0) != (single[0], ()) or route(*args, m) != single:
                    raise ValueError('single or priority disagreement')
            plan = solver.schedule(*args)
            reproduce._check_plan(raw, queue, points, plan, single[0], 0, 0)
            old = dispatch.plan(queue, dispatch.conventional_route(raw, queue))
            weights = {job['id']: p for job, p in zip(queue['jobs'], points, strict=True)}
            cases.append([digest(queue), sum(weights[j] for j, _, _ in old), single[0]])
        common.append([choice + [max(losses)] for choice, losses in zip(choices, noon, strict=True)])
        gains.append(common[-1][batch.LENGTHS.index(trio[0][-1])])
    same(fingerprint.hexdigest(), gold['results_sha256'])
    if any(a > b for _, a, b in cases) or any(x[0] > x[3] for x in gains):
        raise ValueError('planning regression')
    improved = any(a < b for _, a, b in cases) and any(x[0] < x[3] for x in gains)
    return {'seed': seed, 'results_sha256': fingerprint.hexdigest(), 'cases': cases,
            'common': common, 'planning_gain': improved}


def replay(root):
    wall, cpu = perf_counter_ns(), process_time_ns()
    for path, pin in PINS.items():
        same(sha256(path.read_bytes()).hexdigest(), pin)
    policy = read(HERE / 'successor.json')
    same(digest(read(ROOT / 'manifest.json')), policy['parent_study'])
    parent = read(ROOT / 'transfer/manifest.json')
    same(digest(parent), policy['parent_transfer'])
    pins = read(reproduce.DATA / 'source-pins.json')
    days = {d: reproduce._day(d, pins[d]) for d in oracle.DATES}
    seeds = [int(FREEZE[i:i + 8], 16) for i in (0, 8)]
    earlier = parent['regression'] + parent['fresh']
    results = [cohort(seed, days) for seed in seeds]
    prior = [cohort(c['seed'], days) for c in earlier]
    for old, new in zip(earlier, prior, strict=True):
        same(new['results_sha256'], old['results_sha256'])
        same([[x[:3] for x in g] for g in new['common']], old['recurring'])
    if len({c[0] for r in results + prior for c in r['cases']}) != 108 or not all(r['planning_gain'] for r in results):
        raise ValueError('workload overlap or missing improvement')
    checks = {}
    for mode in ('primary', 'repeat', 'regression'):
        folder = root / mode
        manifest = prior if mode == 'regression' else results
        source = folder / 'manifest.json'
        same(read(source if source.exists() else root / 'manifest.json'), manifest)
        report = read(folder / 'report.json')
        same([report[k] for k in ('mode', 'freeze', 'candidate', 'runner', 'protocol', 'results')],
             [mode, FREEZE, PINS[HERE / 'sparse.py'], PINS[HERE / 'qualification.py'],
              PINS[HERE / 'successor.json'], digest(manifest)])
        checks[mode] = [] if mode == 'regression' else [gates(folder, mode, s, policy['controls']) for s in seeds]
        same(report['gates'], checks[mode])
    return {'schema': 'sovereign.frontier-resilience.successor-reproduction.v1', 'freeze': FREEZE,
            'scope': 'Same-host offline replay. Timing gates recalculated from observations, no independent retiming.',
            'results': digest(results), 'regression': digest(prior), 'gates': checks,
            'cohorts': [[c['seed'], c['results_sha256']] for c in results + prior],
            'checker_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'system': system(), 'python': python_version(), 'max_rss_native_units': getrusage(RUSAGE_SELF).ru_maxrss,
            'wall_cpu_ns': [perf_counter_ns() - wall, process_time_ns() - cpu]}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=ROOT / 'successor')
    print(canonical(replay(parser.parse_args().root)).decode('ascii'))
