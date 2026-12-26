"""Prepare and verify an offline chronological split disjoint from FRONTIER #369.

The planner sees only request(sources, day). Keep outcome() on the scoring side.
Run with the two pinned local source archives to compare all published bytes.
"""

from argparse import ArgumentParser
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from io import BytesIO, TextIOWrapper
from itertools import islice
import json
from pathlib import Path
from typing import NamedTuple

from cryptogenesis.research_storage import read_bounded, sha256
from qualification.frontier_trace import extract, meters


DATA = Path(__file__).resolve().parent / 'sources'
DAYS = range(70, 154)
FIRST = date(2016, 8, 5)
HISTORY = 'id,cores,limit,seconds,watts,status,allocated\n'
JOBS = 'id,cores,limit\n'
METER = 'date,time,watts\n'
PRIOR = 'e468753c14c79494d31ba5b172514b9545dc1fe9eb6d5a47e61b4a66572235d9'
MANIFEST = 'f1130196bb0a9514cfa77a1e054b1ec901dd5ca27747acdc3633e0e0230561a5'


def _pinned(path, expected, size=500_000):
    raw = read_bounded(path, size)
    if sha256(raw) != expected:
        raise ValueError(f'input differs from the pin for {path.name}')
    return raw


def _excluded():
    """The main file includes the previous training set, not only scored days."""
    original = extract.provenance()['files']['offers.csv']['sha256']
    first = _pinned(extract.DATA / 'offers.csv', original)
    folder = extract.DATA.parents[2] / 'evidence' / 'frontier-trace' / 'transfer'
    week = json.loads(_pinned(folder / 'input.json', PRIOR))
    keys = {line.split(',', 1)[0] for line in first.decode('ascii').splitlines()[1:]}
    more = {line.split(',', 1)[0] for batch in week['offers'] for line in batch}
    if len(keys) != 3174 or len(more) != 130 or keys & more:
        raise ValueError('invalid prior exclusion set')
    return keys | more


def _spread(rows, limit=3600):
    """Keep both endpoints and equally spaced ranks rounded down."""
    if len(rows) <= limit:
        return rows
    return [rows[i * (len(rows) - 1) // (limit - 1)] for i in range(limit)]


def _select(stream, excluded):
    train, offers = [], []
    seen = dict.fromkeys(DAYS, 0)
    stats = dict(eligible=0, unfinished=0, nonpositive_seconds=0,
                 nonpositive_watts=0, watts_above_100000=0)
    previous = -1
    for ordinal, line in enumerate(stream, 1):
        fields = line.split()
        if len(fields) != 19 or int(fields[0]) != ordinal:
            raise ValueError('invalid SWF columns or ordinal')
        submitted, cores, limit = (int(fields[i]) for i in (1, 7, 8))
        if submitted < previous or submitted < 0:
            raise ValueError('invalid SWF submission order')
        previous = submitted
        day = submitted // 86400
        if f'j{ordinal}' in excluded or not (1 <= cores <= 64 and 1 <= limit <= 180):
            continue
        if day in DAYS:
            # Every admission decision into this sample precedes label parsing.
            seen[day] += 1
            if seen[day] <= 48:
                offers.append(tuple(map(int, fields)))
        elif day <= 68:
            stats['eligible'] += 1
            row = tuple(map(int, fields))
            wait, seconds, watts = row[2], row[3], row[18]
            if submitted + wait + seconds > 70 * 86400:
                stats['unfinished'] += 1
                continue
            stats['nonpositive_seconds'] += seconds <= 0
            stats['nonpositive_watts'] += watts <= 0
            stats['watts_above_100000'] += watts > 100000
            if seconds > 0 and 0 < watts <= 100000:
                if seconds > 604800 or not 1 <= row[4] <= 65536:
                    raise ValueError('unsupported training row')
                train.append(row)
    selected = _spread(train)
    stats.update(usable=len(train), selected=len(selected))
    return selected, offers, stats


def _jobs(path):
    raw = _pinned(path, extract.MIRROR_SHA256, extract.MIRROR_BYTES)
    stream = BytesIO(raw)
    if any(stream.readline() != line + b'\n' for line in extract.HEADER):
        raise ValueError('unexpected SWF header')
    train, offers, stats = _select(stream, _excluded())
    groups = {}

    def request_fields(row):
        # Private grouping inputs never enter the generated files.
        group = row[11], row[9], row[15]
        tag = groups.setdefault(group, f't{len(groups) + 1}')
        return f'j{row[0]},{row[1]},{row[7]},{row[8]},{tag}'

    def observed(row):
        if min(row[2], row[3], row[18]) < 0 or row[4] < 1 or row[10] not in (0, 1, 5):
            raise ValueError('invalid recorded outcome')
        return f'{row[3]},{row[18]},{row[10]},{row[4]}\n'

    history = ['id,submitted,cores,limit,tag,wait,seconds,watts,status,allocated\n']
    queue = ['id,submitted,cores,limit,tag\n']
    results = ['id,seconds,watts,status,allocated\n']
    for row in train:
        history.append(f'{request_fields(row)},{row[2]},{observed(row)}')
    for row in offers:
        queue.append(request_fields(row) + '\n')
        results.append(f'j{row[0]},{observed(row)}')
    files = {'history.csv': history, 'offers.csv': queue, 'outcomes.csv': results}
    return {k: ''.join(v).encode('ascii') for k, v in files.items()}, stats


def _background(path):
    spec = meters.SOURCES['homeh']
    offset = (FIRST - date.fromisoformat(spec['first_date'])).days
    first_line = spec['first_line'] + offset * 1440
    days = 7 + len(DAYS)
    raw = meters.member('homeh', path)
    start = datetime.fromisoformat(FIRST.isoformat())
    lines = [METER]
    with TextIOWrapper(BytesIO(raw), encoding='ascii', newline='') as source, localcontext() as ctx:
        ctx.prec = 40
        reader = csv.reader(source, strict=True)
        header = next(reader)
        if header[:2] != ['Date & Time', spec['channel']]:
            raise ValueError('unexpected Home H columns')
        rows = islice(reader, first_line - 2, None)
        for i in range(0, days * 1440, 10):
            t = start + timedelta(minutes=i)
            total = Decimal(0)
            for j in range(10):
                row = next(rows, [])
                if len(row) != len(header) or row[0] != (t + timedelta(minutes=j)).isoformat(sep=' '):
                    raise ValueError('missing or misordered Home H observation')
                value = Decimal(row[1])
                if not value.is_finite() or value < 0:
                    raise ValueError('invalid Home H observation')
                total += value
            watts = int((total * 100).to_integral_value(rounding=ROUND_HALF_UP))
            lines.append(f'{t:%Y-%m-%d,%H:%M},{watts}\n')
    meta = dict(spec, first_line=first_line, last_line=first_line + days * 1440 - 1,
                days=days, first_date=FIRST.isoformat(), last_date=t.date().isoformat(),
                interval_minutes=10, licence='https://creativecommons.org/licenses/by/4.0/')
    return ''.join(lines).encode('ascii'), meta


def rebuild(swf, home):
    files, training = _jobs(swf)
    files['homeh.csv'], homeh = _background(home)
    parent = extract.provenance()
    receipts = {k: dict(rows=v.count(b'\n') - 1, bytes=len(v), sha256=sha256(v)) for k, v in files.items()}
    manifest = dict(schema='frontier.uncertain.sources.v1', pm100=parent['dataset'], mirror=parent['mirror'],
                    exclusions=dict(offers_sha256=parent['files']['offers.csv']['sha256'],
                                    transfer_input_sha256=PRIOR, ids=3304),
                    training=training, homeh=homeh, files=receipts)
    files['provenance.json'] = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode('ascii')
    return files


class Sources(NamedTuple):
    history: str
    training_tags: dict
    offers: dict
    outcomes: dict
    meter: list


def load():
    """Read only verified local copies. Leave evaluation labels opaque until outcome()."""
    info = json.loads(_pinned(DATA / 'provenance.json', MANIFEST))

    def lines(name):
        return _pinned(DATA / name, info['files'][name]['sha256']).decode('ascii').splitlines()[1:]

    history = [HISTORY]
    tags = {}
    for line in lines('history.csv'):
        key, _, cores, limit, tag, _, observed = line.split(',', 6)
        tags[key] = tag
        history.append(f'{key},{cores},{limit},{observed}\n')
    offers = {d: [] for d in DAYS}
    for line in lines('offers.csv'):
        key, submitted, cores, limit, tag = line.split(',')
        offers[int(submitted) // 86400].append((key, cores, limit, tag))
    results = dict(line.split(',', 1) for line in lines('outcomes.csv'))
    return Sources(''.join(history), tags, offers, results, lines('homeh.csv'))


def _start(d):
    if type(d) is not int or d not in DAYS:
        raise ValueError('expected submission day 70 through 153')
    return (d - DAYS.start + 7) * 144


def request(sources, d):
    start = _start(d)
    past = sources.meter[start - 1008:start]
    if len(past) != 1008:
        raise ValueError('incomplete forecast history')
    jobs = [JOBS]
    tags = sources.training_tags.copy()
    for key, cores, limit, tag in sources.offers[d]:
        jobs.append(f'{key},{cores},{limit}\n')
        tags[key] = tag
    return dict(date=(FIRST + timedelta(days=start // 144)).isoformat(),
                history=sources.history, jobs=''.join(jobs), tags=tags, meter=METER + '\n'.join(past) + '\n',
                cap=2500 if d < 112 else 2200, proposed=720, tariff=15, kW=50, value=100, penalty=20)


def outcome(sources, d):
    start = _start(d)
    actual = {key: list(map(int, sources.outcomes[key].split(','))) for key, *_ in sources.offers[d]}
    meter = [int(line.split(',')[2]) for line in sources.meter[start:start + 144]]
    if len(meter) != 144:
        raise ValueError('incomplete target day')
    return actual, meter


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('swf', type=Path)
    parser.add_argument('home', type=Path)
    parser.add_argument('--output', type=Path, help='copy the verified reconstruction to a new directory')
    args = parser.parse_args()
    try:
        files = rebuild(args.swf, args.home)
        if sha256(files['provenance.json']) != MANIFEST:
            raise ValueError('unexpected reconstruction')
        for name, raw in files.items():
            if read_bounded(DATA / name, 500_000) != raw:
                raise ValueError(f'published {name} differs')
        if args.output is not None:
            args.output.mkdir(exist_ok=False)
            for name, raw in files.items():
                with (args.output / name).open('xb') as output:
                    output.write(raw)
        print(json.dumps({'status': 'PASS', 'manifest_sha256': MANIFEST}, sort_keys=True))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
