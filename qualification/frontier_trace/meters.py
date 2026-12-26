"""Rebuild the two historical TEST meter profiles from pinned local archives."""

from argparse import ArgumentParser
import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from io import BytesIO, TextIOWrapper
from itertools import islice
import json
from pathlib import Path
import tarfile
from zipfile import ZipFile

from cryptogenesis.research_storage import read_bounded, sha256


DATA = Path(__file__).resolve().parent / 'data'
INTERVAL = 10
SOURCES = {
    'belgium': {
        'source': 'https://doi.org/10.24432/C5VC8G',
        'credit': 'Luis Candanedo (2017). Appliances Energy Prediction. UCI Machine Learning Repository.',
        'archive': 'https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip',
        'archive_bytes': 11979507,
        'archive_sha256': '2fccf354445d886e7917620b0195db1f3e3e34d5a067a93b844694a4c561255a',
        'member': 'energydata_complete.csv',
        'member_bytes': 11979363,
        'member_sha256': '2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d',
        'channel': 'Appliances', 'unit': 'Wh', 'source_interval_minutes': 10,
        'first_date': '2016-01-12', 'days': 112, 'first_line': 44,
    },
    'homeh': {
        'source': 'https://traces.cs.umass.edu/docs/traces/smartstar/',
        'credit': 'UMass Smart* 2017 release. Home H, meter 2. Barker et al. (2012).',
        'archive': 'https://lass.cs.umass.edu/smarttraces/2017/HomeH-electrical.tar.gz',
        'archive_bytes': 9277123,
        'archive_sha256': 'bef5b5e327a2c947523fcd783c2460fe159806d4546cbd3720e5d7b141feddda',
        'member': 'HomeH/2016/HomeH-meter2_2016.csv',
        'member_bytes': 31611654,
        'member_sha256': 'b171759db2bde9f644fac944b9bc48b23af95cf6f453d4edf4f1e8394d0f587c',
        'channel': 'Usage [kW]', 'unit': 'kW', 'source_interval_minutes': 1,
        'first_date': '2016-06-10', 'days': 49, 'first_line': 587,
    },
}


def member(name, path):
    """Check the archive before parsing. Read only the chosen member in memory."""
    spec = SOURCES[name]
    raw = read_bounded(path, spec['archive_bytes'])
    if len(raw) != spec['archive_bytes'] or sha256(raw) != spec['archive_sha256']:
        raise ValueError(f'{name} archive differs from the source pin')
    size = spec['member_bytes']
    if name == 'belgium':
        with ZipFile(BytesIO(raw)) as archive:
            entry = archive.getinfo(spec['member'])
            if entry.file_size != size:
                raise ValueError('unexpected UCI member length')
            data = archive.read(entry)
    else:
        with tarfile.open(fileobj=BytesIO(raw), mode='r|gz') as archive:
            entry = next((item for item in archive if item.name == spec['member']), None)
            if entry is None or not entry.isfile() or entry.size != size:
                raise ValueError('unexpected Home H member')
            with archive.extractfile(entry) as stream:
                data = stream.read(size + 1)
    if len(data) != size or sha256(data) != spec['member_sha256']:
        raise ValueError(f'{name} member differs from the source pin')
    return data


def convert(name, data):
    """Select whole days without interpolation. Treat clock labels as interval starts."""
    spec = SOURCES[name]
    start = datetime.fromisoformat(spec['first_date'])
    step = spec['source_interval_minutes']
    per_bin = INTERVAL // step
    lines = ['date,time,watts\n']
    with TextIOWrapper(BytesIO(data), encoding='ascii', newline='') as source, localcontext() as ctx:
        ctx.prec = 40
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        stamp = 'date' if name == 'belgium' else 'Date & Time'
        if header[:2] != [stamp, spec['channel']]:
            raise ValueError(f'unexpected {name} columns')
        # Source lines are one-based and include the header. No partial first day.
        rows = islice(reader, spec['first_line'] - 2, None)
        for offset in range(0, spec['days'] * 1440, INTERVAL):
            t = start + timedelta(minutes=offset)
            total = Decimal(0)
            for k in range(per_bin):
                row = next(rows, [])
                expected = (t + timedelta(minutes=k * step)).isoformat(sep=' ')
                if len(row) != len(header) or row[0] != expected:
                    raise ValueError(f'missing or misordered {name} reading at {expected}')
                try:
                    value = Decimal(row[1].strip())
                except InvalidOperation:
                    raise ValueError(f'invalid {name} reading at {expected}') from None
                if not value.is_finite() or value < 0:
                    raise ValueError(f'invalid {name} reading at {expected}')
                total += value
            # One Wh interval or ten decimal kW samples. Round only the final mean.
            mean = total * 6 if name == 'belgium' else total * 1000 / per_bin
            watts = int(mean.to_integral_value(rounding=ROUND_HALF_UP))
            lines.append(f'{t:%Y-%m-%d,%H:%M},{watts}\n')
    return ''.join(lines).encode('ascii')


def rebuild(uci, homeh):
    files, manifest = {}, {}
    for name, path in [('belgium', uci), ('homeh', homeh)]:
        spec = SOURCES[name]
        csv_bytes = convert(name, member(name, path))
        files[name + '.csv'] = csv_bytes
        minutes = spec['days'] * 1440
        last = datetime.fromisoformat(spec['first_date']) + timedelta(days=spec['days'] - 1)
        manifest[name] = {
            **spec, 'licence': 'https://creativecommons.org/licenses/by/4.0/',
            'last_date': last.date().isoformat(),
            'last_line': spec['first_line'] + minutes // spec['source_interval_minutes'] - 1,
            'interval_minutes': INTERVAL, 'rows': minutes // INTERVAL,
            'csv_bytes': len(csv_bytes), 'csv_sha256': sha256(csv_bytes),
        }
    files['meters.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('ascii')
    return files


def verify(uci, homeh, output=None):
    files = rebuild(uci, homeh)
    if output is None:
        for name, raw in files.items():
            if read_bounded(DATA / name, len(raw)) != raw:
                raise ValueError(f'published {name} differs from the source reconstruction')
    else:
        output.mkdir(exist_ok=False)
        for name, raw in files.items():
            with (output / name).open('xb') as stream:
                stream.write(raw)
    return {'status': 'PASS', 'mode': 'verify' if output is None else 'rebuild',
            'sha256': {name: sha256(raw) for name, raw in files.items()}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('uci', type=Path, help='Appliances Energy Prediction ZIP')
    parser.add_argument('homeh', type=Path, help='Smart* Home H electrical .tar.gz')
    parser.add_argument('--output', type=Path, help='write a fresh directory instead of comparing')
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.uci, args.homeh, args.output), sort_keys=True))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
