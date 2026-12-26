"""Audit ten-minute summaries against one-minute observations, entirely offline.

    python3 -BS -m qualification.frontier_uncertain.envelope verify
    python3 -BS -m qualification.frontier_uncertain.envelope verify --home /path/to/HomeH.tar.gz
    python3 -BS -m qualification.frontier_uncertain.envelope analyze minutes.csv --output NEWDIR

Input columns are date,time,watts. Use complete nominal days at one-minute
intervals. The only partial day allowed in this study is the pinned source tail.
This is a historical measurement check. It cannot verify subminute peaks or
predict safe operation.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from io import BytesIO, TextIOWrapper
from itertools import islice
import json
from pathlib import Path
import re

from cryptogenesis.research_storage import read_bounded, sha256
from qualification.frontier_trace import meters


DATA = Path(__file__).resolve().parent / 'envelope'
CAPS = (2500, 2200)
FIRST = datetime(2016, 11, 7)
FIRST_LINE = 216647
COMPLETE = 38 * 1440
TAIL = 1380
MICRO = 1_000_000
LIMIT = 42 * 1440
HEADER = b'date,time,watts\n'
WATTS = re.compile(r'([0-9]{1,7})(?:\.([0-9]{1,6}))?')
RESULT = '08aedbec2d39e416b8cf7863d7bc84ad148f7680b07e7346391a2ef5e3017fd0'


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _decimal(value):
    return format(value, 'f').rstrip('0').rstrip('.') if value.as_tuple().exponent < 0 else str(value)


def _units(integer, places=6):
    """Render exact decimal watts from integer microwatts, or a sum divided by ten."""
    whole, fraction = divmod(integer, 10 ** places)
    return f'{whole}.{fraction:0{places}d}'.rstrip('0').rstrip('.')


def _parse(raw, tail):
    _require(type(raw) is bytes and len(raw) <= 2_500_000, 'expected a bounded CSV')
    lines = raw.removeprefix(b'\xef\xbb\xbf').decode('ascii').replace('\r\n', '\n').removesuffix('\n').split('\n')
    _require(lines[0] == 'date,time,watts', 'expected date,time,watts')
    n = len(lines) - 1
    _require(n == TAIL if tail else 0 < n <= LIMIT and n % 1440 == 0,
             'expected 1 to 42 complete days')
    first = date.fromisoformat(lines[1][:10])
    _require(not tail or first == date(2016, 12, 15), 'wrong source tail date')
    _require((date.max - first).days >= (n - 1) // 1440, 'dates outside range')
    for i, line in enumerate(lines[1:]):
        if i % 1440 == 0:
            day = first + timedelta(days=i // 1440)
        stamp = f'{day},{i // 60 % 24:02}:{i % 60:02}'
        _require(line.startswith(stamp + ','), f'expected {stamp}')
        text = line[17:]
        number = WATTS.fullmatch(text)
        _require(number is not None, f'expected decimal watts at {stamp}')
        microwatts = int(number[1]) * MICRO + int((number[2] or '').ljust(6, '0'))
        _require(microwatts <= 1_000_000 * MICRO, f'watts outside range at {stamp}')
        yield stamp, text, microwatts


def _compact(rows, caps):
    """Record sufficient statistics for strictly-above questions at the given caps."""
    extra = ''.join(f',minutes_over_{c}w,excess_{c}w_wmin' for c in caps)
    lines = ['date,time,mean_w,max_w' + extra + '\n']
    for i in range(0, len(rows), 10):
        values = [v for _, _, v in rows[i:i + 10]]
        cells = [rows[i][0], _units(sum(values), 7), _units(max(values))]
        for cap in caps:
            excess = [v - cap * MICRO for v in values if v > cap * MICRO]
            cells.extend((str(len(excess)), _units(sum(excess))))
        lines.append(','.join(cells) + '\n')
    return ''.join(lines).encode('ascii')


def _comparison():
    def estimated():
        return dict(blocks=0, minutes=0, excess_wmin=Decimal(0), missed_blocks=0, false_blocks=0,
                    missed_minutes=0, false_minutes=0)

    return dict(full=dict(blocks=0, minutes=0, excess_wmin=Decimal(0)), mean=estimated(),
                mean_rounded_w=estimated(), max_only=dict(blocks=0, missed_blocks=0, false_blocks=0),
                envelope=dict(blocks=0, minutes=0, excess_wmin=Decimal(0)))


def _audit(rows, caps, compact):
    """Independent Decimal reference on the input tokens and serialized envelope."""
    table = {str(c): _comparison() for c in caps}
    lines = compact.decode('ascii').splitlines()
    _require(len(lines) - 1 == len(rows) // 10, 'wrong envelope length')
    expected = ['date', 'time', 'mean_w', 'max_w']
    for c in caps:
        expected.extend((f'minutes_over_{c}w', f'excess_{c}w_wmin'))
    _require(lines[0].split(',') == expected, 'wrong envelope columns or thresholds')
    # Compare actual LF CSV bytes and a second layout omitting the time grid.
    sizes = {key: dict(csv_bytes=len(header), values_bytes=0) for key, header in (
        ('full', HEADER), ('mean', 'date,time,mean_w\n'), ('max_only', 'date,time,max_w\n'),
        ('envelope', lines[0] + '\n'))}

    def size(key, values):
        sizes[key]['csv_bytes'] += 17 + len(values) + 1
        sizes[key]['values_bytes'] += len(values) + 1

    for block, line in enumerate(lines[1:]):
        raw = rows[10 * block:10 * block + 10]
        _require(line.startswith(raw[0][0] + ','), 'wrong envelope timestamp')
        readings = [Decimal(text) for _, text, _ in raw]
        for v in readings:
            size('full', _decimal(v))
        mean, peak = sum(readings) / 10, max(readings)
        cells = line[17:].split(',')
        _require(len(cells) == 2 + 2 * len(caps) and [Decimal(s) for s in cells[:2]] == [mean, peak],
                 'wrong envelope mean or maximum')
        size('mean', _decimal(mean))
        size('max_only', _decimal(peak))
        size('envelope', line[17:])
        for j, cap in enumerate(caps):
            target = table[str(cap)]
            above = [v for v in readings if v > cap]
            count = len(above)
            excess = sum(above, Decimal(0)) - cap * count
            minutes = int(cells[2 + 2 * j])
            observed = Decimal(cells[3 + 2 * j])
            _require((minutes, observed) == (count, excess), 'wrong envelope duration or excess')
            for key, n, amount in [('full', count, excess), ('envelope', minutes, observed)]:
                target[key]['blocks'] += int(n > 0)
                target[key]['minutes'] += n
                target[key]['excess_wmin'] += amount
            for key, v in [('mean', mean), ('mean_rounded_w', mean.to_integral_value(rounding=ROUND_HALF_UP)),
                           ('max_only', peak)]:
                hit = v > cap
                estimator = target[key]
                estimator['blocks'] += int(hit)
                estimator['missed_blocks'] += int(count > 0 and not hit)
                estimator['false_blocks'] += int(count == 0 and hit)
                if key != 'max_only':
                    estimator['minutes'] += 10 * int(hit)
                    estimator['excess_wmin'] += 10 * max(v - cap, 0)
                    estimator['missed_minutes'] += 0 if hit else count
                    estimator['false_minutes'] += 10 - count if hit else 0
    _require(sizes['envelope']['csv_bytes'] == len(compact), 'inconsistent envelope storage')
    for methods in table.values():
        for method in ('full', 'envelope', 'mean', 'mean_rounded_w'):
            values = methods[method]
            values['excess_wmin'] = _decimal(values['excess_wmin'])
    return dict(first=rows[0][0], last=rows[-1][0], minutes=len(rows), blocks=len(rows) // 10,
                caps_w=table, storage=sizes, envelope_sha256=sha256(compact))


def analyze(raw, caps=CAPS, *, _tail=False):
    """Return exact compact CSV bytes and a JSON-compatible comparison."""
    _require(1 <= len(caps) <= 2 and all(type(c) is int and 1 <= c <= 1_000_000 for c in caps)
             and len(caps) == len(set(caps)), 'choose one or two distinct whole-watt limits')
    rows = list(_parse(raw, _tail))
    compact = _compact(rows, caps)
    with localcontext() as ctx:
        ctx.prec = 40
        result = _audit(rows, caps, compact)
    return compact, result


def extract(path):
    """Verify both pins, then retain every available minute in the requested window."""
    raw = meters.member('homeh', path)
    parts = {}
    with TextIOWrapper(BytesIO(raw), encoding='ascii', newline='') as source, localcontext() as ctx:
        ctx.prec = 40
        reader = csv.reader(source, strict=True)
        header = next(reader)
        _require(header[:2] == ['Date & Time', 'Usage [kW]'], 'unexpected Home H columns')
        rows = islice(reader, FIRST_LINE - 2, None)
        for i in range(COMPLETE + TAIL):
            t = FIRST + timedelta(minutes=i)
            row = next(rows, [])
            _require(len(row) == len(header) and row[0] == t.isoformat(sep=' '), 'invalid Home H interval')
            watts = Decimal(row[1]) * 1000
            _require(watts.is_finite() and watts >= 0 and watts * MICRO == int(watts * MICRO),
                     'unexpected Home H precision or value')
            name = f'week-{1 + i // 10080:02}.csv' if i < COMPLETE else 'partial.csv'
            parts.setdefault(name, []).append(f'{t:%Y-%m-%d,%H:%M},{_decimal(watts)}\n')
        _require(next(rows, None) is None, 'unexpected source end')
    return {name: HEADER + ''.join(lines).encode('ascii') for name, lines in parts.items()}


def _json(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode('ascii')


def _study(parts):
    full = HEADER + b''.join(parts[f'week-{n:02}.csv'].removeprefix(HEADER) for n in range(1, 7))
    compact, complete = analyze(full)
    partial_csv, partial = analyze(parts['partial.csv'], _tail=True)
    files = parts | {'envelope.csv': compact, 'partial-envelope.csv': partial_csv}
    spec = meters.SOURCES['homeh']
    _require(complete['minutes'] == COMPLETE and complete['first'] == '2016-11-07,00:00',
             'unexpected complete window')
    result = dict(schema='frontier.uncertain.envelope.v1', complete=complete, partial=partial,
                  requested_last='2016-12-18,23:59', missing_minutes=LIMIT - COMPLETE - TAIL,
                  source=spec['source'], credit=spec['credit'], licence='https://creativecommons.org/licenses/by/4.0/',
                  channel=spec['channel'], archive=spec['archive'],
                  archive_sha256=spec['archive_sha256'], member=spec['member'], member_sha256=spec['member_sha256'],
                  first_line=FIRST_LINE, last_line=FIRST_LINE + COMPLETE + TAIL - 1,
                  files={k: sha256(v) for k, v in files.items()})
    files['result.json'] = _json(result)
    return files


def verify(home=None):
    """Compare all included bytes, optionally returning to both original archive pins."""
    result = read_bounded(DATA / 'result.json', 100_000)
    _require(sha256(result) == RESULT, 'unexpected audit receipt')
    names = [f'week-{n:02}.csv' for n in range(1, 7)] + ['partial.csv']
    parts = {name: read_bounded(DATA / name, 450_000) for name in names}
    if home is not None:
        _require(extract(home) == parts, 'Home H minute conversion differs')
    expected = _study(parts)
    for name, raw in expected.items():
        _require(read_bounded(DATA / name, 450_000) == raw, f'replay mismatch for {name}')
    return dict(status='PASS', archive_checked=home is not None, result_sha256=RESULT)


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='mode', required=True)
    commands.add_parser('verify').add_argument('--home', type=Path, help='original Home H electrical tar.gz')
    private = commands.add_parser('analyze')
    private.add_argument('csv', type=Path, help='private one-minute CSV')
    private.add_argument('--cap', action='append', type=int, help='whole watts, repeat once for two thresholds')
    private.add_argument('--output', type=Path, help='new directory for envelope.csv and result.json')
    args = parser.parse_args()
    try:
        if args.mode == 'verify':
            result = verify(args.home)
        else:
            compact, result = analyze(read_bounded(args.csv, 2_500_000), args.cap or CAPS)
            if args.output is not None:
                args.output.mkdir(mode=0o700, exist_ok=False)
                for name, raw in [('envelope.csv', compact), ('result.json', _json(result))]:
                    with (args.output / name).open('xb') as stream:
                        stream.write(raw)
        print(_json(result).decode('ascii'), end='')
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
