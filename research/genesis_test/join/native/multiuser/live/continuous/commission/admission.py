"""Private TEST relay successor to #205. Every edge proxies to one authority on B."""
import asyncio
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time

from aiohttp import web

GATEWAY = '1808b2946e6a40ae2b9c3afb024fc82faa47efe4ec2c639d4a7b4e80cd144ec8'
TOKEN = 'X-TEST-Turn'


class Turns:
    """No signing role. One short-lived reservation against a particular certified head."""
    def __init__(self):
        self.lock = asyncio.Lock()
        self.token = self.root = None
        self.until = 0

    def reserve(self, root):
        if self.token and time.monotonic() < self.until:
            raise web.HTTPTooManyRequests()
        self.token, self.root = secrets.token_hex(24), root
        self.until = time.monotonic() + 75
        return dict(turn=self.token, root=root)

    def matches(self, token):
        return bool(self.token and time.monotonic() < self.until and
                    re.fullmatch('[a-f0-9]{48}', token) and secrets.compare_digest(self.token, token))

    def release(self, key):
        if self.matches(key):
            self.token = None


def exclusive(spool):
    # The Debian controller has one local inbox. A second allocator must fail to start.
    fd = os.open(spool / 'in', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        os.close(fd)
        raise
    return fd


def application(client, spool, pin):
    import gateway as native
    if native.sha(Path(native.__file__).read_bytes()) != GATEWAY:
        raise ValueError('Unexpected gateway module')
    site, backend, enrolled = [(spool / k).read_text().strip() for k in ('site', 'origin', 'room')]
    native.check_origin(site)
    native.check_origin(backend)
    out = spool / 'out'
    pins = json.loads((out / 'pins').read_bytes())
    if native.sha(native.descriptor(pins, backend)) != enrolled:
        raise ValueError('Original enrollment disagrees with native chain')
    # The original origin-specific descriptor, projections and chain are untouched.
    # The external session is independently pinned by the operator before startup.
    room = native.sha(native.descriptor(pins, site))
    if room != pin:
        raise ValueError('Participant session mismatch')
    app = native.gateway(client, spool, site, expected_room=room)
    turn = Turns()
    acquire, submit = '/turn/' + room, '/submit/' + room
    allowed = {'/session/' + room, '/feed/' + room}

    def ready():
        feed = json.loads((out / 'feed').read_bytes())
        now = time.time() * 1000
        entries = feed['entries']
        if (not native.publisher_present(out, feed.get('publisher')) or feed['closed'] is not False
                or feed['online'] != 3 or not feed.get('renewal')
                or abs(now-feed['beat']) > 45000 or now >= feed['until']
                or not entries or entries[0]['cid'] != pins['cid'] or entries[0]['chain'] != pins['chain']):
            raise web.HTTPServiceUnavailable()
        if feed.get('pending') or (spool / 'in/offer').exists():
            raise web.HTTPTooManyRequests()
        if (out / 'certified').exists():
            latest = json.loads((out / 'certified').read_bytes())['entries']
            if len(latest) > len(entries):
                raise web.HTTPTooManyRequests()
            if latest != entries[:len(latest)]:
                raise web.HTTPServiceUnavailable()
        return entries[-1]['cid']

    async def write(req, handler):
        key = req.headers.get(TOKEN, '')
        if req.path == acquire:
            if key:
                turn.release(key)
                return web.Response(status=204)
            return web.json_response(turn.reserve(ready()))
        if not turn.matches(key):
            raise web.HTTPConflict()
        try:
            record = await asyncio.wait_for(req.json(), 5)
            body = record['item']['body']
            payload = body['payload']
            valid = (body['chain_id'] == pins['chain'] and (
                (record['key'] == 'request' and body['kind'] == 'sponsor_account'
                 and body['actor'] == 'sponsor' and payload['amount'] == 100 and payload['fee'] == 14)
                or (record['key'] == 'intent' and body['kind'] == 'transfer'
                    and body['actor'].startswith('guest-') and payload['fee'] == 9
                    and type(payload['amount']) is int and payload['amount'] > 0)))
        except (ValueError, KeyError, TypeError, TimeoutError, AttributeError, RecursionError):
            raise web.HTTPBadRequest() from None
        if not valid:
            raise web.HTTPForbidden()
        if not turn.matches(key) or turn.root != ready():
            raise web.HTTPConflict()
        # The original handler checks the ID, publisher, duplicate history and atomic inbox.
        response = await handler(req)
        turn.release(key)
        return response

    @web.middleware
    async def gate(req, handler):
        if req.host != site.split('//')[1] or req.headers.get('Origin', site) != site:
            raise web.HTTPForbidden()
        try:
            if req.method == 'GET' and (req.path in allowed or re.fullmatch('/ipfs/bafkrei[a-z2-7]{52}', req.path)):
                response = await handler(req)
            elif req.path in (acquire, submit) and req.headers.get('Origin') == site:
                if req.method == 'OPTIONS':
                    response = web.Response(status=204)
                elif req.method == 'POST':
                    if turn.lock.locked():
                        raise web.HTTPTooManyRequests()
                    async with turn.lock:
                        response = await write(req, handler)
                else:
                    raise web.HTTPForbidden()
            else:
                raise web.HTTPForbidden()
        except web.HTTPException as exc:
            response = web.Response(status=exc.status)
        response.headers.update({'Access-Control-Allow-Origin':site, 'Vary':'Origin',
            'Cache-Control':'no-store', 'Access-Control-Allow-Methods':'GET, POST',
            'Access-Control-Allow-Headers':'Content-Type, X-TEST-Turn'})
        return response

    app.middlewares.insert(0, gate)
    return app


def main(kit, spool, pin):
    live = kit / 'repo/research/genesis_test/join/native/multiuser/live'
    sys.path[:0] = [str(kit/'lib'), str(kit/'repo'), str(live), str(live/'continuous')]
    from ingress import configure
    fd = exclusive(spool)
    try:
        web.run_app(application(kit / 'client', spool, pin), host='127.0.0.1', port=8765,
                    access_log=None, ssl_context=configure(spool/'tls/test.pem', spool/'tls/test.key'))
    finally:
        os.close(fd)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
