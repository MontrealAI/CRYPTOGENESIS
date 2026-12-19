"""Disposable TEST only. Fenced writer and two independently replayed local proof stores."""
import fcntl
import json
from pathlib import Path
import shutil
import sqlite3
import time

import port as p
from proof_mirror import cid, raw
from commission.eternal.archive import Archive, at, profile_of, check

BUDGET = 128 << 20
RESERVE = 128 << 20
GRANT_LIMIT = 2
SPONSOR_FLOOR = 1000


def fence():
    file = open('commission.lock', 'a+b')
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return file
    except BaseException:
        file.close()
        raise


def stamp(path):
    s = path.stat(follow_symlinks=False)
    return s.st_dev, s.st_ino


def journals(n):
    files = []
    for s in n.seats:
        check(s.db is None and not s.queue.pending(), 'Unresolved signer round')
        check(s.ledger.tip == n.lab.current.tip, 'Seat disagrees')
        files += [s.path_base/'local/ledger.sqlite3', s.path_base/'pending.db']
        files.extend(s.path_base/f'round-{h}.db' for h in range(1, s.ledger.height+1))
    check(all(f.is_file() and not f.is_symlink() and f.stat().st_size for f in files), 'Missing journal')
    return {str(f): stamp(f) for f in files}


class Handover:
    def __init__(self, n, tmp):
        self.n = n
        self.tmp = tmp
        self.offline = set()
        self.paused = True
        self.reserve = RESERVE
        self.clock = time.time
        self.handled = []
        self.profile = profile_of(n.doc)
        first = at(n.doc, 1)
        manifest = dict(schema='join-native-history-1', profile=cid(raw(self.profile)),
                        **{key: [cid(raw(value))] for key, value in first.items()})
        cp = first['checkpoints']
        self.pins = dict(height=1, chain=n.doc['chain'], tip=cp['statement']['block_id'],
                         head=p.digest(cp), pin=n.doc['pin'], cid=cid(raw(manifest)))
        self.copies = self.open(None)
        for h in range(1, n.lab.current.height+1):
            self.append(h)

    def open(self, floor):
        return [Archive(self.tmp/name, self.profile, self.pins, floor, budget=BUDGET)
                for name in ('primary.sqlite', 'replica.sqlite')]

    def append(self, h):
        a, b = self.copies
        a.append(raw(at(self.n.doc, h)))
        objects = a.objects(h)
        b.receive(a.link, objects.__getitem__)
        check(a.floor() == b.floor() and b.chain.height == h and b.chain.tip == self.n.doc['checkpoints'][h-1]['statement']['block_id'], 'Replica divergence')

    def cutover(self):
        # The controller is the sole owner. It never copies a signing database.
        n = self.n
        check(self.paused and n.lab.current.height == 8, 'Expected drained disposable boundary')
        try:
            other = fence()
        except BlockingIOError:
            pass
        else:
            other.close()
            raise ValueError('Second writer admitted')
        mark = journals(n)
        floor = self.copies[0].floor()
        state = raw(n.lab.current.state)
        original = self.copies[0].legacy_root()
        first_id = p.transaction_id(n.doc['seals'][0]['native_block']['body']['transactions'][0])
        receipt = self.copies[0].lookup(first_id)
        for archive in self.copies:
            archive.close()
        for seat in n.seats:
            seat.store.close()
            seat.queue.close()
        self.copies = self.open(floor)
        for archive in self.copies:
            check(archive.lookup(first_id) == receipt and archive.legacy_root() == original
                  and raw(archive.chain.state) == state and archive.chain.chain_id == n.doc['chain'],
                  'Changed receipt, ownership, balances, nonces or obligations')
        for seat in n.seats:
            seat._open()
            check(raw(seat.ledger.state) == state, 'Seat state changed')
        check(journals(n) == mark, 'Journal replaced')
        self.boundary = dict(floor=floor, legacy=original, receipt=first_id, state=p.digest(n.lab.current.state),
                             genesis=p.digest(n.doc['genesis']), journal_files=len(mark), second_writer=False)
        print('REOPEN verified full state and original journals', self.boundary)
        self.paused = False

    def can_write(self):
        n = self.n
        if self.paused or self.offline or len(n.seats) < 3:
            return False
        when = self.clock()
        st = n.doc['checkpoints'][-1]['statement']
        if not st['issued_at'] <= when < st['valid_until']:
            return False
        if shutil.disk_usage(self.tmp).free < self.reserve:
            return False
        a, b = self.copies
        return (a.floor() == b.floor() and a.chain.tip == n.lab.current.tip and
                a.chain.height == n.lab.current.height and all(
                c.identity is not None and c.availability() == c.identity and
                c.db.execute('pragma max_page_count').fetchone() == (c.pages,) for c in self.copies)
                and all(s.ledger.tip == n.lab.current.tip and s.db is None for s in n.seats))

    def reconcile(self, db):
        # Only an exact certified item present on both replays can clear an uncertain request.
        pending = db.execute('select tid from pending').fetchall()
        for tid, in pending:
            h, data = self.copies[0].lookup(tid)
            check(self.copies[1].lookup(tid) == (h, data), 'Missing recovery proof')
            obj = json.loads(data)
            proof = raw(dict(seal=obj['seals'], cp=obj['checkpoints'], receipt=obj['receipts'][0]))
            check(db.execute('select height,cid,body from blocks where tid=?', (tid,)).fetchone()
                  == (h, cid(proof), proof), 'Unresolved outcome')
            with db:
                db.execute('delete from pending where tid=?', (tid,))
            self.handled.append(tid)

    def resume_index(self, db, tid):
        self.paused = True
        before = journals(self.n)
        check(db.execute('select tid from pending').fetchall() == [(tid,)], 'Lost pending ID')
        db.close()
        db = sqlite3.connect((self.tmp/'index.db').as_uri()+'?mode=rw', uri=True)
        check(db.execute('pragma integrity_check').fetchall() == [('ok',)], 'Unusable index')
        self.reconcile(db)
        check(journals(self.n) == before and self.handled == [tid], 'Wrong recovery')
        self.paused = False
        print('Reconciled after durable index reopen', tid)
        return db

    def close(self):
        for copy in self.copies:
            copy.close()


async def refusal_checks(n, page, payment):
    gate = n.gate
    async def paused(reason):
        code = await page.evaluate("""async()=> (await fetch('https://localhost:8892/turn/test',
            {method:'POST', credentials:'omit',redirect:'error'})).status""")
        check(code == 503, reason)
        check(await page.evaluate("async a=>call('verify_old(*v)',[await block(a.cid),a.id])", payment),
              'Historical proof inaccessible')
        print('PAUSE and receipt PASS', reason)

    replica = gate.copies[1]
    hidden = gate.tmp/'withdrawn'
    replica.path.rename(hidden)
    await paused('replica offline')
    hidden.rename(replica.path)
    # Verify all rows from disk again before admitting a replacement inode or changed metadata.
    floor = gate.copies[0].floor()
    gate.close()
    gate.copies = gate.open(floor)
    db = gate.copies[1].db
    full = db.execute('pragma page_count').fetchone()[0]
    check(db.execute(f'pragma max_page_count={full}').fetchone() == (full,), 'Quota setup')
    await paused('replica page quota full')
    pages = gate.copies[1].pages
    check(db.execute(f'pragma max_page_count={pages}').fetchone() == (pages,), 'Quota recovery')
    gate.reserve = shutil.disk_usage(gate.tmp).total + 1
    await paused('no reservable storage')
    gate.reserve = RESERVE
    gate.clock = lambda: n.doc['checkpoints'][-1]['statement']['valid_until']
    await paused('expired witness clock')
    gate.clock = time.time
    before = journals(n)
    for seat in n.seats[2:]:
        seat.queue.close()
        seat.store.close()
        gate.offline.add(seat.identity)
    await paused('two seats stopped')
    for seat in n.seats[2:]:
        seat._open()
        gate.offline.remove(seat.identity)
    check(journals(n) == before and gate.can_write(), 'Unsafe recovery')
