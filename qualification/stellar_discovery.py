"""Measure exact capability lookups, portable verification and ordinary SQLite on the same rows."""

from argparse import ArgumentParser
from contextlib import closing
from math import ceil
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet import read_json
from sovereign_compute import capability_index as idx


def measure(function):
    begin, cpu = perf_counter_ns(), process_time_ns()
    value = function()
    return value, (perf_counter_ns()-begin, process_time_ns()-cpu)


def distribution(samples):
    values = sorted(samples)
    return {'median_ns': int(median(values)), 'p95_ns': values[ceil(len(values)*.95)-1],
            'p99_ns': values[ceil(len(values)*.99)-1], 'count': len(values)}


def curve(database, checkpoint):
    with closing(sqlite3.connect(database)) as sql:
        first, last = sql.execute('SELECT min(name),max(name) FROM leaves').fetchone()
        queries = [first,last,'missing-zz']
        timings = {route: [] for route in ('generate_and_verify','portable_verify','conventional_sqlite','packet_bytes')}
        for _ in range(15):
            for name in queries:
                packet, elapsed = measure(lambda: idx.find(database,checkpoint,name=name))
                timings['generate_and_verify'].append(elapsed)
                result, elapsed = measure(lambda: idx.verify(checkpoint,packet,name=name))
                timings['portable_verify'].append(elapsed)
                ordinary, elapsed = measure(lambda: list(sql.execute(
                        'SELECT name,contract,seal,qualification FROM leaves WHERE name=? AND contract>0 ORDER BY contract LIMIT ?',
                        (name,idx.PAGE_SIZE+1))))
                timings['conventional_sqlite'].append(elapsed)
                timings['packet_bytes'].append(len(canonical(packet)))
                expected = [list(r) for r in ordinary[:idx.PAGE_SIZE]]
                if expected != result['bindings'] or bool(result['next_after']) != (len(ordinary) > idx.PAGE_SIZE):
                    raise ValueError('exact-name results differ from ordinary indexed SQL')
        return {'rows': checkpoint['count'], 'bytes_on_disk': database.stat().st_size,
                'packet_bytes_max': max(timings.pop('packet_bytes')),
                'routes': {name: {'wall': distribution([s[0] for s in samples]),
                                  'cpu': distribution([s[1] for s in samples])} for name,samples in timings.items()}}


def run(database,checkpoint):
    report = {'certified_native': curve(database,checkpoint), 'structural_projections': []}
    with TemporaryDirectory() as folder:
        for count in (128,1024,4096,16384):
            path = Path(folder)/f'{count}.sqlite'
            def materialize():
                with closing(sqlite3.connect(path)) as db, db:
                    structural = digest('synthetic-cost-population-v1', count)
                    projected = {'chain_id': structural, 'tip': structural, 'height': 0, 'root': structural}
                    return idx._populate(db,projected,(
                        (f'instrument-{i//4:06d}', i+1, digest('synthetic-catalogue-for-costs',[i]), 'unestablished')
                        for i in range(count)))
            root, elapsed = measure(materialize)
            report['structural_projections'].append({**curve(path,root), 'build_wall_ns': elapsed[0], 'build_cpu_ns': elapsed[1]})
    report.update(peak_resident_kib_linux=getrusage(RUSAGE_SELF).ru_maxrss, measured_joules=None,
                  settlements=0, external_receipts=0, scope='one Linux process, warm filesystem, exact ASCII token; SQL is a local trusted-index alternative')
    return report


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument('database',type=Path)
    args.add_argument('checkpoint',type=Path)
    selected = args.parse_args()
    print(canonical(run(selected.database,read_json(selected.checkpoint))).decode())


if __name__ == '__main__':
    main()
