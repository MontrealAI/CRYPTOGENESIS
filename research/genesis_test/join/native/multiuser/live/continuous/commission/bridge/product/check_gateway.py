"""Disposable TEST inventory and synthetic TLS metadata only. No bind."""
import asyncio
import hashlib
import subprocess
from contextlib import closing
from pathlib import Path
import os
import sys
import tempfile
import time
from unittest.mock import Mock
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gateway import create_gateway, supervise_gateway
from preserve_reader import PINS, window, ro
from one_origin import meter


async def run(profile, state):
    host = 'node.invalid'
    local, peer = '10.0.0.1', '10.0.0.2'
    reader = create_gateway(profile, state, host)
    assert not state.exists()
    ro.inventory(state, window.approved(), 36, 36*ro.MAX)
    meter.prepare(state, reader.static)
    start = time.time_ns()
    interval = start, start+window.DURATION_NS
    window.arm(state, host, reader.origin, utc_window=interval)
    withdrawn = []
    async def withdraw():
        withdrawn.append(True)

    async def attach(app):
        app.freeze()
        async def get(path, remote=peer, extra=None):
            transport, tls = Mock(), Mock()
            tls.version.return_value = 'TLSv1.3'
            transport.get_extra_info.side_effect = {
                'peername': (remote, 54321), 'sockname': (local, 443),
                'ssl_object': tls, 'sslcontext': tls}.get
            headers = {'Host': host, 'X-Sovereign-Reader': 'archive-2', **(extra or {})}
            req = make_mocked_request('GET', path, headers, transport=transport,
                                      sslcontext=tls, app=app)
            try:
                return await app._handle(req)
            except web.HTTPException as exc:
                return exc
        assert (await get('/', '10.0.0.3')).status == 403
        assert (await get('/', extra={'Forwarded': 'for=unknown'})).status == 403
        for path in ['/pay', '/admin', '/wallet', '/ipfs/unknown?format=raw']:
            assert (await get(path)).status == 404
        selected = max(reader.proofs, key=lambda k: len(reader.proofs[k]))
        for path, data in {**reader.static, **reader.proofs}.items():
            response = await get(path)
            assert response.status == 200 and response.body == data
            if path == selected:
                base = Path(__file__).resolve().parent
                await asyncio.to_thread(subprocess.run, [base/'node', base/'check-relay.mjs',
                    '--proof', hashlib.sha256(data).hexdigest()], input=response.body,
                    env={'PATH': '/usr/bin:/bin'}, check=True, timeout=15)
        with closing(ro.connect(state)) as db:
            row = db.execute('SELECT quota.remaining,bytes,reads,static_budget.remaining,deadline '
                             'FROM quota,static_budget,trial').fetchone()
        assert row[:4] == (27, 27*ro.MAX, 2, meter.LIMIT-9817414)
        again = await asyncio.to_thread(create_gateway, profile, state, host)
        key = next(iter(reader.proofs))
        for i in range(27):
            await (again if i%2 else reader).read(key)
        assert (await get(key)).status == 503
        window.stop(state)
        assert (await get('/')).status == 503
        with closing(ro.connect(state)) as db:
            assert db.execute('SELECT remaining,bytes,deadline FROM quota,trial').fetchone() == (0,0,row[4])

    args = dict(profile=profile, state=state, authority=host, expected=PINS, local=local,
                witnesses=[peer], interval=interval, attach=attach, withdraw=withdraw)
    await supervise_gateway(**args)
    assert withdrawn == [True]
    try:
        await supervise_gateway(**args)
    except ValueError:
        assert withdrawn == [True]
        print('PASS 11 responses, private admission, shared budget, 37th denied, withdrawal and durable stop')
    else:
        raise AssertionError('Restart after stop')


if __name__ == '__main__':
    if not __debug__ or not sys.flags.isolated or os.geteuid() == 0:
        sys.exit('Run with python -IB unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(Path(sys.argv[1]).resolve(), Path(d)/'quota'))
