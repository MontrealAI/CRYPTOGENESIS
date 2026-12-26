"""Rebuild two public interval-mean power proxies. Python 3.12 standard library."""

from argparse import ArgumentParser
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Freeze exact Git blobs of the public mirrors. Rows in the excerpts are
# unchanged except removal of trailing spaces in the London excerpt.
SOURCES = {
    'opsd': ('db7be3237fc1e18bcc84fd36739c70753393811315429d8d0fcd682e30816efd', '2016-05-03', 15),
    'london': ('6973f71a5e2fc7649f5352efd06ad3aaa641b90f5fea48d887f68d2a199dc6a2', '2012-10-13', 30),
}


def extract(name, original):
    digest, date, interval = SOURCES[name]
    if sha256(original).hexdigest() != digest:
        raise ValueError('unexpected mirror bytes')
    lines = original.splitlines(keepends=True)
    # First complete day of the first residence. See ATTRIBUTION.md for the
    # timestamp conventions and why each preceding day is incomplete.
    selected = lines[89:186] if name == 'opsd' else lines[48:96]
    if name == 'london':
        return b''.join(row.rstrip() + b'\n' for row in [lines[0], *selected])
    return lines[0] + b''.join(selected)


def convert(name, raw):
    _, date, interval = SOURCES[name]
    midnight = datetime.fromisoformat(date)
    lines = csv.reader(raw.decode('ascii').splitlines(), strict=True)
    header = next(lines)
    observations = []
    for index, row in enumerate(lines):
        if len(row) != len(header):
            raise ValueError('unexpected column count')
        start = midnight + timedelta(minutes=index * interval)
        if name == 'opsd':
            # The selected date in Konstanz is in summer time (UTC+2).
            stamp = (start - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
            if row[0] != stamp or header[1] != 'DE_KN_residential1_grid_import':
                raise ValueError('unexpected OPSD time or channel')
            value = Decimal(row[1])
        else:
            stamp = (start + timedelta(minutes=interval)).strftime('%Y-%m-%d %H:%M:%S.0000000')
            if row[:3] != ['MAC000002', 'Std', stamp] or header[3].strip() != 'KWH/hh (per half hour)':
                raise ValueError('unexpected London meter or time')
            value = Decimal(row[3].strip())
        if not value.is_finite() or value < 0:
            raise ValueError('invalid energy reading')
        observations.append(value)
    energy = ([b - a for a, b in zip(observations, observations[1:])] if name == 'opsd' else observations)
    if len(energy) * interval != 1440:
        raise ValueError('not exactly one complete day')
    watts = []
    for kwh in energy:
        power = kwh * 60000 / interval
        if power < 0 or power != int(power):
            raise ValueError('cannot represent interval exactly in nonnegative whole watts')
        watts.extend([int(power)] * interval)
    if Decimal(sum(watts)) != sum(energy) * 60000:
        raise ValueError('daily energy changed')
    body = 'date,time,watts\n' + ''.join(
        f'{date},{i // 60:02}:{i % 60:02},{value}\n' for i, value in enumerate(watts))
    return body.encode('ascii')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--mirrors', type=Path, help='optional folder containing complete opsd.csv and london.csv mirror files')
    parser.add_argument('--output', type=Path, help='optional fresh output directory')
    args = parser.parse_args()
    metadata = json.loads((ROOT / 'sources.json').read_bytes())
    results = {}
    for name in SOURCES:
        record = metadata[name]
        raw = (ROOT / f'{name}-raw.csv').read_bytes()
        if sha256(raw).hexdigest() != record['raw_sha256']:
            raise ValueError('raw excerpt changed')
        if args.mirrors and extract(name, (args.mirrors / f'{name}.csv').read_bytes()) != raw:
            raise ValueError('extraction mismatch')
        body = convert(name, raw)
        digest = sha256(body).hexdigest()
        if digest != record['csv_sha256'] or body != (ROOT / f'{name}.csv').read_bytes():
            raise ValueError('conversion mismatch')
        results[name] = body
        print(name, digest)
    if args.output:
        args.output.mkdir(exist_ok=False)
        for name, data in results.items():
            (args.output / f'{name}.csv').write_bytes(data)


if __name__ == '__main__':
    main()
