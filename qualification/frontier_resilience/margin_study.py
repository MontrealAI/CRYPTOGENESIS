"""Prospective transfer check using fixed recommendations from the field tool."""

from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
from platform import python_version, system
from resource import getrusage, RUSAGE_SELF
from statistics import median
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import sha256
from qualification.frontier_dispatch import observed

from . import campaign, field, lifecycle, margin, margin_ref, qualification as q, successor

PIN = 'cf3a8075519e3b813a4f5126bbc0be042df7af13d6e8e7351e8c1fecee841e33'


def measure(samples, answer, reverse):
    original = answer['parent']
    args = samples, original['jobs'], original['start'], original['end'] - original['start']
    methods = [('dp', margin.minimum), ('search', margin_ref.minimum)]
    times = {key: [] for key, _ in methods}
    for pair in range(9):
        for key, method in (methods[::-1] if (pair + reverse) % 2 else methods):
            value, cost = observed(lambda: method(*args))
            lifecycle.exact(value, answer['job_peak_watts'])
            times[key].append(cost)
    return times


def cohort(seed, samples, reverse):
    decisions, timings = [], []
    for name, queue, points, duration in q.oracle.cases(seed):
        day = datetime.strptime(name, '%d/%m/%Y').date().isoformat()
        watts = samples[name]
        raw = 'date,time,watts\n' + ''.join(
            f"{day},{field.clock(i)},{w if w is not None else ''}\n" for i, w in enumerate(watts))
        request = {'date': day, 'queue': queue, 'points': list(points), 'minutes': duration,
                   'proposed_start': 720, 'window': {'ready': 0, 'deadline': 1440}}
        answer = margin.analyze(raw.encode('ascii'), request)
        old = answer['parent']
        changed = [j['start'] - i['start'] for i, j in zip(old['jobs'], answer['schedule'], strict=True)]
        summary = {k: answer[k] for k in ('before_watts', 'after_watts', 'gain_watts', 'request_sha256')}
        decisions.append(summary | {'queue': q.fingerprint(queue), 'answer': q.fingerprint(answer),
                                    'admitted': len(changed), 'score': old['score'], 'start': old['start'],
                                    'max_delay_minutes': max([0, *changed])})
        timings.append(measure(watts, answer, reverse) if changed else {})
    gains = [d['gain_watts'] for d in decisions if d['admitted']]
    totals = {name: [sum(median(pair[i] for pair in cost[name]) for cost in timings if cost)
                     for i in range(2)] for name in ('dp', 'search')}
    if len(decisions) != 18 or any(g < 0 for g in gains):
        raise ValueError('missing workload or regression')
    wins = sum(g > 0 for g in gains)
    return ({'seed': seed, 'decisions': decisions, 'wins': wins, 'ties': len(gains) - wins,
             'empty': len(decisions) - len(gains), 'transfer': wins > 0},
            {'seed': seed, 'observations_ns': timings, 'sum_medians_ns': totals})


def run(root, freeze):
    wall, cpu = perf_counter_ns(), process_time_ns()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        q.dispatch.parent._read_pin(lifecycle.HERE / 'margin.json', PIN)
        seeds = q.seeds(freeze)
        seen = set()
        for seed in (*q.PRIOR, *q.seeds(successor.FREEZE), *seeds):
            keys = {q.fingerprint(t[1]) for t in q.oracle.cases(seed)}
            if len(keys) != 18 or keys.intersection(seen):
                raise ValueError('missing or repeated workload')
            seen.update(keys)
        _, samples, _ = q.study.load()
        data = [cohort(seed, samples, i) for i, seed in enumerate(seeds)]
        results = [r for r, _ in data]
        campaign.write(root / 'manifest.json', results)
        for _, timings in data:
            campaign.write(root / f"{timings['seed']}.json", timings)
        report = {'freeze': freeze, 'protocol': PIN, 'results': q.fingerprint(results),
                  'transfer': all(r['transfer'] for r in results), 'system': system(), 'python': python_version(),
                  'source': {f.name: sha256(f.read_bytes()) for f in
                             (Path(module.__file__) for module in (margin, margin_ref, field))},
                  'runner': sha256(Path(__file__).read_bytes()),
                  'peak_rss_native_units': getrusage(RUSAGE_SELF).ru_maxrss,
                  'wall_cpu_ns': [perf_counter_ns() - wall, process_time_ns() - cpu]}
        campaign.write(root / 'report.json', report)
        return report
    except Exception as error:
        campaign.write(root / 'refusal.json', {'type': type(error).__name__, 'reason': str(error)[:256]})
        raise


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('freeze', help='revision first freezing this experiment')
    args = parser.parse_args()
    print(canonical(run(args.directory, args.freeze)).decode('ascii'))
