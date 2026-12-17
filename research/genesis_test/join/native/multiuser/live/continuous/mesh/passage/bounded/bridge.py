"""Signer-free TEST gateway extension and input to the independent Beacon follower."""
import asyncio
from contextlib import closing
import gzip
import json
from pathlib import Path
import re
import runpy
import sqlite3
import sys
import threading

from aiohttp import web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from source import Manifest, opened, PAGE, snapshot, closed
from linked_front import (CID, FRONTS, Index, cid, directory, envelope, raw, read,
                          require, sha, verify_client)

CLIENT = 'd9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'
ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError,
          OverflowError, sqlite3.Error)
GZIP = re.compile(r'gzip(?:\s*;\s*q=(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?))?', re.I)


def encode(data, accept):
    """Negotiate only explicit gzip on immutable public objects. CID covers decoded bytes."""
    items = [GZIP.fullmatch(x.strip()) for x in accept.split(',')]
    matches = [m for m in items if m]
    if len(matches) == 1 and float(matches[0][1] or 1) > 0:
        packed = gzip.compress(data, compresslevel=1, mtime=0)
        if len(packed) < len(data):
            return packed, True
    return data, False


class Bridge(Index):
    def __init__(self, *args):
        super().__init__(*args)
        self.lock = threading.Lock()
        with closing(self.db()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS progress('
                       'room TEXT PRIMARY KEY, root TEXT, terminal INTEGER, cursor INTEGER, chunk TEXT)')

    def terminal(self, row, proof):
        cp = self.public_object(proof['checkpoints'])['statement']
        body = self.public_object(proof['seals'])['native_block']['body']
        receipts = self.public_object(proof['receipts'])
        txs = body['transactions']
        require(cp['chain_id'] == body['chain_id'] == self.pins['chain'] and
                cp['height'] == body['height'] == row['height'] and
                cp['state_root'] == body['state_root'] and
                row['ids'] == [sha(raw(tx)) for tx in txs] ==
                [r['packet']['id'] for r in receipts] and
                row['requests'] == [sha(raw(tx['body'])) for tx in txs], 'Unbound terminal entry')
        return cp['block_id']

    @staticmethod
    def at(db, height, key):
        row = db.execute('SELECT key,payload FROM chunks WHERE height=?', (height,)).fetchone()
        require(row and len(row[1]) <= 4096 and key == row[0] == cid(row[1]),
                'Damaged retained header')

    def advance(self, end, db, on_page):
        n, root = end['height'], end['cid']
        stored = db.execute('SELECT v1,entry FROM head WHERE room=?', (self.room,)).fetchone()
        prior = json.loads(stored[1]) if stored else None
        start, previous = (prior['height'], prior['chunk']) if prior else (0, None)
        require(n >= start, 'Publisher regressed')
        if prior:
            require(prior['cid'] == stored[0] and prior['chain'] == self.pins['chain'],
                    'Changed cache binding')
            self.at(db, start, previous)
            if start == n:
                require(all(prior[k] == v for k, v in end.items()), 'Changed terminal entry')
                return prior
        with opened(self.public/root) as (fd, size):
            m = Manifest(fd, size, n)
            require(m.prefix(n) == root and m.prefix(1) == self.pins['cid'] and
                    (not prior or m.prefix(start) == prior['cid']), 'Changed manifest or prefix')
            tip = self.terminal(end, next(m.page(n-1, n)))
            partial = db.execute('SELECT root,terminal,cursor,chunk FROM progress WHERE room=?',
                                 (self.room,)).fetchone()
            if partial:
                old_root, old_end, cursor, key = partial
                require(start < cursor <= old_end and CID.fullmatch(old_root),
                        'Invalid resume point')
                if old_end <= n and m.prefix(old_end) == old_root:
                    # A later publication may extend the interrupted import.
                    self.at(db, cursor, key)
                    start, previous = cursor, key
                else:
                    # Drop only unpublished work. The committed prefix is immutable.
                    with db:
                        db.execute('DELETE FROM chunks WHERE height>?', (start,))
                        db.execute('DELETE FROM progress WHERE room=?', (self.room,))
            for pos in range(start, n, PAGE):
                stop = min(n, pos+PAGE)
                with db:
                    for h, proof in enumerate(m.page(pos, stop), pos+1):
                        data = raw(dict(schema='node-native-chunk-1', height=h,
                                        profile=m.profile, previous=previous, **proof))
                        previous = cid(data)
                        db.execute('INSERT INTO chunks VALUES(?,?,?)', (h, previous, data))
                    db.execute('INSERT OR REPLACE INTO progress VALUES(?,?,?,?,?)',
                               (self.room, root, n, stop, previous))
                if on_page:
                    on_page(stop)
            linked = dict(end, tip=tip, chunk=previous)
            with db:
                db.execute('INSERT OR REPLACE INTO head VALUES(?,?,?)',
                           (self.room, root, raw(linked)))
                db.execute('DELETE FROM progress WHERE room=?', (self.room,))
            return linked

    def head(self, on_page=None):
        # One private index per front. Re-read the lease AFTER catch-up. A changed
        # head may only be shown as history until the next pass has caught it.
        with self.lock, closing(self.db()) as db:
            _, end = snapshot(self.public, self.pins)
            linked = self.advance(end, db, on_page)
            meta, refreshed = snapshot(self.public, self.pins)
            if refreshed != end:
                require(refreshed['height'] > end['height'], 'Conflicting publisher')
                meta = closed()
            if not meta['closed']:
                try:
                    witness = self.public_object(meta['renewal'])['statement']
                    require(witness['height'] == end['height'] and
                            witness['chain_id'] == self.pins['chain'] and
                            witness['block_id'] == linked['tip'] and
                            witness['valid_until']*1000 >= meta['until'], 'Wrong witness')
                except ERRORS:
                    meta = closed()
            return envelope(dict(meta, entries=[linked]))

    def target(self):
        row = self.head()['entries'][0]
        return dict(schema='node-native-target-1', first=self.pins['cid'], chain=row['chain'],
                    height=row['height'], root=row['cid'], tip=row['tip'])

    def fetch(self, key):
        """Follower.accept fetch interface. Only committed chunks and public CID objects."""
        require(CID.fullmatch(key), 'Malformed key')
        with closing(self.db()) as db:
            row = db.execute('SELECT payload,height FROM chunks WHERE key=?', (key,)).fetchone()
            if row:
                tip = db.execute('SELECT entry FROM head WHERE room=?', (self.room,)).fetchone()
                require(tip and row[1] <= json.loads(tip[0])['height'] and
                        len(row[0]) <= 4096 and cid(row[0]) == key, 'Uncommitted or damaged header')
                return row[0]
        data = read(self.public/key)
        require(cid(data) == key, 'Public CID mismatch')
        return data


def middleware(index):
    @web.middleware
    async def bounded(req, handler):
        if req.method != 'GET':
            return await handler(req)
        try:
            if req.path == '/feed/'+index.room and req.query_string != 'format=v1':
                feed = await asyncio.to_thread(index.head)
                return web.Response(body=raw(feed), content_type='application/json')
            if req.path.startswith('/ipfs/') and CID.fullmatch(req.path[6:]):
                data = await asyncio.to_thread(index.fetch, req.path[6:])
                # stream2 explicitly disables auto-decompression on bare CID URLs.
                accept = (','.join(req.headers.getall('Accept-Encoding', []))
                          if req.query_string == 'format=raw' else '')
                payload, compressed = await asyncio.to_thread(encode, data, accept)
                headers = {'Vary':'Accept-Encoding'}
                if compressed:
                    headers['Content-Encoding'] = 'gzip'
                return web.Response(body=payload, headers=headers, content_type='application/octet-stream')
        except FileNotFoundError:
            raise web.HTTPNotFound() from None
        except ERRORS:
            raise web.HTTPServiceUnavailable() from None
        return await handler(req)
    return bounded


def application(fronts, port, room, ca, client, public, cache, pin, quota):
    """No listener. Keep the front's Host, concurrency, origin and admission checks."""
    fronts, client, public, cache = map(directory, (fronts, client, public, cache))
    record = read(fronts/'FRONTS.json')
    require(sha(record) == FRONTS, 'Unexpected front inventory')
    source = fronts/'front.py'
    require(sha(read(source)) == json.loads(record)['files']['front.py'], 'Different front')
    verify_client(client, CLIENT)
    for path in (public, cache):
        require(not path.is_relative_to(client) and not client.is_relative_to(path),
                'Isolate static files')
    index = Bridge(public, cache, pin, room, quota)
    app = runpy.run_path(str(source))['application'](port, room, ca, client)
    app.middlewares.append(middleware(index))
    return app
