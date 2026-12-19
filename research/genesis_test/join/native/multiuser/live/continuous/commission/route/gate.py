"""Private TEST route guard for a dedicated linked_front app. No listener or provisioning."""
import asyncio
import base64
from contextlib import closing
from hashlib import sha256
import json
import re
import sqlite3
import time

from aiohttp import web

SITE = 'https://montrealai.github.io'
CID = re.compile('/ipfs/bafkrei[a-z2-7]{52}')
TOKEN = re.compile('[0-9a-f]{48}')
HOST = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
CORS = {'Access-Control-Allow-Origin': SITE, 'Vary': 'Origin', 'Cache-Control': 'no-store',
        'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'}


def raw(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), sort_keys=True,
                      allow_nan=False).encode()


def b64(data):
    return base64.b64encode(data).decode('ascii')


class Gate:
    """Finite, persistent admission and directory version floor. Owner-local state only."""

    def __init__(self, path, host, session, room, route_key, *, mirrors=(), gateways=()):
        if (not HOST.fullmatch(host) or 'https://'+host == SITE or
                host.endswith(('.local', '.localhost', '.internal')) or
                sha256(raw(session)).hexdigest() != room or
                session['purpose'] != 'continuous-test' or
                session['launch'] != 'pq-only-valueless-v1' or
                session['pins']['height'] != 1):
            raise ValueError('Expected exact TEST room and distinct HTTPS authority')
        if not path.is_absolute() or path.resolve() != path or path.parent.stat().st_mode & 0o077:
            raise ValueError('Separate private route state required')
        self.path, self.host, self.room = path, host, room
        self.key, self.pins = route_key, dict(session['pins'])
        self.gateways = tuple('https://'+name for name in (host, *gateways))
        mirrors = (*gateways, *mirrors)
        if (len(mirrors) > 5 or len(set((host, *mirrors))) != len(mirrors)+1 or
                any(not HOST.fullmatch(name) or 'https://'+name == SITE or
                    name.endswith(('.local', '.localhost', '.internal')) for name in mirrors)):
            raise ValueError('Expected distinct HTTPS authorities')
        self.proofs = tuple('https://'+name for name in (host, *mirrors))
        self.trust = raw(dict(schema='join-trust-1', session=session, minimum=1, ice=[],
                              bootstrap=list(self.proofs),
                              key=b64(route_key.public_key().public_bytes_raw())))
        self.pin = sha256(self.trust).hexdigest()
        # A bootstrap list alone cannot distinguish a mirror from a payment gateway.
        self.binding = sha256(raw(dict(pin=self.pin, gateways=self.gateways))).hexdigest()

    def initialize(self, requests, payload):
        # New disposable rehearsal only. Never silently reset a missing database.
        if not all(type(v) is int and 0 < v < 2**53 for v in (requests, payload)):
            raise ValueError('Finite budget required')
        self.path.touch(exist_ok=False, mode=0o600)
        with closing(self.open()) as db, db:
            db.execute('CREATE TABLE state(binding TEXT PRIMARY KEY, mode TEXT, requests INTEGER, '
                       'payload INTEGER, version INTEGER, issued INTEGER, seen INTEGER, '
                       'reads INTEGER, writes INTEGER, envelope BLOB)')
            db.execute("INSERT INTO state VALUES(?, 'off', ?, ?, 0, 0, 0, 0, 0, NULL)",
                       (self.binding, requests, payload))

    def open(self):
        if self.path.is_symlink() or not self.path.is_file() or self.path.stat().st_mode & 0o077:
            raise ValueError('Missing or unsafe route state')
        db = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=0.2)
        db.execute('PRAGMA synchronous=FULL')
        return db

    def mode(self, value):
        if value not in ('off', 'read', 'payments'):
            raise ValueError('Mode')
        with closing(self.open()) as db, db:
            if db.execute('UPDATE state SET mode=? WHERE binding=?', (value, self.binding)).rowcount != 1:
                raise ValueError('Route binding')

    def reserve(self, now, cost, write, directory):
        if type(cost) is not int or cost <= 0:
            raise ValueError('Reservation size')
        with closing(self.open()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if now is None:
                now = time.time_ns()//1000000
            state = db.execute('SELECT * FROM state WHERE binding=?', (self.binding,)).fetchone()
            if not state:
                raise ValueError('Route binding')
            _, mode, count, left, version, issued, seen, reads, writes, envelope = state
            if (mode not in ('read', 'payments') or (write and mode != 'payments')
                    or now < max(issued, seen) or count < 1 or left < cost):
                raise ValueError('Unavailable')
            if now//1000 != seen//1000:
                reads = writes = 0
            reads += int(not write)
            writes += int(write)
            if reads > 64 or writes > 8:
                raise web.HTTPTooManyRequests(headers=CORS)
            if directory and (not version or now-issued >= 30000):
                if version >= 2**53-1:
                    raise ValueError('Directory exhausted')
                version += 1
                issued = now
                origins = list(self.gateways)
                body = dict(schema='join-routes-1', room=self.room, chain=self.pins['chain'],
                            version=version, height=1, root=self.pins['cid'], gateways=origins,
                            proofs=list(self.proofs), signals=[], issued=now, expires=now+120000)
                envelope = raw(dict(body=body, signature=b64(self.key.sign(raw(body)))))
            db.execute('UPDATE state SET requests=?, payload=?, version=?, issued=?, seen=?, '
                       'reads=?, writes=?, envelope=? WHERE binding=?',
                       (count-1, left-cost, version, issued, now, reads, writes, envelope, self.binding))
            return mode, envelope


def guard(gate, local_port, *, authority=None):
    """Insert first on a new loopback-only linked front before its Host check."""
    if local_port not in (8871, 8872):
        raise ValueError('Expected private front')
    authority = gate.host if authority is None else authority
    if 'https://'+authority not in gate.gateways:
        raise ValueError('Unexpected gateway authority')
    host = 'localhost:'+str(local_port)
    turn, submit, feed = (f'/{p}/{gate.room}' for p in ('turn', 'submit', 'feed'))
    slots = asyncio.Semaphore(8)

    @web.middleware
    async def restrict(req, handler):
        h = req.headers
        if (not req.secure or req.transport.get_extra_info('sockname')[0] != '127.0.0.1'
                or h.getall('Host', []) != [authority] or h.getall('Origin', []) != [SITE]
                or any(k in h for k in ('Authorization', 'Cookie', 'Transfer-Encoding',
                                        'Content-Encoding', 'Expect', 'Upgrade'))):
            raise web.HTTPForbidden()
        path, method = req.path, req.method
        proof = bool(CID.fullmatch(path))
        directory = path == '/routes.json'
        if req.raw_path != path and not (proof and req.raw_path == path+'?format=raw'):
            raise web.HTTPForbidden()
        post = method == 'POST'
        preflight = method == 'OPTIONS'
        if (post or preflight) and path in (turn, submit):
            maximum = 4096
        elif method == 'GET' and (directory or path == feed or proof):
            maximum = 1048576 if proof else 16384
        else:
            raise web.HTTPForbidden()
        n = req.content_length or 0
        if (post and path == submit and not 1 <= n <= 128000) or (n and not (post and path == submit)):
            raise web.HTTPRequestEntityTooLarge(max_size=128000, actual_size=n)
        headers = {'Host': host}
        if preflight:
            requested = {field.strip().lower() for line in
                         h.getall('Access-Control-Request-Headers', []) for field in line.split(',')}
            if (h.getall('Access-Control-Request-Method', []) != ['POST']
                    or requested - {'content-type', 'x-test-turn'}):
                raise web.HTTPForbidden()
        if post:
            headers['Origin'] = 'https://'+host
            tokens = h.getall('X-TEST-Turn', [])
            if tokens:
                if len(tokens) != 1 or not TOKEN.fullmatch(tokens[0]):
                    raise web.HTTPForbidden()
                headers['X-TEST-Turn'] = tokens[0]
            if path == submit:
                if not tokens or h.getall('Content-Type', []) != ['application/json']:
                    raise web.HTTPForbidden()
                headers.update({'Content-Type': 'application/json', 'Content-Length': str(n)})
        if slots.locked():
            raise web.HTTPServiceUnavailable(headers=CORS)
        async with slots:
            try:
                mode, envelope = await asyncio.to_thread(
                    gate.reserve, None, n+maximum, post or preflight, directory)
                if preflight:
                    return web.Response(status=204, headers={**CORS, 'Access-Control-Allow-Methods': 'POST',
                            'Access-Control-Allow-Headers': 'Content-Type, X-TEST-Turn'})
                status = 200
                if directory:
                    data = envelope
                else:
                    reply = await asyncio.wait_for(handler(req.clone(headers=headers)), 15)
                    status = reply.status
                    if status not in (200, 204, 400, 403, 404, 409, 413, 429, 503):
                        raise ValueError('Unexpected response')
                    data = bytes(reply.body) if status == 200 else b''
                    if path == feed and status == 200 and mode == 'read':
                        data = raw(dict(json.loads(data), online=0, closed=True, until=0, renewal=None))
                if len(data) > maximum:
                    raise ValueError('Oversize response')
                return web.Response(body=data, status=status, headers=CORS,
                                    content_type='application/octet-stream' if proof else 'application/json')
            except (OSError, ValueError, TypeError, TimeoutError, sqlite3.Error):
                raise web.HTTPServiceUnavailable(headers=CORS) from None
    return restrict
