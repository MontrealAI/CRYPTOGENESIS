"""Prospective exactness and resource tests for the FRONTIER scheduling successor."""

from functools import partial
from gc import collect
from hashlib import sha256
from itertools import batched
from pathlib import Path
import platform
import re
import resource
from time import perf_counter_ns, process_time_ns
import tracemalloc

from cryptogenesis.codec import canonical, loads
from qualification import frontier_dispatch as dispatch

from . import alternatives, audit, batch, benchmark, campaign, lifecycle, oracle, solver, sparse, study, transfer

PROTOCOL = '1fd146d41a8ca9aa475bc8942a5d513404778ba7e4a1e141fd5b325272636bd0'
SINGLE = {'candidate': sparse.solve, 'original': solver.solve, 'dense': alternatives.conventional,
          'packed': alternatives.assisted}
BATCH = {'candidate': sparse.solve_many, 'original_shared': batch.durations.solve_many,
         'original_repeated': batch.repeated, 'dense_shared': batch.batch_controls.conventional_many,
         'packed_shared': batch.batch_controls.assisted_many}
METHODS = {'priority': SINGLE, 'single': SINGLE, 'batch': BATCH}
PRIOR = (*lifecycle.SEEDS, *transfer.SEEDS)


def seeds(freeze):
    if not re.fullmatch('[0-9a-f]{40}', freeze):
        raise ValueError('expected a frozen commit')
    return tuple(int(freeze[i:i + 8], 16) for i in (0, 8))


def fingerprint(queue):
    return sha256(canonical(queue)).hexdigest()


def check_scope(freeze):
    policy = loads(dispatch.parent._read_pin(lifecycle.HERE / 'successor.json', PROTOCOL))
    lifecycle.exact(policy['controls'], {k: list(v)[1:] for k, v in METHODS.items()})
    audit.published()
    for key, root in [('parent_study', audit.ROOT), ('parent_transfer', audit.ROOT / 'transfer')]:
        lifecycle.exact(policy[key], fingerprint(audit.load(root / 'manifest.json')))
    seen = set()
    for seed in (*PRIOR, *seeds(freeze)):
        tasks = list(oracle.cases(seed))
        hashes = {fingerprint(queue) for _, queue, _, _ in tasks}
        if len(hashes) != 18 or len(tasks) != 18 or seen.intersection(hashes):
            raise ValueError('missing or repeated workload')
        seen.update(hashes)


def measure(stage, args, expected, reverse):
    if tracemalloc.is_tracing():
        raise RuntimeError('use a process without existing allocation tracing')
    check = batch.check if stage == 'batch' else benchmark._check
    actions = {key: partial(fn, *args) for key, fn in METHODS[stage].items()}
    names = list(actions)
    if reverse:
        names.reverse()
    data = {name: {'ns': []} for name in names}
    for _ in range(3):
        for i in range(len(names)):
            for name in names[i:] + names[:i]:
                actual, cost = dispatch.observed(actions[name])
                check(actual, expected, name)
                data[name]['ns'].append(cost)
    for name, action in actions.items():
        collect()
        tracemalloc.start()
        try:
            actual = action()
            data[name]['peak_bytes'] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        check(actual, expected, name)
    return data


def twice_median(values):
    ordered = sorted(values)
    n = len(ordered)
    return ordered[(n - 1) // 2] + ordered[n // 2]


def summarize(rows):
    """No averaging across stages, cohorts, clocks, controls or repeat runs."""
    if len(rows) != 18 or any(set(r) != METHODS.keys() for r in rows):
        raise ValueError('incomplete study')
    report = {}
    for stage, methods in METHODS.items():
        mids = {name: [] for name in methods}
        for case in rows:
            if set(case[stage]) != methods.keys():
                raise ValueError('missing comparison')
            for name, entry in case[stage].items():
                pairs = entry['ns']
                if (len(pairs) != len(methods) * 3 or type(entry['peak_bytes']) is not int
                        or entry['peak_bytes'] < 1 or any(len(pair) != 2 or
                        any(type(n) is not int or n <= 0 for n in pair) for pair in pairs)):
                    raise ValueError('invalid measurement')
                mids[name].append(list(map(twice_median, zip(*pairs))))
        totals = {k: list(map(sum, zip(*v))) for k, v in mids.items()}
        losses = {k: [[i for i, pair in enumerate(v) if pair[j] < mids['candidate'][i][j]]
                      for j in (0, 1)] for k, v in mids.items() if k != 'candidate'}
        report[stage] = {
            'twice_sum_of_medians_ns': totals,
            'peak_bytes': {name: max(r[stage][name]['peak_bytes'] for r in rows) for name in methods},
            'losses_wall_cpu': losses,
            'pass': all(10 * totals['candidate'][j] <= 9 * totals[k][j] for k in losses for j in (0, 1))}
    return report


def objectives(trio, outputs, profiles, samples):
    """Independently check common choices, every selected witness and the noon policy."""
    common = []
    for m, answers in zip(batch.LENGTHS, zip(*outputs, strict=True), strict=True):
        worst, total, start = solver.recurring(answers)
        losses = [[base - v for v in curve] for base, curve in answers]
        choices = [(max(row), sum(row), t) for t, row in enumerate(zip(*losses, strict=True))]
        if min(choices) != (worst, total, start):
            raise ValueError('common time is not optimal')
        for (day, queue, points, _), (_, curve) in zip(trio, answers, strict=True):
            study.witness(profiles[day], samples[day], queue, points, curve[start], start, m)
        common.append([worst, total, start, choices[720][0]])
    return common


def cohort(profiles, samples, seed, mode):
    results, records, timings, common = sha256(), [], [], []
    for trio in batched(oracle.cases(seed), 3):
        outputs = []
        for day, queue, points, m in trio:
            profile, raw = profiles[day], samples[day]
            solver.validate(profile, queue, points, m)
            expected = tuple(oracle.optimum(raw, queue, points, n) for n in batch.LENGTHS)
            for answer in expected:
                results.update(canonical(study.result_record(answer)) + b'\n')
            single = expected[batch.LENGTHS.index(m)]
            targets = {'priority': (0, (single[0], ())), 'single': (m, single), 'batch': (batch.LENGTHS, expected)}
            costs = {}
            for stage, (duration, gold) in targets.items():
                args = (profile, queue, points, duration)
                if mode in ('primary', 'repeat'):
                    costs[stage] = measure(stage, args, gold, mode == 'repeat')
                else:
                    check = batch.check if stage == 'batch' else benchmark._check
                    for name, fn in METHODS[stage].items():
                        check(fn(*args), gold, name)
            if costs:
                timings.append(costs)
            outputs.append(expected)
            base = single[0]
            study.witness(profile, raw, queue, points, base)
            previous = study.count_first(profile, raw, queue, points)
            if base < previous:
                raise ValueError('priority regression')
            records.append([fingerprint(queue), previous, base])
        common.append(objectives(trio, outputs, profiles, samples))
    gains = [g[batch.LENGTHS.index(m)] for g, (_, m, *_) in zip(common, oracle.STRATA, strict=True)]
    improved = any(c < b for _, c, b in records) and any(x[0] < x[3] for x in gains)
    return {'seed': seed, 'results_sha256': results.hexdigest(), 'cases': records, 'common': common,
            'planning_gain': improved}, timings


def run(root, freeze, mode):
    if mode not in ('primary', 'repeat', 'replay', 'regression'):
        raise ValueError('invalid mode')
    start, cpu = perf_counter_ns(), process_time_ns()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        check_scope(freeze)
        profiles, samples, setup = study.load()
        manifest, decisions = [], []
        for seed in PRIOR if mode == 'regression' else seeds(freeze):
            result, timings = cohort(profiles, samples, seed, mode)
            manifest.append(result)
            if timings:
                summary = summarize(timings)
                decisions.append({k: v['pass'] for k, v in summary.items()})
                campaign.write(root / f'{seed}.json', {'seed': seed, 'mode': mode, 'rows': timings, 'summary': summary})
            if mode == 'regression':
                old = audit.load(transfer.EVIDENCE / 'transfer/manifest.json')
                expected = next(c for c in old['fresh'] + old['regression'] if c['seed'] == seed)
                lifecycle.exact(expected['results_sha256'], result['results_sha256'])
                lifecycle.exact(expected['recurring'], [[x[:3] for x in g] for g in result['common']])
        campaign.write(root / 'manifest.json', manifest)
        result = {'mode': mode, 'freeze': freeze, 'protocol': PROTOCOL, 'results': fingerprint(manifest),
                  'candidate': sha256(Path(sparse.__file__).read_bytes()).hexdigest(),
                  'runner': sha256(Path(__file__).read_bytes()).hexdigest(), 'setup': setup, 'gates': decisions,
                  'runtime': [platform.system(), platform.machine(), platform.python_version()],
                  'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                                    (1024 if platform.system() == 'Linux' else 1),
                  'wall_cpu_ns': [perf_counter_ns() - start, process_time_ns() - cpu]}
        campaign.write(root / 'report.json', result)
        return result
    except Exception as exc:
        campaign.write(root / 'refusal.json', {'mode': mode, 'type': type(exc).__name__,
                                              'message': str(exc)[:512].encode('ascii', 'replace').decode()})
        raise
