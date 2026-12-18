"""Private TEST. Real #249 input, synthetic request transports, no listener or DNS."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import Mock

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trial_node_https import Reader, PINS, fixture, meter, ro, totals, window
from wifi_origin import application, supervise
from wifi_review import read_chain, review

HOST = 'reader.invalid'


async def request(app, target, peer, path='/', tls='TLSv1.3', port=443, **extra):
    transport = Mock()
    session = Mock()
    session.version.return_value = tls
    transport.get_extra_info.side_effect = {
        'ssl_object': session if tls else None, 'sslcontext': session if tls else None,
        'peername': (peer, 1234), 'sockname': (target, port),
    }.get
    headers = {'Host': HOST, 'X-Sovereign-Reader': 'archive-2', **extra}
    req = make_mocked_request('GET', path, headers, transport=transport, app=app,
                               sslcontext=session if tls else None)
    try:
        return await app._handle(req)
    except web.HTTPException as exc:
        return exc


async def exercise(root, pocket, local, peer, expiry):
    state = root / 'quota'
    reader = Reader(pocket, state, HOST)
    ro.inventory(state, window.approved(), 36, 36 * ro.MAX)
    meter.prepare(state, reader.static)
    start = time.time_ns()
    end = start + (3_000_000_000 if expiry else window.DURATION_NS)
    window.arm(state, HOST, reader.origin, utc_window=(start, end))
    for target, allowed in [(local, []), (local, [local]), ('127.0.0.1', [peer]),
                            (local, ['::1']), (local, ['192.0.2.1'])]:
        try:
            application(reader, PINS, target, allowed)
        except ValueError:
            continue
        raise AssertionError('Unexpected address accepted')
    withdrawn = []

    async def attach(app):
        app.freeze()
        initial = totals(state)
        for opts in [dict(tls=None), dict(tls='TLSv1.1'), dict(port=8443),
                     {'X-Forwarded-For': peer}, {'Forwarded': 'for=unknown'},
                     dict(Cookie='present'), dict(Host='different.invalid')]:
            assert (await request(app, local, peer, **opts)).status == 403
        assert (await request(app, local, local)).status == 403
        assert (await request(app, peer, peer)).status == 403
        for path in ('/wallet', '/pay', '/ipfs/unknown?format=raw',
                     next(iter(reader.proofs)).split('?')[0], '/app.bin?extra=1'):
            assert (await request(app, local, peer, path)).status == 404
        assert totals(state) == initial
        for path, expected in {**reader.static, **reader.proofs}.items():
            res = await request(app, local, peer, path)
            assert res.status == 200 and res.body == expected
        assert totals(state) == (1, 27, 27*ro.MAX, 2,
                                 meter.LIMIT-sum(map(len, reader.static.values())), initial[-1])
        if not expiry:
            window.stop(state)
            assert (await request(app, local, peer)).status == 503

    async def withdraw():
        withdrawn.append(time.time_ns())

    try:
        await supervise(reader, PINS, local, [peer], (start, end+1), attach, withdraw)
    except ValueError:
        assert not withdrawn
    else:
        raise AssertionError('Different interval accepted')
    await supervise(reader, PINS, local, [peer], (start, end), attach, withdraw)
    assert len(withdrawn) == 1 and (withdrawn[0] >= end) == expiry
    assert totals(state)[0] == 0
    try:
        application(reader, PINS, local, [peer])
    except ValueError:
        print('PASS', 'IPv6 idle expiry' if expiry else 'IPv4 emergency stop', '11 exact responses')
    else:
        raise AssertionError('Restart allowed')


def offline(pocket):
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        for path in (a, b):
            fixture(Path(path))
        first, second = (read_chain(Path(path)/'server.pem') for path in (a, b))
        result = review(pocket, HOST, int(time.time())+30, first, second)
        assert result['activation'] == 'HOLD' and result['app_sha256'] == PINS
        assert result['worker_sha256'] == '7469558d9bc0b7b4385beb8d46c3c102d8d069fcb063ff54e16af7ecdd167d39'
        assert len(result['certificates']) == 2
        for cert in result['certificates']:
            assert not cert['dns_san'] and not cert['chain_and_name_at_start']
            assert not cert['chain_and_name_at_end'] and cert['expires_utc']
        try:
            review(pocket, HOST, int(time.time())+30, first, first)
        except ValueError:
            print('PASS lab chains untrusted and repeated leaf refused')
        else:
            raise AssertionError('Repeated leaf accepted')


if __name__ == '__main__':
    if not __debug__ or os.geteuid() == 0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    pocket = Path(sys.argv[1]).resolve()
    for local, peer, expiry in [('10.1.1.2', '10.1.1.3', False), ('fd00::2', 'fd00::3', True)]:
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(exercise(Path(tmp), pocket, local, peer, expiry))
    offline(pocket)
