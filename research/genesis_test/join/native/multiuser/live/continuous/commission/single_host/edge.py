"""Signer-free private TEST entrance. No external bind or public defaults."""
from collections import deque
from contextlib import AsyncExitStack
import asyncio
import base64
import json
import os
from pathlib import Path
import ssl
import sys
import time

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT/'mesh/passage/adapter'), str(HERE.parent)]
import linked_front
import admission

BROWSER = 'd9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'
RELAY = 'dcd9c81c7630aab6bb439422674c4a6d80af6a9aab54e54054cc5b8993ddf754'
ORIGINS = ['https://localhost:8871', 'https://localhost:8872']
LIMIT = 6  # rehearsal only, including initial Compute activation
raw = linked_front.raw
digest = linked_front.sha
require = linked_front.require


class Window:
    """Fixed memory, global per process, measured with monotonic time."""
    def __init__(self, n, period):
        self.arrivals = deque(maxlen=n)
        self.period = period

    def allow(self, now):
        while self.arrivals and now - self.arrivals[0] >= self.period:
            self.arrivals.popleft()
        if len(self.arrivals) == self.arrivals.maxlen:
            return False
        self.arrivals.append(now)
        return True


class Directory:
    """Local route authority only. No validator or release key."""
    def __init__(self, session, key=None):
        self.key = key if key is not None else Ed25519PrivateKey.generate()
        self.session = session
        self.room = digest(raw(session))
        self.trust = raw(dict(schema='join-trust-1', session=session, minimum=1, ice=[],
                         bootstrap=ORIGINS, key=self.b64(self.key.public_key().public_bytes_raw())))
        self.version = 0
        self.issued = None
        self.envelope = None

    @staticmethod
    def b64(data):
        return base64.b64encode(data).decode()

    def routes(self, now):
        if self.issued is not None:
            require(now >= self.issued, 'Clock went backwards')
            if now - self.issued < 30000:
                return self.envelope
        self.issued = now
        self.version += 1
        pins = self.session['pins']
        body = dict(schema='join-routes-1', room=self.room, chain=pins['chain'],
                    version=self.version, height=1, root=pins['cid'], gateways=ORIGINS,
                    proofs=ORIGINS, signals=[], issued=now, expires=now+120000)
        self.envelope = raw(dict(body=body, signature=self.b64(self.key.sign(raw(body)))))
        return self.envelope


def policy(directory, out, ceiling=LIMIT, managed=False, *, capacity=None):
    if capacity is not None and (not managed or ceiling is not None):
        raise ValueError('Select exactly one managed admission policy')
    # PR 217 wraps managed policy in its own resource guard. Keep its
    # in-process sentinel out of enrollment and all unmanaged callers.
    wrapped = managed is True and type(ceiling) is float and ceiling == float('inf')
    if capacity is None and not wrapped and (type(ceiling) is not int or ceiling < 1):
        raise ValueError('Missing admission policy')

    def blocked(rows, grant=False):
        if (out.parent/'PAUSE').exists():
            return True
        if capacity is None:
            return len(rows) >= ceiling
        try:
            return not capacity.allows(rows, grant)
        except (OSError, IndexError, KeyError, TypeError, ValueError):
            return True

    turns, submits = Window(32, 10), Window(12, 10)
    submit = '/submit/'+directory.room
    turn = '/turn/'+directory.room

    @web.middleware
    async def protect(req, handler):
        if req.method == 'GET' and req.path in ('/trust.json', '/routes.json'):
            return web.Response(body=directory.trust if req.path == '/trust.json' else
                                directory.routes(time.time_ns()//1000000), content_type='application/json')
        if req.method != 'POST':
            response = await handler(req)
            if managed and req.path == '/feed/'+directory.room and response.status == 200:
                feed = json.loads(response.body)
                if blocked(feed['entries']):
                    feed.update(online=0, closed=True, until=0, renewal=None)
                    return web.json_response(feed)
            return response
        if req.path not in (submit, turn) or req.raw_path != req.path:
            raise web.HTTPForbidden()
        if not (turns if req.path == turn else submits).allow(time.monotonic()):
            raise web.HTTPTooManyRequests()
        if req.path == turn and req.headers.get('X-TEST-Turn'):
            return await handler(req)  # release only, never acquire
        if req.path == submit:
            try:
                packet = await asyncio.wait_for(req.json(), 5)
                body = packet['item']['body']
                p = body['payload']
                amount, fee = p['amount'], p['fee']
                valid = (body['chain_id'] == directory.session['pins']['chain'] and
                         type(amount) is int and type(fee) is int and (
                    (packet['key'] == 'request' and body['kind'] == 'sponsor_account'
                     and body['actor'] == 'sponsor' and amount == 100 and fee == 14)
                    or (packet['key'] == 'intent' and body['kind'] == 'transfer'
                        and body['actor'].startswith('guest-') and amount > 0 and fee == 9)))
            except (AttributeError, KeyError, ValueError, TypeError, TimeoutError, RecursionError):
                raise web.HTTPBadRequest() from None
            if not valid:
                raise web.HTTPForbidden()
        try:
            feed = json.loads(linked_front.read(out/'feed'))
            rows = feed['entries']
            if (blocked(rows, req.path == submit and packet['key'] == 'request')
                    or rows[0]['cid'] != directory.session['pins']['cid']
                    or rows[-1]['height'] != len(rows)):
                raise web.HTTPServiceUnavailable()
            if feed['pending'] is not None:
                raise web.HTTPTooManyRequests()
        except (OSError, AttributeError, KeyError, IndexError, TypeError, ValueError):
            raise web.HTTPServiceUnavailable() from None
        return await handler(req)
    return protect


async def listen(stack, app, port, ctx):
    runner = web.AppRunner(app, access_log=None, handler_cancellation=False)
    await runner.setup()
    stack.push_async_callback(runner.cleanup)
    await web.TCPSite(runner, '127.0.0.1', port, ssl_context=ctx).start()


async def entrance(stack, kit, fronts, client, run, *, installed=None):
    spool = run/'spool' if installed is None else installed.spool
    out = spool/'out'
    for name in ('in', 'out'):
        linked_front.directory(spool/name)
    linked_front.verify_client(client, BROWSER)
    require(digest((fronts/'relay.py').read_bytes()) == RELAY, 'Wrong #205 relay')
    live = kit/'repo/research/genesis_test/join/native/multiuser/live'
    sys.path[:0] = [str(live), str(live/'continuous'), str(kit/'repo'), str(fronts)]
    import gateway
    import relay
    require(digest(Path(gateway.__file__).read_bytes()) == admission.GATEWAY, 'Wrong runtime')
    lock = admission.exclusive(spool)
    stack.callback(os.close, lock)
    require(not os.listdir(lock), 'Unresolved mailbox')
    pins = linked_front.read(out/'pins', 16384)
    session = json.loads(gateway.descriptor(json.loads(pins), relay.ORIGIN))
    directory = Directory(session) if installed is None else installed.open(session)
    room = directory.room
    require((spool/'room').read_text().strip() == room, 'Enrollment mismatch')
    service = gateway.gateway(client, spool, relay.ORIGIN, expected_room=room)
    relay.install(service, spool, room, {})
    if installed is None:
        service.middlewares.insert(1, policy(directory, out))
        cert, key = run/'server.pem', run/'server.key'
    else:
        service.middlewares.insert(1, policy(directory, out, installed.ceiling, managed=True,
                                             capacity=getattr(installed, 'capacity', None)))
        cert, key = spool/'tls/test.pem', spool/'tls/test.key'
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    await listen(stack, service, 8765, tls)
    for port in (8871, 8872):
        cache = run/str(port)
        cache.mkdir(mode=0o700, exist_ok=installed is not None)
        app = linked_front.application(fronts, port, room, cert, client,
                                       BROWSER, out, cache, digest(pins), 8<<20)
        await listen(stack, app, port, tls)
    return directory
