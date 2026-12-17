"""Loopback only. Exercise real h516 reads, idle stop and fresh TLS refusal."""
import asyncio
from contextlib import closing
import errno
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import time

from aiohttp import ClientSession, ClientConnectorError, ClientTimeout, web

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pilot import materialize, tls, link, witness
import archive_window as w


async def run(root, archive, manual, v6):
    public = root/'objects'
    public.mkdir(mode=0o700)
    keys = materialize(archive, public, root/'pins')
    state = root/'budget'
    w.ro.inventory(state, keys, 36, 36*w.ro.MAX)
    server, _ = tls(root)
    trust = ssl.create_default_context(cafile=str(root/'cert'))
    origin = 'https://reader.invalid'
    with closing(socket.socket(socket.AF_INET6 if v6 else socket.AF_INET)) as sock:
        sock.bind(('::1' if v6 else '127.0.0.1', 0))
        authority = ('[::1]:' if v6 else '127.0.0.1:')+str(sock.getsockname()[1])
        url = 'https://'+authority+'/ipfs/'
        args = state, authority, origin
        runner = web.AppRunner(w.application(public, *args), access_log=None)
        await runner.setup()
        site = web.SockSite(runner, sock, ssl_context=server)
        now = time.time_ns()
        end = now + 30_000_000_000
        w.arm(*args, utc_window=(now-1_000_000_000, end))
        await site.start()
        task = asyncio.create_task(w.cutoff(*args, runner.cleanup))
        async with ClientSession(headers={'Origin':origin},timeout=ClientTimeout(total=3)) as client:
            total = 0
            received = root/"received"
            received.mkdir()
            for key in keys:
                async with client.get(url+key+'?format=raw',ssl=trust) as res:
                    data = await res.read()
                    assert res.status == 200 and link.cid(data) == key
                    assert res.headers['Access-Control-Allow-Origin'] == origin
                    total += len(data)
                    (received/key).write_bytes(data)
            assert total == 1515347
            async with client.get(url+keys[0],ssl=trust) as res:
                assert res.status == 404
            if manual:
                w.stop(state)
            await asyncio.wait_for(task, 35)
            delta = time.time_ns()-end
            assert (delta < 0) == manual
            assert not w.allowed(*args)
            with closing(w.ro.connect(state)) as db:
                assert db.execute('select active,remaining,bytes from quota').fetchall()==[(0,27,27*w.ro.MAX)]
                assert db.execute('select stopped from trial').fetchall()==[(1,)]
        for _ in range(3):
            async with ClientSession(timeout=ClientTimeout(total=2)) as fresh:
                try:
                    async with fresh.get(url+keys[0]+'?format=raw',ssl=trust,headers={'Origin':origin}):
                        raise AssertionError('Still connected')
                except ClientConnectorError as exc:
                    assert exc.os_error.errno == errno.ECONNREFUSED
        witness.verify(received, root/"pins")
        print('IPv6' if v6 else 'IPv4','stop' if manual else 'expiry', '9 CIDs',total,'bytes, 27 unused, 3 refusals, ms from deadline',delta/1e6)


if __name__=='__main__':
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit('Run python -I -B family_cutoff.py H516_ZIP READER_ROOT without optimization')
    app = Path(sys.argv[2]).resolve(strict=True)
    import installed
    installed.bind(app)
    for v6 in (True,False):
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(run(Path(tmp),Path(sys.argv[1]),False,v6))
