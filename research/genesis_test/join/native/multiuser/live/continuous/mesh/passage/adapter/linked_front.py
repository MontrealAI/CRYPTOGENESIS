"""Optional signer-free v1 → linked hint adapter for the pinned loopback front.

A routing projection cannot attest liveness or settlement. The browser still
checks every native certificate, receipt, account transition and renewal.
"""
import asyncio
import base64
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import stat
import sys

from aiohttp import web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'app'))
from projection import envelope

FRONTS = '7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1'
CID = re.compile('bafkrei[a-z2-7]{52}')
PARTS = ('seals', 'checkpoints', 'receipts')
LIMIT = 1048576  # existing v1 raw object and upstream front limits


def require(ok, message):
    if not ok:
        raise ValueError(message)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode()


def sha(data):
    return sha256(data).hexdigest()


def cid(data):
    return 'b'+base64.b32encode(bytes([1, 85, 18, 32])+sha256(data).digest()).decode().lower().rstrip('=')


def read(path, bound=LIMIT):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= bound, 'Object size')
        buf = stream.read(bound+1)
        require(len(buf) == info.st_size, 'Changing object')
        return buf


def directory(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
            'Canonical directory required')
    return path


class Index:
    """Store one immutable routing header per height in a private SQLite sidecar."""

    def __init__(self, public, cache, pin, room, quota):
        self.public = directory(public)
        cache = directory(cache)
        require(not self.public.is_relative_to(cache) and not cache.is_relative_to(self.public)
                and not cache.stat().st_mode & 0o077, 'Separate private cache required')
        self.path = cache/'headers.sqlite'
        require(not self.path.is_symlink(), 'Direct cache file required')
        require(type(quota) is int and quota > 0, 'Explicit cache capacity required')
        self.quota = quota
        data = read(self.public/'pins', 16384)
        require(sha(data) == pin, 'Pin digest')
        self.pins = json.loads(data)
        self.room = room
        session = dict(pins=self.pins, source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                       launch='pq-only-valueless-v1', rounds='standard-dual-pq-rounds-v2',
                       providers=['https://localhost:8765'], relays=['https://localhost:8765'],
                       direct=False, ice=[], purpose='continuous-test')
        require(sha(raw(session)) == room, 'Different TEST room')
        with closing(self.db()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS binding(room TEXT NOT NULL)')
            if db.execute('SELECT room FROM binding').fetchone() is None:
                db.execute('INSERT INTO binding VALUES(?)', (room,))
            require(db.execute('SELECT room FROM binding').fetchall() == [(room,)], 'Different cache')
            db.execute('CREATE TABLE IF NOT EXISTS chunks('
                       'height INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, payload BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS head('
                       'room TEXT PRIMARY KEY, v1 TEXT NOT NULL, entry BLOB NOT NULL)')

    def db(self):
        db = sqlite3.connect(self.path, timeout=2)
        try:
            pages = self.quota // db.execute('PRAGMA page_size').fetchone()[0]
            require(pages and db.execute(f'PRAGMA max_page_count={pages}').fetchone()[0] <= pages,
                    'Cache capacity')
            db.execute('PRAGMA synchronous=FULL')
            return db
        except BaseException:
            db.close()
            raise

    def public_object(self, key):
        require(CID.fullmatch(key), 'Object name')
        data = read(self.public/key)
        require(cid(data) == key, 'Public object mismatch')
        value = json.loads(data)
        require(data == raw(value), 'Noncanonical object')
        return value

    def get(self, key):
        require(CID.fullmatch(key), 'Chunk name')
        with closing(self.db()) as db:
            row = db.execute('SELECT payload FROM chunks WHERE key=?', (key,)).fetchone()
        if row is None:
            return None
        require(len(row[0]) <= 4096 and cid(row[0]) == key, 'Corrupt chunk')
        return row[0]

    def project(self, data):
        # The original edge has already applied its own publisher and lease checks.
        require(len(data) <= LIMIT, 'Existing upstream response limit')
        f = json.loads(data)
        require(type(f['closed']) is bool and type(f['online']) is int and 0 <= f['online'] <= 4
                and all(type(f[k]) is int and 0 <= f[k] <= 2**53-1 for k in ('beat', 'until'))
                and (f['pending'] is None or (isinstance(f['pending'], str) and
                     re.fullmatch('[0-9a-f]{64}', f['pending'])))
                and (f['renewal'] is None or (isinstance(f['renewal'], str) and
                     CID.fullmatch(f['renewal']))), 'Invalid publisher metadata')
        rows = f['entries']
        require(isinstance(rows, list) and rows and rows[0]['cid'] == self.pins['cid'] and
                rows[0]['chain'] == self.pins['chain'], 'First root')
        n, end = len(rows), rows[-1]
        require(end['height'] == n and end['chain'] == self.pins['chain'], 'Wrong height or chain')
        with closing(self.db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            last = db.execute('SELECT v1,entry FROM head WHERE room=?', (self.room,)).fetchone()
            prior = json.loads(last[1]) if last else None
            start = prior['height'] if prior else 0
            require(n >= start, 'Feed regressed')
            if prior:
                require(rows[start-1]['cid'] == last[0], 'Feed prefix changed')
                found = db.execute('SELECT key,payload FROM chunks WHERE height=?', (start,)).fetchone()
                require(found and found[0] == prior['chunk'] == cid(found[1]) and
                        prior['cid'] == last[0] and prior['chain'] == end['chain'], 'Damaged cache head')
            if start == n:
                require(all(end[k] == prior[k] for k in ('ids', 'requests')), 'Terminal IDs changed')
                linked = prior
            else:
                linked = self.extend(db, end, n, prior)
                db.execute('INSERT OR REPLACE INTO head VALUES(?,?,?)',
                           (self.room, end['cid'], raw(linked)))
            # Keep only terminal IDs. Never set or extend the publisher's lease here.
            return raw(envelope(dict(f, entries=[linked])))

    def extend(self, db, end, n, prior):
        m = self.public_object(end['cid'])
        require(set(m) == {'profile', 'schema', *PARTS} and m['schema'] == 'join-native-history-1'
                and CID.fullmatch(m['profile']) and all(isinstance(m[k], list) and len(m[k]) == n
                and all(CID.fullmatch(v) for v in m[k]) for k in PARTS), 'Invalid v1 manifest')

        def prefix(h):
            return cid(raw(dict(m, **{k: m[k][:h] for k in PARTS})))

        require(prefix(1) == self.pins['cid'], 'First manifest')
        start = prior['height'] if prior else 0
        if prior:
            require(prefix(start) == prior['cid'], 'Rewritten history')
        previous = prior['chunk'] if prior else None
        for i in range(start, n):
            chunk = raw(dict(schema='node-native-chunk-1', profile=m['profile'], height=i+1,
                             previous=previous, **{k: m[k][i] for k in PARTS}))
            previous = cid(chunk)
            db.execute('INSERT INTO chunks VALUES(?,?,?)', (i+1, previous, chunk))

        cp = self.public_object(m['checkpoints'][-1])['statement']
        body = self.public_object(m['seals'][-1])['native_block']['body']
        receipts = self.public_object(m['receipts'][-1])
        require(cp['chain_id'] == body['chain_id'] == self.pins['chain'] and
                cp['height'] == body['height'] == n and cp['state_root'] == body['state_root'],
                'Tip and checkpoint disagree')
        txs = body['transactions']
        require(end['ids'] == [sha(raw(tx)) for tx in txs] ==
                [receipt['packet']['id'] for receipt in receipts] and
                end['requests'] == [sha(raw(tx['body'])) for tx in txs], 'Unbound terminal IDs')
        return dict(chain=end['chain'], height=n, cid=end['cid'], ids=end['ids'],
                    requests=end['requests'], tip=cp['block_id'], chunk=previous)


def middleware(index):
    @web.middleware
    async def linked(req, handler):
        if req.method != 'GET':
            return await handler(req)
        try:
            if req.path == '/feed/'+index.room and req.query_string != 'format=v1':
                response = await handler(req)
                if response.status != 200:
                    return response
                data = await asyncio.to_thread(index.project, bytes(response.body))
                return web.Response(body=data, content_type='application/json')
            if req.path.startswith('/ipfs/') and CID.fullmatch(req.path[6:]):
                data = await asyncio.to_thread(index.get, req.path[6:])
                if data is not None:
                    return web.Response(body=data, content_type='application/octet-stream')
        except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError,
                RecursionError, sqlite3.Error):
            raise web.HTTPServiceUnavailable() from None
        return await handler(req)
    return linked


def verify_client(client, client_pin):
    record = read(client.parent/'PASSAGE.json')
    require(sha(record) == client_pin, 'Unexpected browser inventory')
    build = json.loads(record)
    require(build['schema'] == 'sovereign-browser-linked-test-1' and build['fronts'] == FRONTS,
            'Different browser base')
    require(client.name == 'web' and not any(p.is_symlink() for p in client.rglob('*')),
            'Direct web tree required')
    actual = {}
    for path in client.rglob('*'):
        if path.is_dir():
            continue
        require(path.is_file(), 'Regular client files only')
        with path.open('rb') as stream:
            h = sha256()
            while part := stream.read(262144):
                h.update(part)
        actual[str(path.relative_to(client))] = h.hexdigest()
    require(actual == build['files'], 'Different static client')


def application(fronts, port, room, ca, client, client_pin, public, cache, pin, quota):
    """Use an independently verified static client and the exact base front."""
    fronts, client = directory(fronts), directory(client)
    record = read(fronts/'FRONTS.json')
    require(sha(record) == FRONTS, 'Unexpected base build')
    source = fronts/'front.py'
    require(sha(read(source)) == json.loads(record)['files']['front.py'], 'Different front')
    verify_client(client, client_pin)
    public, cache = directory(public), directory(cache)
    require(not cache.is_relative_to(client) and not client.is_relative_to(cache)
            and not public.is_relative_to(client) and not client.is_relative_to(public),
            'Isolate the browser directory')
    index = Index(public, cache, pin, room, quota)
    front = runpy.run_path(str(source))
    app = front['application'](port, room, ca, client)
    # Existing Host check and concurrency cap stay outermost.
    app.middlewares.append(middleware(index))
    return app
