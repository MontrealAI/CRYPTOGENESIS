"""Offline signer-free TEST archive. Native verification is mandatory, including on reopen."""
import base64
import fcntl
import hashlib
import json
import sqlite3
import zlib
from contextlib import contextmanager

from cryptogenesis import history, submission, wallet_network
from crosscheck import engine
from proof_mirror import LIMIT, PARTS, RAW, raw, cid, require

PAGE = 16
SCHEMA = 'join-proof-page-1'
COLUMNS = ('seals', 'receipts', 'checkpoints')


def key(k):
    require(type(k) is str and RAW.fullmatch(k), 'Raw CID required')
    return k


def canonical(data):
    require(type(data) is bytes and len(data) <= LIMIT, 'Oversize object')
    value = json.loads(data)
    require(raw(value) == data, 'Noncanonical encoding')
    return value


def checked(k, data):
    require(type(data) is bytes and len(data) <= LIMIT and cid(data) == key(k), 'Object mismatch')
    return data


def unpack(k, compressed):
    z = zlib.decompressobj()
    data = z.decompress(compressed, LIMIT + 1)
    require(z.eof and not z.unused_data, 'Wrong compression framing')
    return checked(k, data)


def pages(manifest_bytes, root, start=0):
    """Bridge from a pinned legacy root. The segmented path does not require a manifest."""
    m = canonical(checked(root, manifest_bytes))
    require(set(m) == {'profile', 'schema', *PARTS} and m['schema'] == 'join-native-history-1',
            'Unrecognized history')
    n = len(m['seals'])
    require(0 <= start < n and all(type(m[k]) is list and len(m[k]) == n for k in COLUMNS),
            'Malformed manifest')
    for off in range(start, n, PAGE):
        yield raw(dict(schema=SCHEMA, profile=m['profile'], first=off+1,
                       triples=[[m[k][j] for k in COLUMNS] for j in range(off, min(n, off+PAGE))]))


class Transactions:
    """Disk-backed duplicate detection for the reference observer, rebuilt on cold start."""
    def __init__(self, db):
        self.db = db
        db.execute('CREATE TEMP TABLE seen(id TEXT PRIMARY KEY, h INTEGER) WITHOUT ROWID')

    def __contains__(self, tx):
        return self.db.execute('SELECT 1 FROM seen WHERE id=?', (tx,)).fetchone() is not None

    def __setitem__(self, tx, h):
        self.db.execute('INSERT INTO seen VALUES (?,?)', (tx,h))


class Store:
    def __init__(self, db, pins, floor):
        self.db, self.pins, self.profile, self.node = db, pins, None, None
        self.failed = False
        self.verified = 0
        self.fetched = 0
        db.execute('CREATE TEMP TABLE allowed(id TEXT PRIMARY KEY) WITHOUT ROWID')
        require(__debug__ and pins['height'] == 1, 'Expected first checkpoint')
        engine.keyless()
        row = db.execute('SELECT profile FROM setup').fetchone()
        if not row:
            require(floor is None, 'Missing retained floor')
            return
        require(floor is not None, 'External retained floor required')
        self.start(row[0], None)
        for h, seal, receipts, cp in db.execute('SELECT * FROM blocks ORDER BY h'):
            require(h == self.verified + 1, 'Missing row')
            self.advance((seal, receipts, cp), None)
        self.confirm(*floor)
        require(self.verified >= floor[0] >= 1, 'Retained history rollback')

    def get(self, k):
        require(not self.failed, 'Reopen after interruption')
        require(not self.db.in_transaction and self.db.execute(
            'SELECT 1 FROM allowed WHERE id=?', (key(k),)).fetchone(), 'Unverified CID')
        return self._read(k)

    def _read(self, k):
        row = self.db.execute('SELECT data FROM objects WHERE id=?', (key(k),)).fetchone()
        require(row is not None, 'Object unavailable')
        return unpack(k, row[0])

    def take(self, k, fetch):
        if fetch and not self.db.execute('SELECT 1 FROM objects WHERE id=?', (key(k),)).fetchone():
            data = checked(k, fetch(k))
            self.db.execute('INSERT INTO objects VALUES (?,?)', (k, zlib.compress(data, 1)))
            self.fetched += 1
        else:
            data = self._read(k)
        return canonical(data)

    def start(self, profile, fetch):
        p = self.take(profile, fetch)
        pins = self.pins
        require(set(p) == {'chain','genesis','policy','pin'} and
                p['chain'] == pins['chain'] and p['pin'] == pins['pin'], 'Wrong profile')
        history.require_dual_family_witnesses(p['policy'])
        descriptor = dict(schema=wallet_network.PROFILE, chain_id=pins['chain'],
                          genesis=p['genesis'], witness_policy=p['policy'],
                          witness_pin=pins['pin'], minimum_height=1)
        self.node = engine.Node(None, dict(profile=descriptor, pin=wallet_network.profile_pin(descriptor),
                                           first=pins['head']))
        self.node.seen = Transactions(self.db)
        self.profile = profile
        self.db.execute('INSERT INTO allowed VALUES (?)', (profile,))
        if fetch:
            self.db.execute('INSERT INTO setup VALUES (1,?)', (profile,))

    def advance(self, triple, fetch):
        n = self.node
        h = self.verified + 1
        require(len(triple) == 3, 'Expected three CIDs')
        seal, receipts, cp = [self.take(k, fetch) for k in triple]
        block = seal['native_block']
        anchor, keys = n.authenticate(cp, archived=True)
        if h == 1:
            history._observes_history(keys)(n.chain, None)
        n.advance(h, cp, seal, keys)
        history._observes_history(keys, anchor)(n.chain, block)
        n.finish(cp, anchor)
        require(n.chain.chain_id == self.pins['chain'], 'Chain identity')
        require(type(receipts) is list, 'Receipt list required')
        for item, proof in zip(block['body']['transactions'], receipts, strict=True):
            tx = submission.transaction_id(item)
            packet = submission.browser_settlement(n.chain, cp, lambda _:block['body'], tx, h,
                                                     at_unix=cp['statement']['issued_at'])
            require(engine.digest(proof) == engine.digest(dict(packet=packet, certificate=block['certificate'])),
                    'Settlement mismatch')
        if fetch:
            self.db.execute('INSERT INTO blocks VALUES (?,?,?,?)', (h, *triple))
        self.db.executemany('INSERT OR IGNORE INTO allowed VALUES (?)', ((k,) for k in triple))
        self.verified = h
        if h == 1:
            require(n.chain.tip == self.pins['tip'], 'Wrong start')
            self.confirm(1, self.pins['cid'])

    def append(self, data, fetch, expected=None):
        """Commit one small page at a time. On failure discard in-memory state and reopen."""
        require(not self.failed and callable(fetch), 'Unusable session')
        try:
            p = canonical(data)
            require(set(p) == {'schema','first','profile','triples'} and p['schema'] == SCHEMA
                    and type(p['first']) is int and p['first'] == self.verified+1
                    and type(p['triples']) is list and 1 <= len(p['triples']) <= PAGE,
                    'Wrong page or height')
            with self.db:
                if self.node is None:
                    self.start(p['profile'], fetch)
                require(p['profile'] == self.profile, 'Profile changed')
                for triple in p['triples']:
                    require(type(triple) is list, 'Tuple required')
                    self.advance(triple, fetch)
                if expected is not None:
                    require(expected[0] == self.verified, 'Wrong page boundary')
                    self.confirm(*expected)
        except BaseException:
            self.failed = True
            raise

    def page(self, first, count=PAGE):
        """Export a bounded range. Recipient must run native replay, even for a valid page CID."""
        require(not self.failed and not self.db.in_transaction and 1 <= first <= self.verified and 1 <= count <= PAGE, 'Range')
        rows = self.db.execute('SELECT seals,receipts,checkpoints FROM blocks WHERE h>=? ORDER BY h LIMIT ?',
                               (first, count)).fetchall()
        return raw(dict(schema=SCHEMA, first=first, profile=self.profile, triples=rows))

    def historical(self, h, root):
        require(not self.db.in_transaction, 'Verification in progress')
        self.confirm(h, root)
        yield from self._manifest(h)

    def _manifest(self, h):
        """Reproduce exact legacy bytes on demand from three ordered cursors."""
        require(not self.failed and type(h) is int and 1 <= h <= self.verified, 'Unverified height')
        yield b'{"checkpoints":['
        for column in ('checkpoints','receipts','seals'):
            if column == 'receipts':
                yield b'],"profile":' + raw(self.profile) + b',"receipts":['
            if column == 'seals':
                yield b'],"schema":"join-native-history-1","seals":['
            n = 0
            for (ref,) in self.db.execute('SELECT '+column+' FROM blocks WHERE h<=? ORDER BY h', (h,)):
                yield (b',' if n else b'') + raw(key(ref))
                n += 1
            require(n == h, 'Missing references')
        yield b']}'

    def confirm(self, h, root):
        d = hashlib.sha256()
        for chunk in self._manifest(h):
            d.update(chunk)
        actual = 'b'+base64.b32encode(bytes([1,85,18,32])+d.digest()).decode().lower().rstrip('=')
        require(actual == key(root), 'Wrong pinned root')


@contextmanager
def opened(directory, pins, max_bytes, floor=None):
    """Use a dedicated private directory. Limit the main file, reserve journal space separately."""
    import os
    engine.private(directory)
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = directory / 'archive.sqlite'
        fresh = not path.exists()
        require(not path.is_symlink() and (not fresh or floor is None), 'Missing or unsafe archive')
        db = sqlite3.connect(path)
        try:
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA temp_store=FILE')
            db.execute('PRAGMA cache_size=-2048')
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2*LIMIT)
            count = max_bytes // db.execute('PRAGMA page_size').fetchone()[0]
            require(type(count) is int and count >= 4 and db.execute(f'PRAGMA max_page_count={count}').fetchone()[0] == count,
                    'Storage budget')
            if fresh:
                db.executescript('''
                  BEGIN;
                  CREATE TABLE setup(slot INTEGER PRIMARY KEY CHECK(slot=1), profile TEXT NOT NULL);
                  CREATE TABLE objects(id TEXT PRIMARY KEY, data BLOB NOT NULL);
                  CREATE TABLE blocks(h INTEGER PRIMARY KEY, seals TEXT, receipts TEXT, checkpoints TEXT);
                  PRAGMA user_version=1;
                  COMMIT;
                ''')
            require(db.execute('PRAGMA user_version').fetchone() == (1,), 'Unknown store version')
            instance = Store(db, pins, floor)
            db.commit()
            yield instance
        finally:
            db.close()
    finally:
        os.close(fd)
