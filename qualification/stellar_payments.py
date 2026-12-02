"""Compare four local mTLS validators and fully synchronous local SQLite bookkeeping."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import resource
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.codec import canonical
from . import launch_capacity


def conventional(count, batched, directory):
    path = directory/f'local-{count}-{int(batched)}.sqlite'
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
        with db:
            db.execute('CREATE TABLE accounts (name TEXT PRIMARY KEY, balance INTEGER NOT NULL, nonce INTEGER NOT NULL)')
            db.executemany('INSERT INTO accounts VALUES (?,4,0)', [(f'p{i}',) for i in range(count)])
            db.executemany('INSERT INTO accounts VALUES (?,0,0)', [('receiver',),('collector',)])
        start = perf_counter_ns()
        for offset in range(0, count, count if batched else 1):
            with db:
                for i in range(offset, offset+(count if batched else 1)):
                    debit = db.execute('UPDATE accounts SET balance=balance-3,nonce=1 WHERE name=? AND balance>=3 AND nonce=0',(f'p{i}',))
                    if debit.rowcount != 1:
                        raise ValueError('ordinary ledger rejected payer')
                    db.execute("UPDATE accounts SET balance=balance+1 WHERE name='receiver'")
                    db.execute("UPDATE accounts SET balance=balance+2 WHERE name='collector'")
        elapsed = perf_counter_ns()-start
        total = db.execute('SELECT sum(balance) FROM accounts').fetchone()[0]
        if total != 4*count or dict(db.execute("SELECT name,balance FROM accounts WHERE name IN ('collector','receiver')")) != {
                'collector':2*count, 'receiver':count}:
            raise ValueError('ordinary bookkeeping failed exact reconciliation')
        size = sum(p.stat().st_size for p in directory.glob(path.name+'*'))
    return {'transactions': count, 'wall_ns': elapsed, 'live_database_and_wal_bytes': size, 'supply_conserved': True,
            'scope': 'trusted single writer, no network, no independently verified signatures'}


def run(senders):
    result = {}
    with TemporaryDirectory() as tmp:
        for batched, key in ((False,'single'),(True,'batched')):
            start = perf_counter_ns()
            own = resource.getrusage(resource.RUSAGE_SELF)
            children = resource.getrusage(resource.RUSAGE_CHILDREN)
            native = launch_capacity.run(validators=4,senders=senders,waves=1,batched=batched,telemetry=True)
            for field in ('observed_transfers_per_minute','observed_sponsorships_per_minute'):
                native[field] = str(native[field])
            ending = [resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)]
            cpu = sum(end.ru_stime+end.ru_utime-begin.ru_stime-begin.ru_utime for begin,end in zip([own,children],ending))
            result[key] = {'native':native, 'total_wall_ns_including_provisioning':perf_counter_ns()-start,
                           'total_user_system_cpu_ns': round(cpu*1_000_000_000),
                           'peak_single_waited_child_kib_through_here': ending[1].ru_maxrss,
                           'sqlite': conventional(senders,batched,Path(tmp))}
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('senders',type=int,choices=(2,4,8))
    print(canonical(run(parser.parse_args().senders)).decode())


if __name__ == '__main__':
    main()
