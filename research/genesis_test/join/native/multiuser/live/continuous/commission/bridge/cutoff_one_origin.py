"""Bounded disposable process tests. No listener. Never open an installed store."""
import asyncio
from contextlib import closing
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import time

from aiohttp import web
sys.path.insert(0, str(Path(__file__).resolve().parent))
from one_origin import Reader, meter, window, ro

HOST = 'receipt.invalid'
ORIGIN = 'https://' + HOST


def child(pocket, db, refused):
    reader = Reader(pocket, db, HOST)

    async def attempt():
        for path in ('/', next(iter(reader.proofs))):
            try:
                await reader.read(path)
            except web.HTTPServiceUnavailable:
                assert refused
            else:
                assert not refused

    asyncio.run(attempt())


def test(pocket, expiry):
    ctx = multiprocessing.get_context('spawn')
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/'quota'
        reader = Reader(pocket, db, HOST)
        ro.inventory(db, window.approved(), 36, 36*ro.MAX)
        meter.prepare(db, reader.static)
        start = time.time_ns()
        end = start + (12*10**9 if expiry else window.DURATION_NS)
        window.arm(db, HOST, ORIGIN, utc_window=(start, end))

        def totals():
            with closing(ro.connect(db)) as c:
                return c.execute('select quota.remaining,bytes,reads,static_budget.remaining,deadline '
                                 'from quota,static_budget,trial').fetchone()

        def fresh(refused):
            process = ctx.Process(target=child, args=(pocket, db, refused))
            process.start()
            process.join(30)
            if process.is_alive():
                process.kill()
                process.join()
                raise TimeoutError('Reader did not exit')
            assert process.exitcode == 0

        deadline = totals()[-1]
        for i in (1, 2):
            fresh(False)
            assert totals() == (36-i, (36-i)*ro.MAX, i, meter.LIMIT-i*len(reader.static['/']), deadline)
        before = totals()
        if expiry:
            time.sleep(max(0, (end-time.time_ns())/1e9))
        else:
            window.stop(db)
        fresh(True)
        assert totals() == before and not window.allowed(db, HOST, ORIGIN)
        print('PASS fresh processes, persistent charges, unchanged deadline,',
              '12s elapsed' if expiry else '30min window stopped early', flush=True)


if __name__ == '__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    for expiry in (False, True):
        test(Path(sys.argv[1]), expiry)
