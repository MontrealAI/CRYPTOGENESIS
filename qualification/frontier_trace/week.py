"""One predeclared transfer week, using the frozen six policies without tuning."""

from argparse import ArgumentParser
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO
from pathlib import Path

from cryptogenesis.research_storage import read_bounded
from . import audit, extract, meters, summary, trial, verify
from .trial import digest, encode, read, require, write

FOLDER = trial.ARCHIVE / 'transfer'
REGISTRATION = '6bca40ab52aace13f8a3e7ba78a3425cb4d044fa'
DAYS = range(154, 161)


def convert(swf, home):
    """Check the original bytes, then take the first 24 eligible rows per new day."""
    raw = read_bounded(swf, extract.MIRROR_BYTES)
    require(digest(raw) == extract.MIRROR_SHA256)
    counts, offers, actual = [0]*7, [[] for _ in DAYS], {}
    for line in raw.splitlines()[8:]:
        fields = line.split()
        i = int(fields[1]) // 86400 - 153
        cores, limit = int(fields[7]), int(fields[8])
        if not (0 <= i < 7 and 1 <= cores <= 32 and 30 <= limit <= 180):
            continue
        counts[i] += 1
        if counts[i] <= 24:
            key = 'j' + fields[0].decode('ascii')
            offers[i].append(f'{key},{cores},{limit}')
            actual[key] = [int(fields[n]) for n in (3, 18, 10, 4)]
    require(counts == [342, 373, 552, 18, 5, 11, 43] and len(actual) == 130)
    lines = meters.member('homeh', home).decode('ascii').splitlines()
    rows = csv.reader(lines[71146:71146+7*1440], strict=True)
    start = datetime(2016, 7, 29)
    measured = []
    for offset in range(0, 7*1440, 10):
        total = Decimal(0)
        for j in range(10):
            row = next(rows)
            require(row[0] == (start + timedelta(minutes=offset+j)).isoformat(sep=' '))
            value = Decimal(row[1])
            require(value.is_finite() and value >= 0)
            total += value
        watts = int((total*100).to_integral_value(rounding=ROUND_HALF_UP))
        measured.append(f'{start+timedelta(minutes=offset):%Y-%m-%d,%H:%M},{watts}')
    return dict(offers=offers, actual=actual, measured=measured)


def requests(data):
    """No forward measurements or trace outcomes are passed to the worker."""
    source = trial.inputs()
    blank = trial.request(source, 153)[2]
    past = source[2]['homeh'][-1008:]
    ids = set(source[1])
    require(len(data['measured']) == 1008 and len(data['offers']) == 7)
    for i, batch in enumerate(data['offers']):
        require(len(batch) == [24, 24, 24, 18, 5, 11, 24][i])
        for line in batch:
            key = line.split(',')[0]
            require(key not in ids)
            ids.add(key)
        yield dict(blank, jobs='id,cores,limit\n' + '\n'.join(batch) + '\n',
                   meter='date,time,watts\n' + '\n'.join(past) + '\n',
                   date=(date(2016, 7, 29) + timedelta(days=i)).isoformat())
        past = past[144:] + data['measured'][i*144:(i+1)*144]


def pins(folder):
    return dict(registration=REGISTRATION, parent=trial.pins(),
                inputs=digest((folder / 'input.json').read_bytes()),
                files={n: digest((trial.HERE / n).read_bytes())
                       for n in ('week.py', 'verify.py', 'WEEK.md')})


def plan(folder):
    start = trial.clock()
    data = read(folder / 'input.json')
    records = []
    with trial.worker('plan') as ask:
        for i, q in enumerate(requests(data)):
            r = ask(q)
            require([p['method'] for p in r['results']] == trial.METHODS[i % 6:] + trial.METHODS[:i % 6])
            records.append(dict(request_sha256=digest(encode(q)), plans=r['results']))
    return dict(**pins(folder), records=records, planner=r['node'], cost=trial.usage(start))


def screen(methods):
    a, b = (methods[k] for k in ('locked', 'retained'))
    x, y = a['totals'], b['totals']
    return dict(higher_net=a['after_compute'] > b['after_compute'],
                no_fewer_clean=x['clean'] >= y['clean'], no_more_energy=x['job_ws'] <= y['job_ws'],
                no_more_overload=x['excess_s'] <= y['excess_s'])


def score(folder, reproduce=False):
    seal = read(folder / 'seal.json')
    require(all(seal[k] == v for k, v in pins(folder).items()))
    if reproduce:
        rerun = plan(folder)
        for old, new in zip(seal['records'], rerun['records'], strict=True):
            for a, b in zip(old['plans'], new['plans'], strict=True):
                for k in ('wall_ns', 'cpu_ns'):
                    b[k] = a[k]
            require(encode(old) == encode(new), 'transfer replay changed')
    data = read(folder / 'input.json')
    results, checked, keys = {}, 0, set()
    with trial.worker('score') as ask:
        for d, q, packet in zip(DAYS, requests(data), seal['records'], strict=True):
            require(packet['request_sha256'] == digest(encode(q)))
            queue = [line.split(',')[0] for line in q['jobs'].splitlines()[1:]]
            observed = {k: data['actual'][k] for k in queue}
            keys.update(queue)
            i = d - 154
            day = data['measured'][i*144:(i+1)*144]
            require(all(line.startswith(q['date'] + ',') for line in day))
            meter = [int(line.split(',')[2]) for line in day]
            require(sorted(p['method'] for p in packet['plans']) == sorted(trial.METHODS))
            parsed = verify.parse(q)
            for p in packet['plans']:
                m = p['method']
                checked += verify.witness(q, p, parsed, curve=m in ('shortest', 'retained', 'learned'))
                metrics = audit.score(p, observed, meter, q['cap'])
                net = audit.money(metrics, q['tariff'], q['kW'], q['value'], q['penalty'])
                js = ask(dict(record=p, actual=observed, meter=meter))
                require(encode(js) == encode(dict(metrics=metrics, net=net)))
                row = dict(d=d, method=m, offered=len(queue), stop=p['stop'], metrics=metrics,
                           net=net, wall_ns=p['wall_ns'], cpu_ns=p['cpu_ns'])
                summary._check(row)
                results[d, m] = row
    require(len(results) == 42 and len(keys) == 130 and keys == set(data['actual']))
    # Keep the original comparison and pricing code, with a separate screen.
    group = summary._cohort(results, DAYS)
    checks = screen(group['methods'])
    return dict(seal_sha256=digest((folder / 'seal.json').read_bytes()),
                methods=group['methods'], price_grid=group['price_grid'],
                rows=list(results.values()), checks=checks, passed=all(checks.values()),
                schedules=len(results), appointments=checked, projections=14*len(results))


def check(folder=FOLDER, reproduce=False):
    result = score(folder, reproduce)
    require(encode(result) == encode(read(folder / 'result.json')))
    return dict(status='PASS', schedules=result['schedules'], appointments=result['appointments'],
                checks=result['checks'], passed=result['passed'])


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['prepare', 'sources', 'plan', 'score', 'verify', 'reproduce'])
    p.add_argument('--folder', type=Path, default=FOLDER)
    p.add_argument('--swf', type=Path)
    p.add_argument('--home', type=Path)
    args = p.parse_args()
    folder = args.folder
    if args.mode in ('prepare', 'sources'):
        if not (args.swf and args.home):
            p.error('supply --swf and --home')
        source = convert(args.swf, args.home)
        if args.mode == 'prepare':
            folder.mkdir(exist_ok=False)
            write(folder / 'input.json', source)
        require(encode(source) == encode(read(folder / 'input.json')))
        print('Matched 130 offers and 1,008 meter intervals')
    elif args.mode == 'plan':
        write(folder / 'seal.json', plan(folder))
        print(digest((folder / 'seal.json').read_bytes()))
    elif args.mode == 'score':
        write(folder / 'result.json', score(folder))
        print(digest((folder / 'result.json').read_bytes()))
    else:
        print(encode(check(folder, args.mode == 'reproduce')).decode('ascii'))
