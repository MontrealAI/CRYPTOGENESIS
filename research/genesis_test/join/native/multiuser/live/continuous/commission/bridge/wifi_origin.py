"""Direct private Wi-Fi integration for an existing dedicated TLS host.

No bind, TLS termination, proxy, new quota, activation command or discovery.
The operator controls the route and supplies independently authenticated pins.
"""
import asyncio
from contextlib import closing
from ipaddress import ip_address, ip_network

from aiohttp import web

from check_placement import hostname
from node_https import preflight, window


LAN = tuple(map(ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', 'fc00::/7')))


def private(value):
    address = ip_address(value)
    if '%' in str(address) or not any(address in network for network in LAN):
        raise ValueError('Private IPv4 or IPv6 ULA required')
    return address


def application(reader, expected, local, witnesses):
    """One exact interface, explicit witness addresses, direct TLS only."""
    hostname(reader.origin + '/')
    address = private(local)
    peers = frozenset(map(private, witnesses))
    if not peers or address in peers or any(p.version != address.version for p in peers):
        raise ValueError('Expected direct witnesses on the selected address family')
    preflight(reader, expected)

    @web.middleware
    async def direct(request, handler):
        transport = request.transport
        try:
            tls = transport.get_extra_info('ssl_object')
            target = transport.get_extra_info('sockname')
            remote = transport.get_extra_info('peername')
            valid = (tls.version() in ('TLSv1.2', 'TLSv1.3')
                     and private(target[0]) == address and target[1] == 443
                     and private(remote[0]) in peers)
        except (AttributeError, IndexError, TypeError, ValueError):
            valid = False
        if not valid or any(k.lower().startswith(('forwarded', 'x-forwarded-', 'x-real-ip'))
                            for k in request.headers):
            raise web.HTTPForbidden()
        return await handler(request)

    app = reader.application()
    app.middlewares.insert(0, direct)
    return app


async def supervise(reader, expected, local, witnesses, interval, attach, withdraw):
    """For one already approved interval. Both callbacks must be bounded and idempotent.

    attach installs this app on a reserved operator-owned TLS route and returns.
    withdraw removes that route and closes connections, including after partial attach.
    The operator must also enforce the absolute deadline outside this process.
    """
    app = application(reader, expected, local, witnesses)
    first, end = interval
    with closing(window.ro.connect(reader.state)) as db:
        (armed, recorded_end), = db.execute('select armed_utc,end_utc from trial').fetchall()
    if not (type(first) is int and type(end) is int and
            0 < first <= armed < end == recorded_end and end-first <= window.DURATION_NS):
        raise ValueError('Window does not match approval')
    try:
        if not window.allowed(reader.state, reader.authority, reader.origin):
            raise ValueError('Inactive window')
        async with asyncio.TaskGroup() as tasks:
            mounting = tasks.create_task(attach(app))
            while await asyncio.to_thread(window.allowed, reader.state, reader.authority, reader.origin):
                await asyncio.sleep(.1)
            mounting.cancel()
    finally:
        try:
            await asyncio.to_thread(window.stop, reader.state)
        finally:
            await withdraw()
