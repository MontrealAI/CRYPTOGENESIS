"""Two or more bounded, stateless localhost HTTPS fronts, one TEST admission point."""
import argparse
import asyncio
import socket
from pathlib import Path
import re
import ssl
import time

from aiohttp import ClientError, ClientSession, ClientTimeout, DummyCookieJar, TCPConnector, web

ROOM = re.compile('[0-9a-f]{64}')
CID = re.compile('/ipfs/bafkrei[a-z2-7]{52}')
TOKEN = re.compile('[0-9a-f]{48}')
CENTRAL = 'https://localhost:8765'
HEADERS = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer',
           'X-Content-Type-Options': 'nosniff'}
LIMIT = 128000


def application(port, room, ca, client):
    if not (1024 <= port <= 65535 and port != 8765 and ROOM.fullmatch(room)):
        raise ValueError('Private TEST front or room invalid')
    host = f'localhost:{port}'
    app = web.Application(client_max_size=LIMIT+1)
    turn, submit = '/turn/'+room, '/submit/'+room
    gets = {'/current', '/trust.json', '/routes.json', '/feed/'+room, '/session/'+room}
    cap = asyncio.Semaphore(16)
    transport = None

    async def start(_):
        nonlocal transport
        trust = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        trust.load_verify_locations(cafile=ca)
        trust.minimum_version = ssl.TLSVersion.TLSv1_2
        conn = TCPConnector(ssl=trust, family=socket.AF_INET, limit=16)
        async with ClientSession(connector=conn, trust_env=False, timeout=ClientTimeout(total=9),
                                 cookie_jar=DummyCookieJar(), auto_decompress=False) as transport:
            yield

    @web.middleware
    async def restrict(req, handler):
        if req.headers.getall('Host', []) != [host] or req.headers.get('Content-Encoding'):
            raise web.HTTPForbidden()
        if cap.locked():
            raise web.HTTPServiceUnavailable()
        async with cap:
            reply = await handler(req)
            reply.headers.update(HEADERS)
            return reply

    async def relay(req):
        path = req.path
        headers = {}
        payload = None
        started = time.monotonic_ns()
        if req.method == 'POST':
            if (path not in (turn, submit) or req.raw_path != path or
                    req.headers.getall('Origin', []) != ['https://'+host]):
                raise web.HTTPForbidden()
            headers['Origin'] = CENTRAL
            tokens = req.headers.getall('X-TEST-Turn', [])
            if tokens:
                if len(tokens) != 1 or not TOKEN.fullmatch(tokens[0]):
                    raise web.HTTPBadRequest()
                headers['X-TEST-Turn'] = tokens[0]
            if path == submit:
                if not tokens or req.content_type != 'application/json':
                    raise web.HTTPBadRequest()
                headers['Content-Type'] = 'application/json'
            try:
                payload = await asyncio.wait_for(req.read(), 5)
            except TimeoutError:
                raise web.HTTPRequestTimeout() from None
            if path == turn and payload:
                raise web.HTTPBadRequest()
        elif req.method != 'GET' or not (path in gets or CID.fullmatch(path)):
            raise web.HTTPNotFound()
        # Fixed authority, fixed destination path vocabulary, no client forwarding headers,
        # credentials, redirects, second endpoint, local lease or local write retry.
        try:
            async with transport.request(req.method, CENTRAL+path, data=payload,
                                         headers=headers, allow_redirects=False) as upstream:
                status = upstream.status
                if status not in (200, 204, 400, 403, 404, 409, 413, 429, 503):
                    raise web.HTTPServiceUnavailable()
                body = bytearray()
                maximum = 4096 if req.method == 'POST' else 1048576
                async for part in upstream.content.iter_chunked(65536):
                    if len(body)+len(part) > maximum:
                        raise web.HTTPServiceUnavailable()
                    body.extend(part)
        except (ClientError, TimeoutError):
            raise web.HTTPServiceUnavailable() from None
        if req.method == 'POST':
            action = 'submit' if path == submit else 'release' if tokens else 'reserve'
            print('FRONT', port, action, status, started, flush=True)
        kind = 'application/octet-stream' if CID.fullmatch(path) else 'application/json'
        return web.Response(status=status, body=bytes(body) if status == 200 else b'', content_type=kind)

    app.cleanup_ctx.append(start)
    app.middlewares.append(restrict)
    for route in gets:
        app.router.add_get(route, relay, allow_head=False)
    app.router.add_get('/ipfs/{key}', relay, allow_head=False)
    for route in (turn, submit):
        app.router.add_post(route, relay)
    app.router.add_get('/', lambda _: web.FileResponse(client/'index.html'))
    app.router.add_static('/', client, show_index=False, follow_symlinks=False)
    return app


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('port', type=int)
    p.add_argument('room')
    for arg in ('ca', 'cert', 'key', 'client'):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(args.cert, args.key)
    web.run_app(application(args.port, args.room, args.ca, args.client),
                host='127.0.0.1', port=args.port, ssl_context=ctx, access_log=None)
