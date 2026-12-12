"""Run against a fresh offline rotating overlap fixture. No private journal inputs."""
import sys
from pathlib import Path
from copy import deepcopy
import sqlite3
from tempfile import TemporaryDirectory
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract as c
import native
import history
from cryptogenesis import ledger
from qualification.unified_rules import StandardNativeLedger


def reject(f):
    try:
        f()
    except (ValueError,ledger.LedgerError):
        return
    raise AssertionError('changed signed duty accepted')


def test(root):
    parent=StandardNativeLedger(c.read(root/'genesis.json'))
    with (root/'certificates.jsonl').open('rb') as f:
        row=c.loads(next(f))
    seal=row['seal']
    history.verify_step(parent,seal)
    role,=row['outboxes']
    with TemporaryDirectory() as tmp:
        directory=Path(tmp)/role
        directory.mkdir()
        path=directory/'round-1.sqlite3'
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript('CREATE TABLE anchor(id INTEGER PRIMARY KEY,data BLOB);'
                'CREATE TABLE peer_outbox(name TEXT PRIMARY KEY,record BLOB);'
                'CREATE TABLE votes(number INTEGER,phase INTEGER,proposal TEXT,signatures BLOB);')
            db.execute('INSERT INTO anchor VALUES(1,?)',(c.encode(dict(fixture=seal['anchor'],validator=role)),))
            for item in row['outboxes'][role]:
                kind=item['kind']
                if kind=='application':
                    db.execute('INSERT INTO peer_outbox VALUES(?,?)',(kind,c.encode(item)))
                else:
                    phase=('prevote','precommit').index(kind)
                    db.execute('INSERT INTO votes VALUES(0,?,?,?)',(phase,item['proposal'],c.encode(item['signatures'])))
        packets=native.supplement(seal,native.take_packets(Path(tmp),parent,seal))
        native.duties(parent,seal,packets)
        for i in range(3):
            bad=deepcopy(packets)
            del bad[role][i]
            reject(lambda:native.duties(parent,seal,bad))
            bad=deepcopy(packets)
            bad[role][i]['signatures']=packets[role][(i+1)%3]['signatures']
            reject(lambda:native.duties(parent,seal,bad))
        print('PASS signed collector and six missing or substituted duty refusals')


if __name__=='__main__':
    test(Path(sys.argv[1]))
