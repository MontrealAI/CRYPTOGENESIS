"""Bind plans before exposing any scored day to the accounting functions."""

from argparse import ArgumentParser
from contextlib import contextmanager
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from resource import getrusage, RUSAGE_SELF, RUSAGE_CHILDREN
from subprocess import Popen, PIPE
from time import perf_counter_ns, process_time_ns

from . import audit
from .extract import provenance

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / 'data'
ARCHIVE = ROOT / 'evidence' / 'frontier-trace'
METHODS = ['shortest', 'retained', 'learned', 'proposal', 'locked', 'frontier']
METERS = '85abab5ba86b2537e0b97e3bf3caad92d9ebbff531f450e88a75f77fb2c5dfb9'
DAYS = range(28, 154)
BASE = '02618632fbd883088a8622363a72bc435e9eac03'
REGISTRATION = 'ee3933742e96c054ecf413e417ddefd9e8417b85'


def digest(raw):
    return sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def require(ok, message='inconsistent trace evidence'):
    if not ok:
        raise ValueError(message)


def write(path, obj):
    with path.open('xb') as f:
        f.write(encode(obj) + b'\n')


def read(path):
    data = path.read_bytes()
    value = json.loads(data)
    require(data == encode(value) + b'\n', 'noncanonical evidence')
    return value


def pins():
    sources = [HERE / n for n in ('policy.js', 'worker.cjs', 'trial.py', 'protocol.json',
                                     'summary.py', 'audit.py', 'extract.py', 'meters.py')]
    sources += [HERE.parent / 'frontier_resilience' / 'desk' / 'engine.js']
    sources += sorted(DATA.glob('*.csv')) + sorted(DATA.glob('*.json'))
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources}


def inputs():
    manifest = provenance()
    for name in ('offers.csv', 'outcomes.csv'):
        require(digest((DATA / name).read_bytes()) == manifest['files'][name]['sha256'])
    with (DATA / 'offers.csv').open('r', encoding='ascii') as f:
        offers = list(csv.DictReader(f))
    with (DATA / 'outcomes.csv').open('r', encoding='ascii') as f:
        labels = {r[0]: list(map(int, r[1:])) for r in list(csv.reader(f))[1:]}
    require(len(offers) == len(labels) == 3174)
    raw = (DATA / 'meters.json').read_bytes()
    require(digest(raw) == METERS)
    meters = {}
    for name, meta in json.loads(raw).items():
        raw = (DATA / (name + '.csv')).read_bytes()
        require(digest(raw) == meta['csv_sha256'])
        meters[name] = raw.decode('ascii').splitlines()[1:]
    return offers, labels, meters


def request(sources, d):
    """One time split. No scored labels enter planning, even on later days."""
    offers, labels, meters = sources
    require(d in DAYS)
    site, day = ('belgium', d) if d < 112 else ('homeh', d - 105)
    hist = ['id,cores,limit,seconds,watts,status,allocated']
    queue = ['id,cores,limit']
    for row in offers:
        arrival = int(row['submitted'])
        key = row['id']
        features = [key, row['cores'], row['limit']]
        if arrival < 27 * 86400:
            wait, seconds, watts, status, allocated = labels[key]
            if arrival + wait + seconds <= 28 * 86400:
                hist.append(','.join(features + list(map(str, (seconds, watts, status, allocated)))))
        elif arrival // 86400 == d - 1:
            queue.append(','.join(features))
    past = meters[site][(day - 7) * 144:day * 144]
    require(len(hist) == 510 and len(past) == 1008 and len(queue) <= 25)
    # Date from the calendar alone. Never read the next meter value.
    from datetime import date, timedelta
    target = (date.fromisoformat(past[-1][:10]) + timedelta(days=1)).isoformat()
    q = dict(date=target, history='\n'.join(hist) + '\n', jobs='\n'.join(queue) + '\n',
             meter='date,time,watts\n' + '\n'.join(past) + '\n', cap=2500, proposed=720,
             tariff=15, kW=50, value=100, penalty=20)
    return site, day, q


@contextmanager
def worker(mode):
    with Popen(['node', str(HERE / 'worker.cjs'), mode], stdin=PIPE, stdout=PIPE) as proc:
        def ask(value):
            proc.stdin.write(encode(value) + b'\n')
            proc.stdin.flush()
            reply = proc.stdout.readline()
            require(reply, 'worker closed without returning a result')
            return json.loads(reply)
        try:
            yield ask
        finally:
            proc.stdin.close()
            require(proc.wait(timeout=60) == 0, 'worker failed')


def clock():
    a = getrusage(RUSAGE_CHILDREN)
    return perf_counter_ns(), process_time_ns(), int((a.ru_utime + a.ru_stime) * 10**9)


def usage(t):
    elapsed = [a - b for a, b in zip(clock(), t, strict=True)]
    return dict(wall_ns=elapsed[0], python_cpu_ns=elapsed[1], child_cpu_ns=elapsed[2],
                python_peak_kib=getrusage(RUSAGE_SELF).ru_maxrss,
                child_peak_kib=getrusage(RUSAGE_CHILDREN).ru_maxrss)


def week(day):
    return f'week-{(day - 28) // 7 + 1:02}.json'


def plan(output, revision):
    require(re.fullmatch('[a-f0-9]{40}', revision) is not None)
    output.mkdir(exist_ok=False, parents=True)
    t = clock()
    sources = inputs()
    batches, hashes = [], {}
    with worker('plan') as ask:
        for d in DAYS:
            site, _, q = request(sources, d)
            response = ask(q)
            entries = response['results']
            require([r['method'] for r in entries] == [METHODS[(d-28+i) % 6] for i in range(6)])
            batches.append(dict(d=d, site=site, request_sha256=digest(encode(q)), results=entries))
            if len(batches) == 7:
                path = output / week(d)
                write(path, batches)
                hashes[path.name] = digest(path.read_bytes())
                batches = []
    receipt = dict(schema='frontier.trace.seal.v1', registration=REGISTRATION,
                   source=revision, parent=BASE, files=pins(), weeks=hashes, decisions=len(DAYS) * 6,
                   planner=response['node'], cost=usage(t))
    write(output / 'seal.json', receipt)
    return receipt


def sealed(folder):
    seal = read(folder / 'seal.json')
    require(seal['parent'] == BASE and seal['registration'] == REGISTRATION and seal['files'] == pins())
    require(seal['decisions'] == 756 and set(seal['weeks']) == set(map(week, DAYS)))
    result = []
    for name, expected in sorted(seal['weeks'].items()):
        path = folder / name
        require(digest(path.read_bytes()) == expected, 'changed plan')
        result.extend(read(path))
    require([r['d'] for r in result] == list(DAYS))
    return result


def evaluate(folder, replan=False):
    work = sealed(folder)
    source = inputs()
    rows = []
    # In replay mode the recomputation is completed before any actuals are joined.
    if replan:
        with worker('plan') as ask:
            for packet in work:
                _, _, q = request(source, packet['d'])
                regenerated = ask(q)['results']
                for x, y in zip(regenerated, packet['results'], strict=True):
                    x.pop('cpu_ns')
                    x.pop('wall_ns')
                    expected = {k: v for k, v in y.items() if k not in ('cpu_ns', 'wall_ns')}
                    require(encode(x) == encode(expected), 'regenerated report changed')
    with worker('score') as ask:
        for packet in work:
            d = packet['d']
            site, day, q = request(source, d)
            require(packet['site'] == site and digest(encode(q)) == packet['request_sha256'])
            keys = [r.split(',')[0] for r in q['jobs'].splitlines()[1:]]
            observed = {key: source[1][key][1:] for key in keys}
            readings = source[2][site][day*144:(day+1)*144]
            require(all(line.startswith(q['date'] + ',') for line in readings))
            meter = [int(line.split(',')[2]) for line in readings]
            plans = {r['method']: r for r in packet['results']}
            require(len(packet['results']) == 6 and set(plans) == set(METHODS))
            require(plans['locked']['stop'] == plans['retained']['stop'] and plans['proposal']['stop'] == 720)
            require(plans['frontier']['estimate'] >= max(r['estimate'] for r in plans.values()))
            for method in METHODS:
                r = plans[method]
                metrics = audit.score(r, observed, meter, q['cap'])
                net = audit.money(metrics, q['tariff'], q['kW'], q['value'], q['penalty'])
                check = ask(dict(record=r, actual=observed, meter=meter))
                require(encode(check) == encode(dict(metrics=metrics, net=net)), 'independent accounting disagrees')
                rows.append(dict(d=d, site=site, method=method, offered=len(keys), stop=r['stop'],
                                 wall_ns=r['wall_ns'], cpu_ns=r['cpu_ns'], metrics=metrics, net=net))
    from .summary import summarize
    return rows, summarize(rows)


def run(mode, folder, output=None):
    t = clock()
    rows, result = evaluate(folder, replan=mode == 'reproduce')
    if mode == 'score':
        output.mkdir(exist_ok=False, parents=True)
        write(output / 'rows.json', rows)
        write(output / 'summary.json', result)
        write(output / 'cost.json', usage(t))
    else:
        for name, obj in [('rows', rows), ('summary', result)]:
            require(encode(read(folder / (name + '.json'))) == encode(obj), 'results differ')
    return dict(mode=mode, status='PASS', paired=len(rows), gate=result['gate'],
                rows_sha256=digest(encode(rows) + b'\n'), summary_sha256=digest(encode(result) + b'\n'))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest='mode', required=True)
    p = cmd.add_parser('plan')
    p.add_argument('output', type=Path)
    p.add_argument('revision')
    p = cmd.add_parser('score')
    p.add_argument('output', type=Path)
    for name in ('score', 'verify', 'reproduce'):
        (p if name == 'score' else cmd.add_parser(name)).add_argument('--folder', default=ARCHIVE, type=Path)
    args = parser.parse_args()
    if args.mode == 'plan':
        result = plan(args.output, args.revision)
    else:
        result = run(args.mode, args.folder, getattr(args, 'output', None))
    print(encode(result).decode('ascii'))
