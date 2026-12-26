"""Recompute one local FRONTIER desk export against the offline TEST controls."""

from argparse import ArgumentParser
import csv
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded, sha256

from . import controls


SCHEMA = 'sovereign.frontier.desk.v1'
LIMIT = 1024 * 1024


def replay(path):
    """Check the self-checksum, sparse decision, raw optimum and placements."""
    document = loads(read_bounded(path, LIMIT), max_bytes=LIMIT)
    if (type(document) is not dict or set(document) != {'schema', 'csv', 'request', 'result', 'sha256'}
            or document['schema'] != SCHEMA or type(document['csv']) is not str):
        raise ValueError('expected one FRONTIER desk v1 export')
    receipt = document.pop('sha256')
    if sha256(canonical(document, max_bytes=LIMIT)) != receipt:
        raise ValueError('export checksum mismatch')
    raw = document['csv'].encode('ascii')
    request, result = document['request'], document['result']
    recomputed = controls.solve(raw, request, 'sparse')
    if canonical(recomputed) != canonical(result):
        raise ValueError('export does not match the sparse replay')
    controls.verify(raw, request, result)

    # The browser emits ordered whole watts or empty readings, with LF endings.
    day = request['date']
    samples = controls.field.readings(raw, day)
    normalized = 'date,time,watts\n' + ''.join(
        f'{day},{controls.field.clock(t)},{"" if w is None else w}\n' for t, w in enumerate(samples))
    if normalized != document['csv']:
        raise ValueError('export requires the normalized browser CSV')

    chosen = result['recommended']
    return {
        'status': 'PASS',
        'scope': 'Offline TEST only. The checksum does not establish authorship or operating authority.',
        'sha256': receipt, 'csv_sha256': sha256(raw), 'request_sha256': sha256(canonical(request)),
        'result_sha256': sha256(canonical(result)), 'date': day, 'unknown_minutes': samples.count(None),
        'reserve_watts': request['reserve_watts'], 'allowed_starts': len(result['scores_by_start_from_ready']),
        'jobs_requested': len(request['queue']['jobs']), 'jobs_admitted': len(chosen['jobs']),
        'start': chosen['start'], 'end': chosen['end'], 'priority_points': chosen['score'],
        'job_peak_watts': chosen['peak_watts'],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path, help='one local JSON decision export up to 1 MiB')
    args = parser.parse_args()
    try:
        print(canonical(replay(args.export)).decode('ascii'))
    except (OSError, ValueError, RecursionError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
