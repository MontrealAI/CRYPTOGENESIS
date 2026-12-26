"""Complete offline decisions, with the same inputs across four implementations."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import Random
import resource
from statistics import median
from subprocess import Popen, PIPE
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from . import controls
from .inputs import convert
from .. import lifecycle, qualification, successor

HERE = Path(__file__).resolve().parent
DATA = HERE / 'inputs'
# queue, size, first arrival, spacing, minimum work, maximum work, slack,
# capacity, reserve, proposed time and duration. Four-hour choice on either side.
FAMILIES = (
    ('render', 10, 455, 35, 20, 56, 90, 1550, 180, 720, 60),
    ('train', 8, 10, 80, 45, 110, 160, 1900, 360, 360, 90),
    ('backup', 16, 900, 31, 12, 35, 60, 1050, 200, 1110, 45),
    ('build', 32, 380, 19, 5, 24, 60, 1450, 225, 660, 40),
    ('index', 20, 270, 50, 20, 55, 115, 1200, 240, 840, 75),
    ('inference', 40, 30, 32, 8, 38, 45, 1350, 280, 570, 120),
)


def digest(data):
    return sha256(data).hexdigest()


def cases(freeze):
    seen = set()
    for seed in qualification.seeds(freeze):
        for source, (_, date, _) in convert.SOURCES.items():
            rng = Random(f'{seed}.{source}')
            for family, count, offset, gap, low, high, slack, cap, r, proposed, duration in FAMILIES:
                jobs, points = [], []
                for j in range(count):
                    n = rng.randint(low, high)
                    a = max(0, min(1440 - n, offset + j * gap + rng.randint(-12, 12)))
                    b = min(1440, a + n + rng.randint(0, slack))
                    jobs.append(dict(id=f'{family}-{j+1:02d}', ready=a, deadline=b, duration=n,
                                     load_watts=rng.choice([190, 350, 475, 585, 770, 925, 1030])))
                    points.append(rng.randint(1, 40))
                queue = dict(jobs=jobs, import_limit_watts=cap)
                key = digest(canonical(queue))
                if key in seen:
                    raise ValueError('duplicate queue')
                seen.add(key)
                request = dict(date=date, minutes=duration, reserve_watts=r, proposed_start=proposed,
                               window=dict(ready=max(0, proposed - 240), deadline=min(1440, proposed + 240 + duration)),
                               queue=queue, points=points)
                yield seed, source, family, request


def effects(raw, request, result):
    samples, queue, points, reserve, (a, _, _, _) = controls._parse(raw, request)
    cap = queue['import_limit_watts']
    table = {j['id']: (j['load_watts'], p) for j, p in zip(queue['jobs'], points, strict=True)}
    new = result['recommended']
    nominal = controls.solve(raw, request | {'reserve_watts': 0}, 'sparse')
    controls.verify(raw, request | {'reserve_watts': 0}, nominal)
    old = nominal['recommended']

    def use(j):
        return max(samples[j['start']:j['end']]) + table[j['id']][0]

    def energy(jobs):
        return sum((j['end'] - j['start']) * table[j['id']][0] for j in jobs)

    exposed = sum(table[j['id']][1] for j in old['jobs'] if use(j) + reserve <= cap)
    initial = new['initial_jobs']
    moved = new['jobs']
    changes = [v['start'] - u['start'] for u, v in zip(initial, moved, strict=True)]
    if [j['id'] for j in moved] != [j['id'] for j in initial] or energy(initial) != energy(moved):
        raise ValueError('job set changed during headroom search')
    return dict(nominal_score=old['score'], nominal_exposed=exposed, nominal_start=old['start'],
                additional_points=new['score'] - exposed, proposed_gain=new['score'] - result['proposed']['score'],
                locked_gain=new['score'] - result['scores_by_start_from_ready'][old['start'] - a],
                initial_margin=cap - max(map(use, initial)) if initial else None,
                final_margin=cap - new['peak_watts'] if moved else None,
                delay_minutes=max([0, *changes]), energy_wmin=energy(moved),
                proposed_wmin=energy(result['proposed']['jobs']), nominal_wmin=energy(old['jobs']),
                background_over_cap=sum(w is not None and w > cap for w in samples))


@contextmanager
def runtime():
    with Popen(['node', str(HERE / 'observe.cjs')], stdin=PIPE, stdout=PIPE) as node:
        try:
            yield node
        finally:
            node.stdin.close()
            if node.wait(timeout=20):
                raise ValueError('JavaScript benchmark exited unsuccessfully')


def measure(node, raw, request):
    message = canonical({'csv': raw.decode('ascii'), 'request': request})
    node.stdin.write(message + b'\n')
    node.stdin.flush()
    answer = loads(node.stdout.readline())
    gold = answer['answer']
    controls.verify(raw, request, gold)
    times = {method: [] for method in controls.METHODS}
    for i in range(7):
        names = list(controls.METHODS)
        offset = i % 3
        for name in names[offset:] + names[:offset]:
            wall, cpu = perf_counter_ns(), process_time_ns()
            args = json.loads(message)
            answer_bytes = json.dumps(controls.solve(args['csv'].encode('ascii'), args['request'], name),
                                      separators=(',', ':')).encode('ascii')
            cost = [perf_counter_ns() - wall, process_time_ns() - cpu]
            lifecycle.exact(loads(answer_bytes), gold)
            times[name].append(cost)
    times['browser_js'] = answer['observations']
    return gold, times, answer['node'], answer['rss_kib']


def run(out, freeze):
    out.mkdir(parents=True, exist_ok=False)
    start, cpu = perf_counter_ns(), process_time_ns()
    eligibility = successor.verify()
    lifecycle.exact(eligibility['local_test_routes'], ['batch', 'priority', 'single'])
    inputs = {}
    for name, record in loads((DATA / 'sources.json').read_bytes()).items():
        raw = (DATA / f'{name}-raw.csv').read_bytes()
        body = convert.convert(name, raw)
        lifecycle.exact([digest(raw), digest(body)], [record['raw_sha256'], record['csv_sha256']])
        if body != (DATA / f'{name}.csv').read_bytes():
            raise ValueError('included readings differ')
        inputs[name] = body
    decisions, timings = [], []
    with runtime() as node:
        for seed, source, family, request in cases(freeze):
            raw = inputs[source]
            result, costs, version, peak = measure(node, raw, request)
            metrics = effects(raw, request, result)
            decisions.append(dict(name=family, seed=seed, source=source, request=request,
                                  result=result, metrics=metrics))
            timings.append(costs)
    if len(decisions) != 24:
        raise ValueError('missing scenario')
    for name, values in [('decisions', decisions), ('timings', timings)]:
        (out / f'{name}.json').write_bytes(json.dumps(values, sort_keys=True, separators=(',', ':')).encode() + b'\n')
    summary = dict(freeze=freeze, outcomes=len(decisions), platform=platform.system(), machine=platform.machine(),
                   python=platform.python_version(), node=version, node_rss_kib=peak,
                   python_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   files={p.name: digest(p.read_bytes()) for p in sorted(out.glob('*.json'))},
                   source={name: digest((HERE / name).read_bytes()) for name in
                           ('trial.py', 'engine.js', 'observe.cjs', 'controls.py', 'protocol.json', 'inputs/sources.json')},
                   median_ns={k: [int(median(v[i] for row in timings for v in row[k]))
                                  for i in range(2)] for k in timings[0]},
                   wall_cpu_ns=[perf_counter_ns() - start, process_time_ns() - cpu],
                   child_cpu_ns=int(sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]) * 1e9))
    (out / 'summary.json').write_bytes(canonical(summary) + b'\n')
    return summary


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('freeze')
    args = parser.parse_args()
    print(canonical(run(args.output, args.freeze)).decode('ascii'))
