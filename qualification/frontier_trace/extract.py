"""Rebuild and compare the pinned PM100 derivative against the two published CSVs.

Run from the checkout root with Python 3.12. No network calls or external packages.
Use --output with a new directory to save verified copies of both CSV files.
"""

from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256


DATA = Path(__file__).resolve().parent / 'data'
PROVENANCE_SHA256 = '409686096ce840026bc72b4fdbbc16bbd55d8be7da17765b6db9f3ba62182966'
MIRROR_SHA256 = 'a20be6950328598a6ff27bc7d06acff403b17c97fddb4b8b53f6da175019253d'
MIRROR_BYTES = 21_274_086
HEADER = (
    b'; Version: 2.2',
    b'; Computer: Macroni100 (PM100)',
    b'; Acknowledge: https://zenodo.org/records/10127767',
    b'; MaxJobs: 231238',
    b'; MaxRecords: 231238',
    b'; MaxNodes: 256',
    b'; MaxProcs: 32768',
    b'; MaxRuntime: 125311',
)


def provenance():
    raw = read_bounded(DATA / 'provenance.json', 16_384)
    if sha256(raw) != PROVENANCE_SHA256:
        raise ValueError('unexpected PM100 derivative provenance')
    return loads(raw)


def extract(raw):
    """Validate the entire SWF. Only submission, request fields and order determine inclusion."""
    info = provenance()
    source = info['mirror']
    if (type(raw) is not bytes or len(raw) != MIRROR_BYTES or source['bytes'] != MIRROR_BYTES
            or source['sha256'] != MIRROR_SHA256 or sha256(raw) != MIRROR_SHA256):
        raise ValueError('expected the exact historical PM100.swf derivative')
    stream = BytesIO(raw)
    if any(stream.readline() != line + b'\n' for line in HEADER):
        raise ValueError('unexpected SWF header')

    offers = ['id,submitted,cores,limit\n']
    outcomes = ['id,wait,seconds,watts,status,allocated\n']
    counts = [0] * 153
    previous = -1
    ordinal = 0
    for ordinal, line in enumerate(stream, 1):
        fields = tuple(map(int, line.split()))
        if len(fields) != 19 or fields[0] != ordinal:
            raise ValueError(f'unexpected columns or ordinal at row {ordinal}')
        submitted, cores, limit = fields[1], fields[7], fields[8]
        wait, seconds, watts, status, allocated = fields[2], fields[3], fields[18], fields[10], fields[4]
        if submitted < previous or submitted < 0 or cores < 1 or limit < 1:
            raise ValueError(f'invalid submission or order at row {ordinal}')
        previous = submitted
        # Input integrity checks fail the entire run. Keep every status and zero runtime.
        if min(wait, seconds, watts) < 0 or allocated < 1 or status not in (0, 1, 5):
            raise ValueError(f'invalid SWF outcome at row {ordinal}')
        day = submitted // 86_400
        if day < len(counts) and 1 <= cores <= 32 and 30 <= limit <= 180:
            counts[day] += 1
            if counts[day] <= 24:
                offers.append(f'j{ordinal},{submitted},{cores},{limit}\n')
                outcomes.append(f'j{ordinal},{wait},{seconds},{watts},{status},{allocated}\n')

    selection = info['selection']
    if (ordinal != source['rows'] or sum(counts) != selection['eligible_before_daily_cap']
            or [d for d, n in enumerate(counts) if not n] != selection['empty_days']
            or sum(n >= 24 for n in counts) != selection['days_at_cap']
            or len(offers) - 1 != selection['selected_rows'] or len(outcomes) != len(offers)):
        raise ValueError('SWF row or cohort count mismatch')
    result = {'offers.csv': ''.join(offers).encode('ascii'), 'outcomes.csv': ''.join(outcomes).encode('ascii')}
    for name, data in result.items():
        receipt = {'bytes': len(data), 'rows': data.count(b'\n') - 1, 'sha256': sha256(data)}
        if receipt != info['files'][name]:
            raise ValueError(f'unexpected reconstructed bytes for {name}')
    return result


def verify(path, output=None):
    """Compare every published byte before creating any requested output."""
    files = extract(read_bounded(path, MIRROR_BYTES))
    for name, data in files.items():
        if read_bounded(DATA / name, len(data)) != data:
            raise ValueError(f'published {name} differs from source reconstruction')
    if output is not None:
        output.mkdir(exist_ok=False)
        for name, data in files.items():
            with (output / name).open('xb') as stream:
                stream.write(data)
    return {'status': 'PASS', 'mirror_sha256': MIRROR_SHA256, 'provenance_sha256': PROVENANCE_SHA256,
            'files': {name: sha256(data) for name, data in files.items()}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='pinned PM100.swf from the cited DOGES-BERT revision')
    parser.add_argument('--output', type=Path, help='optional new directory for verified CSVs')
    args = parser.parse_args()
    try:
        print(canonical(verify(args.source, args.output)).decode('ascii'))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
