"""Bounded TEST access to a NODE. No wallet serving or network configuration."""
import asyncio
import re
from aiohttp import web

CID = re.compile('/ipfs/(bafkrei[a-z2-7]{52})')
ORIGINS = frozenset(('https://localhost:8873', 'https://localhost:8875'))


def access(port, room, directory, *, mirror=None):
    """Use after the front's Host/concurrency check or alone on a proof-only NODE."""
    host = f'localhost:{port}'
    writes = {'/turn/'+room, '/submit/'+room} if mirror is None else set()
    reads = {'/routes.json'}
    if mirror is None:
        reads.add('/feed/'+room)
    cap = asyncio.Semaphore(16)

    @web.middleware
    async def protect(req, handler):
        path = req.path
        origins = req.headers.getall('Origin', [])
        if (req.headers.getall('Host', []) != [host] or len(origins) != 1 or
                origins[0] not in ORIGINS or
                any(k in req.headers for k in ('Authorization', 'Cookie', 'Content-Encoding'))):
            raise web.HTTPForbidden()
        headers = {'Access-Control-Allow-Origin': origins[0], 'Vary': 'Origin',
                   'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer',
                   'X-Content-Type-Options': 'nosniff'}
        cid = CID.fullmatch(path)
        if req.raw_path != path and not (cid and req.raw_path == path+'?format=raw'):
            raise web.HTTPForbidden()
        if req.method == 'OPTIONS' and path in writes:
            requested = {h.strip().lower() for value in
                         req.headers.getall('Access-Control-Request-Headers', [])
                         for h in value.split(',')}
            if (req.headers.getall('Access-Control-Request-Method', []) != ['POST'] or
                    requested - {'content-type', 'x-test-turn'} or req.can_read_body):
                raise web.HTTPForbidden()
            headers.update({'Access-Control-Allow-Methods': 'POST',
                            'Access-Control-Allow-Headers': 'Content-Type, X-TEST-Turn'})
            return web.Response(status=204, headers=headers)
        if req.method == 'POST' and path in writes:
            # Translate only the approved browser origin to the
            # fixed local front. The existing turn, admission and signatures still apply.
            if (req.path.startswith('/submit/') and
                    (req.headers.getall('Content-Type', []) != ['application/json'] or
                     len(req.headers.getall('X-TEST-Turn', [])) != 1)):
                raise web.HTTPForbidden()
            tokens = req.headers.getall('X-TEST-Turn', [])
            if (len(tokens) > 1 or (tokens and not re.fullmatch('[0-9a-f]{48}', tokens[0])) or
                    (path.startswith('/turn/') and req.can_read_body)):
                raise web.HTTPForbidden()
            local_headers = req.headers.copy()
            local_headers['Origin'] = 'https://'+host
            req = req.clone(headers=local_headers)
        elif req.method != 'GET' or req.can_read_body or not (path in reads or cid):
            raise web.HTTPForbidden()
        if cap.locked():
            return web.Response(status=503, headers=headers)
        async with cap:
            try:
                if path == '/routes.json':
                    response = web.Response(body=directory, content_type='application/json')
                elif mirror is not None:
                    data = await mirror.read(cid[1])
                    response = web.Response(body=data, content_type='application/octet-stream')
                else:
                    response = await handler(req)
            except web.HTTPException as exc:
                response = web.Response(status=exc.status)
            except (TimeoutError, ValueError, OSError, asyncio.IncompleteReadError):
                response = web.Response(status=503)
            response.headers.update(headers)
            return response

    return protect


def direct_gateway(service, port, room, directory, project):
    """One admission queue. Optional local relay transport and direct HTTPS
    share this application, without putting a proxy on the direct write path.
    """
    browser = access(port, room, directory)
    internal = 'localhost:8765'

    @web.middleware
    async def dispatch(req, handler):
        listener = req.transport.get_extra_info('sockname')
        if listener == ('127.0.0.1', 8765):
            # Only the pinned front's internal transport uses the original feed.
            if (req.headers.getall('Host', []) != [internal] or
                    not ((req.method == 'GET' and 'Origin' not in req.headers and
                          (req.path == '/feed/'+room or CID.fullmatch(req.path))) or
                         (req.method == 'POST' and req.path in ('/turn/'+room, '/submit/'+room)
                          and req.headers.getall('Origin', []) == ['https://'+internal]))):
                raise web.HTTPForbidden()
            return await handler(req)
        if listener != ('127.0.0.1', port):
            raise web.HTTPForbidden()

        async def admit(request):
            headers = request.headers.copy()
            headers['Host'] = internal
            headers['Origin'] = 'https://'+internal
            return await project(request.clone(headers=headers), handler)
        return await browser(req, admit)

    service.middlewares.insert(0, dispatch)

