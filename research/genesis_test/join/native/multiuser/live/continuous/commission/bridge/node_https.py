"""Historical TEST only. Attach #250 to an operator-provided loopback TLS socket.

No provisioning, bind, forwarding, credential discovery or public entry point.
The caller owns admission, independent release trust and any external ingress.
"""
import asyncio
from contextlib import closing
import re
import socket
import ssl

from aiohttp import web
from one_origin import Reader, digest, meter, ro, window


def pins(reader):
    return {name: digest(data) for name, data in reader.static.items()}


def preflight(reader, expected):
    if expected != pins(reader):
        raise ValueError('Different application')
    if not window.allowed(reader.state, reader.authority, reader.origin):
        raise ValueError('No active window')
    with closing(ro.connect(reader.state)) as c:
        inventory = dict(c.execute('select path,hex(digest) from static_files'))
        proofs = tuple(k for k, in c.execute('select cid from approved order by cid'))
        reads, budget, assets, remaining = c.execute(
            'select quota.remaining,bytes,reads,static_budget.remaining from quota,static_budget').fetchone()
    if (inventory != {k: v.upper() for k,v in expected.items()} or proofs != window.approved()
            or not 0 <= reads <= 36 or budget != reads * ro.MAX
            or assets < 0 or not 0 <= remaining <= meter.LIMIT):
        raise ValueError('Wrong inventory or quota')


async def serve(reader: Reader, sock, context, expected, ready):
    """Consume one socket. Return only after cleanup. A normal stop is durable."""
    if (sock.family not in (socket.AF_INET, socket.AF_INET6)
            or sock.getsockname()[0] not in ('127.0.0.1', '::1')
            or not sock.getsockname()[1] or sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)
            or not isinstance(context, ssl.SSLContext)
            or context.protocol != ssl.PROTOCOL_TLS_SERVER
            or context.minimum_version < ssl.TLSVersion.TLSv1_2
            or not re.fullmatch(r'(?:[a-z0-9.-]+|\[::1\])(?::[0-9]{1,5})?', reader.authority)):
        raise ValueError('Dedicated bound loopback socket and server TLS required')
    preflight(reader, expected)
    runner = web.AppRunner(reader.application(), access_log=None, shutdown_timeout=1,
                           keepalive_timeout=5, handler_cancellation=True)
    await runner.setup()
    try:
        if not window.allowed(reader.state, reader.authority, reader.origin):
            raise ValueError('Expired before start')
        await web.SockSite(runner, sock, ssl_context=context).start()
        ready.set()
        while await asyncio.to_thread(window.allowed, reader.state, reader.authority, reader.origin):
            await asyncio.sleep(.1)
    finally:
        try:
            await runner.cleanup()
        finally:
            window.stop(reader.state)
