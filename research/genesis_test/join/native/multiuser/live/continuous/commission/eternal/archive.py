"""Signer-free TEST archive. One local writer. Caller supplies independent pins and floor."""
import json
from pathlib import Path
import shutil
import sqlite3
import sys

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3]), str(HERE.parents[5]/'web'), str(HERE.parents[9])]
from exercise import cid, raw
from port import (StandardNativeLedger, browser_access, c, digest, history,
                  submission, transaction_id, verify_certified)

PARTS = ('seals', 'receipts', 'checkpoints')
MAX_ROW = 8 << 20


def check(ok, why):
    if not ok:
        raise ValueError(why)


def profile_of(doc):
    return {k: doc[k] for k in ('chain', 'genesis', 'pin', 'policy')}


def at(doc, h):
    return {k: doc[k][h-1] for k in PARTS}


class Archive:
    def __init__(self, path, profile, pins, floor, *, budget, reserve=64 << 20):
        check(__debug__ and type(budget) is int and budget > 0 and
              type(reserve) is int and reserve >= 0, 'Invalid limits')
        self.path = Path(path)
        self.reserve = reserve
        self.profile = json.loads(raw(profile))
        self.pins = json.loads(raw(pins))
        self.chain = StandardNativeLedger(self.profile['genesis'], c)
        check(browser_access.test_network(self.chain) and
              self.chain.chain_id == profile['chain'] == pins['chain'] and
              profile['pin'] == pins['pin'] and pins['height'] == 1, 'Wrong TEST binding')
        history.require_dual_family_witnesses(profile['policy'])
        self.previous = None
        self.profile_id = cid(raw(profile))
        self.link = None
        self.db = sqlite3.connect(self.path, timeout=1)
        try:
            info = self.path.stat(follow_symlinks=False)
            self.inode = (info.st_dev, info.st_ino)
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_ROW + 4096)
            self.db.execute('pragma synchronous=FULL')
            page = self.db.execute('pragma page_size').fetchone()[0]
            pages = budget // page
            check(pages >= 8 and self.db.execute(f'pragma max_page_count={pages}').fetchone()[0]
                  <= pages, 'Archive budget exhausted')
            self.page_size = page
            self.pages = pages
            with self.db:
                self.db.execute('create table if not exists binding(id integer primary key, data blob)')
                self.db.execute('create table if not exists proofs(h integer primary key, tx text unique not null, chunk text unique not null, data blob)')
                binding = raw(dict(profile=profile, pins=pins))
                self.db.execute('insert or ignore into binding values(1,?)', (binding,))
                check(self.db.execute('select data from binding where id=1').fetchone()[0]
                      == binding, 'Wrong archive')
            self.db.execute('begin')
            for h, tx, chunk, data in self.db.execute('select h,tx,chunk,data from proofs order by h'):
                check(h == self.chain.height+1, 'Gap')
                self._advance(data, (tx, chunk))
            check(raw(self.floor()) == raw(floor), 'Mismatch with independent recovery floor')
            self.db.commit()
            self.identity = self.availability()
        except BaseException:
            self.close()
            raise

    def availability(self):
        """A cheap local admission check. Never replace replay with this check."""
        try:
            info = self.path.stat(follow_symlinks=False)
            free = shutil.disk_usage(self.path.parent).free
        except OSError:
            return None
        if (info.st_dev, info.st_ino) != self.inode:
            return None
        # Reserve one maximum-size row and space for index growth. The
        # transactional write remains authoritative if free space changes.
        margin = MAX_ROW + 64*self.page_size
        if (info.st_size + margin > self.pages*self.page_size or
                free < self.reserve + 3*margin + (1 << 20)):
            return None
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns

    def close(self):
        self.identity = None
        self.db.close()

    def floor(self):
        if self.chain.height:
            return dict(chain=self.chain.chain_id, height=self.chain.height,
                        tip=self.chain.tip, link=self.link)
        return None

    def _advance(self, data, expected=None):
        check(len(data) <= MAX_ROW, 'Oversize row')
        row = json.loads(data)
        check(set(row) == set(PARTS) and raw(row) == data, 'Noncanonical row')
        old = self.chain
        h = old.height + 1
        cp = row['checkpoints']
        when = cp['statement']['issued_at']
        anchor, keys = history.authenticate(self.profile['policy'], self.profile['pin'], cp,
            at_unix=when, minimum_height=h, previous=self.previous, backend=c)
        if h == 1:
            history._observes_history(keys)(old, None)
            manifest = dict(schema='join-native-history-1', profile=self.profile_id,
                            **{k: [cid(raw(row[k]))] for k in PARTS})
            check(cid(raw(manifest)) == self.pins['cid'] and digest(cp) == self.pins['head']
                  and anchor['block_id'] == self.pins['tip'], 'First root mismatch')
        block = row['seals']['native_block']
        new = verify_certified(old, row['seals'], witness_keys=keys)
        history._observes_history(keys, anchor)(new, block)
        receipt = old.fork().commit(block)
        check(new.state_commitment() == receipt['state_root'] and
              new.height == anchor['height'] == h and new.tip == anchor['block_id'], 'Divergence')
        tx, = block['body']['transactions']
        txid = transaction_id(tx)
        packet = submission.browser_settlement(new, cp, lambda _: block['body'], txid, h, at_unix=when)
        check(raw(row['receipts']) == raw([dict(packet=packet, certificate=block['certificate'])]),
              'Receipt mismatch')
        link = cid(raw(dict(schema='node-native-chunk-1', profile=self.profile_id,
                            height=h, previous=self.link, **{k: cid(raw(row[k])) for k in PARTS})))
        if expected is None:
            if shutil.disk_usage(self.path.parent).free < self.reserve + 3*len(data) + (1 << 20):
                raise OSError('Archive reserve reached')
            with self.db:
                self.db.execute('insert into proofs values(?,?,?,?)', (h, txid, link, data))
        else:
            check((txid, link) == expected, 'Damaged transaction index')
        self.chain, self.previous, self.link = new, anchor, link

    def append(self, data):
        self.identity = None
        self._advance(data)
        self.identity = self.availability()
        return self.floor()

    def after(self, height, count=4):
        check(type(height) is int and 0 <= height <= self.chain.height and
              type(count) is int and 1 <= count <= 16, 'Invalid page')
        for data, in self.db.execute('select data from proofs where h>? and h<=? order by h limit ?',
                                     (height, self.chain.height, count)):
            yield data

    def objects(self, height):
        """One linked NODE chunk and the three original raw CID objects."""
        check(type(height) is int and 1 <= height <= self.chain.height, 'Bad height')
        chunk, prior, data = self.db.execute(
            'select p.chunk,q.chunk,p.data from proofs p left join proofs q on q.h=p.h-1 where p.h=?',
            (height,)).fetchone()
        row = json.loads(data)
        payload = {k: raw(row[k]) for k in PARTS}
        obj = raw(dict(schema='node-native-chunk-1', profile=self.profile_id,
                       height=height, previous=prior, **{k: cid(v) for k, v in payload.items()}))
        check(cid(obj) == chunk, 'Broken link')
        return {chunk: obj, **{cid(v): v for v in payload.values()}}

    def receive(self, chunk, fetch):
        """Fetch is a bounded byte reader. The remote chunk is only a hint."""
        def get(key):
            buf = fetch(key)
            check(len(buf) <= MAX_ROW and cid(buf) == key, 'CID mismatch')
            value = json.loads(buf)
            check(raw(value) == buf, 'Encoding mismatch')
            return value
        hint = get(chunk)
        expected = dict(schema='node-native-chunk-1', profile=self.profile_id,
                        height=self.chain.height+1, previous=self.link,
                        **{k: hint[k] for k in PARTS})
        check(raw(hint) == raw(expected), 'Non-extending chunk')
        return self.append(raw({k: get(hint[k]) for k in PARTS}))

    def lookup(self, txid):
        """Return a proof for independent verification, never a live balance."""
        result = self.db.execute('select h,data from proofs where tx=? and h<=?',
                                 (txid, self.chain.height)).fetchone()
        if result is None:
            raise KeyError(txid)
        return result

    def legacy_root(self):
        """Reconstruct the original JOIN manifest on demand, without storing every prefix."""
        m = dict(schema='join-native-history-1', profile=cid(raw(self.profile)),
                 **{k: [] for k in PARTS})
        for data, in self.db.execute('select data from proofs where h<=? order by h',
                                     (self.chain.height,)):
            row = json.loads(data)
            for k in PARTS:
                m[k].append(cid(raw(row[k])))
        return cid(raw(m))
