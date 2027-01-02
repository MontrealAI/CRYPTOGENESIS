"""Replay a fixed-job headroom study from a trusted checkout and its evidence."""

from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
from platform import python_version, system
from resource import RUSAGE_SELF, getrusage
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256

from . import margin, oracle, reproduce

FREEZE = '999b48fb3e0953c3ad0e7e308337c64847cf38f5'
HERE = reproduce.HERE
PINS = {
    'margin.json': 'cf3a8075519e3b813a4f5126bbc0be042df7af13d6e8e7351e8c1fecee841e33',
    'margin.py': 'a9da6f72170ea6fee2d4a3fa1c953dbeca2be6ad95225d4cdcfc4e6563580888',
    'margin_ref.py': '342d954e1f95d837389fffd0851c4c58216564f678b8d33d36d24d715d1fe215',
    'margin_study.py': '4c636b5cf92a2f335221ccb46d3770f60b5c26d54ff84fe81b95a89ddbef5f0f',
    'field.py': '74d78073b1fd47702976e9b7f840f8e66b87f1352e08597a02237a8097be1fb2',
    'reproduce.py': '8fa9c41aa5786c2ae6551b21e5b0957b9b076acb8bea32400ae4672058bf35ca',
}
EARLIER = ('9cc873516b6a9ac5', '75e3d75fd881e594', '8c0a5a32a1dcfeda')


def digest(obj):
    return sha256(canonical(obj))


def same(actual, expected):
    if canonical(actual) != canonical(expected):
        raise ValueError('fixed-job replay disagrees with evidence')


def placements(samples, jobs, start, stop):
    """Enumerate every complete raw placement including its actual peak."""
    for job in jobs:
        n = job['duration']
        yield [(s, s + n, max(samples[s:s + n]) + job['load_watts'])
               for s in range(job['ready'], job['deadline'] - n + 1)
               if (s + n <= start or s >= stop) and None not in samples[s:s + n]]


def count(choices, limit):
    """Count complete ordered schedules by last finish, without dropping any job."""
    done = {0: 1}
    for options in choices:
        done = {b: sum(n for t, n in done.items() if t <= a) for a, b, p in options if p <= limit}
    return sum(done.values())


def weighted(choices, points, limit):
    row = [0] * 1441
    for options, weight in zip(choices, points, strict=True):
        prior = row
        row = prior.copy()
        for a, b, peak in options:
            if peak <= limit:
                row[b] = max(prior[b], prior[a] + weight)
        for b in range(1, len(row)):
            row[b] = max(row[b], row[b - 1])
    return row[-1]


def review(samples, request, result):
    old = result['parent']
    jobs = old['jobs']
    start, stop = old['start'], old['end']
    same(stop - start, request['minutes'])
    queue, points = request['queue'], request['points']
    cap = queue['import_limit_watts']
    same(weighted(placements(samples, queue['jobs'], start, stop), points, cap), old['score'])
    ids = [j['id'] for j in jobs]
    selected = [job | {'points': p} for job, p in zip(queue['jobs'], points, strict=True) if job['id'] in ids]
    same([j['id'] for j in selected], ids)
    for j, source in zip(jobs, selected, strict=True):
        same({k: j[k] for k in source}, source)
    same(sum(j['points'] for j in jobs), old['score'])
    if not jobs:
        same([result['schedule'], result['gain_watts']], [[], None])
        return
    options = list(placements(samples, jobs, start, stop))
    for key, plan in [('before_watts', jobs), ('after_watts', result['schedule'])]:
        same([j['id'] for j in plan], ids)
        if any(a['end'] > b['start'] for a, b in zip(plan, plan[1:])):
            raise ValueError('jobs overlap')
        for j, allowed in zip(plan, options, strict=True):
            if (j['start'], j['end'], cap - j['min_margin_watts']) not in allowed:
                raise ValueError('unverified job placement')
        same(min(j['min_margin_watts'] for j in plan), result[key])
    peak = result['job_peak_watts']
    same(peak, cap - result['after_watts'])
    same(result['gain_watts'], result['after_watts'] - result['before_watts'])
    if result['gain_watts'] < 0 or result['before_watts'] < 0 or not count(options, peak) or count(options, peak - 1):
        raise ValueError('invalid achieved margin or one-watt bound')
    same(weighted(options, [j['points'] for j in jobs], peak - 1), result['retained_points_at_one_watt_less'])


def replay(directory):
    wall, cpu = perf_counter_ns(), process_time_ns()
    for path, expected in {**reproduce.PINS, **{HERE / k: v for k, v in PINS.items()}}.items():
        same(sha256(path.read_bytes()), expected)
    pins = loads((reproduce.DATA / 'source-pins.json').read_bytes())
    readings = {d: reproduce._day(d, pins[d])[0] for d in oracle.DATES}
    seen = {digest(q) for h in EARLIER for i in (0, 8)
            for _, q, _, _ in oracle.cases(int(h[i:i + 8], 16))}
    same(len(seen), 108)
    results = []
    for i in (0, 8):
        seed = int(FREEZE[i:i + 8], 16)
        cases = []
        for d, queue, points, minutes in oracle.cases(seed):
            day = datetime.strptime(d, '%d/%m/%Y').date().isoformat()
            seen.add(digest(queue))
            samples = readings[d]
            raw = 'date,time,watts\n' + ''.join(
                f'{day},{t // 60:02}:{t % 60:02},{v if v is not None else ""}\n' for t, v in enumerate(samples))
            req = dict(date=day, window=dict(ready=0, deadline=1440), proposed_start=720,
                       queue=queue, minutes=minutes, points=list(points))
            record = margin.analyze(raw.encode('ascii'), req)
            review(samples, req, record)
            old = record['parent']
            delays = [b['start'] - a['start'] for a, b in zip(old['jobs'], record['schedule'], strict=True)]
            cases.append(dict(answer=digest(record), request_sha256=digest(req), queue=digest(queue),
                              admitted=len(delays), max_delay_minutes=max([0, *delays]), score=old['score'],
                              start=old['start'], before_watts=record['before_watts'], after_watts=record['after_watts'],
                              gain_watts=record['gain_watts']))
        same(len(cases), 18)
        gains = [c['gain_watts'] for c in cases if c['admitted']]
        wins = sum(g > 0 for g in gains)
        results.append(dict(seed=seed, decisions=cases, wins=wins, ties=len(gains) - wins,
                            empty=len(cases) - len(gains), transfer=wins > 0))
    same(len(seen), 144)
    same(results, loads(read_bounded(directory / 'manifest.json', 131072)))
    report = loads(read_bounded(directory / 'report.json', 32768))
    same([report[k] for k in ('freeze', 'protocol', 'runner', 'results', 'transfer')],
         [FREEZE, PINS['margin.json'], PINS['margin_study.py'], digest(results), all(r['transfer'] for r in results)])
    same(report['source'], {k: PINS[k] for k in ('margin.py', 'field.py', 'margin_ref.py')})
    return {'schema': 'sovereign.frontier-resilience.margin-reproduction.v1', 'freeze': FREEZE,
            'scope': 'Same-host replay, shared field decision. Independently counted fixed-job placements at both limits.',
            'manifest_sha256': digest(results), 'checker_sha256': sha256(Path(__file__).read_bytes()),
            'cohorts': [{k: v for k, v in r.items() if k != 'decisions'} for r in results],
            'system': system(), 'python': python_version(), 'max_rss_native_units': getrusage(RUSAGE_SELF).ru_maxrss,
            'wall_cpu_ns': [perf_counter_ns() - wall, process_time_ns() - cpu]}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    print(canonical(replay(parser.parse_args().directory)).decode('ascii'))
