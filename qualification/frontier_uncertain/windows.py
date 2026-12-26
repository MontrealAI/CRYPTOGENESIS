"""Retrospective window checks using the maxima preserved by the meter audit."""
from argparse import ArgumentParser
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import islice
from pathlib import Path
import csv
import io
import json

from cryptogenesis.research_storage import read_bounded, sha256
from qualification.frontier_trace import meters
from . import envelope

FOLDER = Path(__file__).resolve().parents[2] / 'evidence/frontier-uncertain'
FIRST = datetime(2016, 11, 4)


def extract(home):
    raw = meters.member('homeh', home)
    lines = ['date,time,watts\n']
    with io.TextIOWrapper(io.BytesIO(raw), encoding='ascii', newline='') as stream:
        rows = csv.reader(stream, strict=True)
        headers = next(rows)
        if headers[:2] != ['Date & Time', 'Usage [kW]']:
            raise ValueError('unexpected channel')
        for i, row in enumerate(islice(rows, 212265, 212265+2880)):
            t = FIRST + timedelta(minutes=i)
            if len(row) != len(headers) or row[0] != t.isoformat(sep=' '):
                raise ValueError('invalid source clock')
            watts = Decimal(row[1]) * 1000
            lines.append(f'{t:%Y-%m-%d,%H:%M},{envelope._decimal(watts)}\n')
    if len(lines) != 2881:
        raise ValueError('missing transfer rows')
    return ''.join(lines).encode('ascii')


def inspect(raw):
    compact, _ = envelope.analyze(raw)
    blocks = list(csv.DictReader(io.StringIO(compact.decode('ascii'))))
    minutes = [Decimal(r['watts']) for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))]
    results = []
    for i in range(0, len(minutes), 1440):
        day = blocks[i//10:i//10+144]
        for length in (30, 60, 120):
            peaks = []
            for start in range(0, 1441-length, 10):
                part = day[start//10:(start+length)//10]
                peaks.append((max(minutes[i+start:i+start+length]),
                              max(Decimal(b['max_w']) for b in part),
                              max(Decimal(b['mean_w']) for b in part)))
            for load in (0, 250, 500, 1000):
                for cap in envelope.CAPS:
                    limit = cap-load
                    entry = dict(day=day[0]['date'], minutes=length, added_w=load, cap_w=cap,
                                 windows=len(peaks), cleared=sum(p[0] <= limit for p in peaks))
                    for k, col in [('max', 1), ('mean', 2)]:
                        entry[k] = dict(false_clear=sum(p[col] <= limit < p[0] for p in peaks),
                                        false_refuse=sum(p[0] <= limit < p[col] for p in peaks),
                                        overstatement_w=str(max(p[0]-p[col] for p in peaks)))
                    results.append(entry)
    dates = sorted({r['day'] for r in results})
    totals = {d: dict(queries=sum(r['windows'] for r in results if r['day'] == d),
                      **{k: {metric: sum(r[k][metric] for r in results if r['day'] == d)
                             for metric in ('false_clear', 'false_refuse')} for k in ('mean', 'max')})
              for d in dates}
    passed = all(not any(v['max'].values()) and v['mean']['false_clear'] for v in totals.values())
    return dict(input_sha256=sha256(raw), summary=totals, passed=passed, scenarios=results)


def verify(home=None):
    raw = read_bounded(FOLDER/'windows.csv', 100000)
    if home is not None and raw != extract(home):
        raise ValueError('differs from original meter')
    report = inspect(raw)
    if (list(report['summary']) != ['2016-11-04', '2016-11-05'] or
            envelope._json(report) != (FOLDER/'windows.json').read_bytes()):
        raise ValueError('different transfer evidence')
    return {k: v for k, v in report.items() if k != 'scenarios'}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path)
    parser.add_argument('--minutes', type=Path, help='audit a separate local one-minute CSV')
    opts = parser.parse_args()
    if opts.minutes and opts.home:
        parser.error('choose one source')
    result = inspect(read_bounded(opts.minutes, 2500000)) if opts.minutes else verify(opts.home)
    print(json.dumps(result, sort_keys=True))
