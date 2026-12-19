"""Only create a new disposable fixture in a fresh installation."""
from core import Network
import os, asyncio, tempfile
from pathlib import Path
from handover import Handover, fence

base = Path(__file__).resolve().parent
if not __debug__ or os.geteuid() == 0 or any(Path(x).exists() for x in
        ('/var/lib/join-test', '/var/lib/join-room', '/opt/join-test')):
    raise SystemExit('Use a separate disposable worker')
os.umask(0o077)
(base/'started').touch(exist_ok=False)
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    with fence():
        n = Network()
        print('Disposable TEST', n.doc['chain'], flush=True)
        from testnet import Index, publish, exercise
        db = Index(Path(d))
        roots = []
        for h in range(1, 31):
            if h > 8 and not n.gate.can_write():
                raise RuntimeError('Admission closed')
            assert n.settle(n.lab.pay('sponsor','recipient',1)) == h
            roots.append(publish(n, db, h-1))
            if h == 8:
                assert not db.execute('select 1 from pending').fetchone()
                assert db.execute('select count(*) from blocks').fetchone() == (8,)
                n.gate = Handover(n, Path(d))
                n.gate.cutover()
            elif h > 8:
                n.gate.append(h)
            print(h, n.lab.current.tip[:18], flush=True)
        try:
            asyncio.run(exercise(n,base,Path(d),db,roots))
        finally:
            db.handle.close()
            n.gate.close()
