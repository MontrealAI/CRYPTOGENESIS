"""Private TEST. Simultaneous cold asset reads against the real TLS meter."""
import asyncio
from collections import Counter
from contextlib import closing
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import socket
from unittest.mock import patch

from aiohttp import ClientSession, web

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry_meter as meter

window = meter.window


original = asyncio.to_thread
delays = {}


async def dispatch(fn, *args, **kwargs):
    if fn is window.allowed and args[0] in delays:
        return await delays[args[0]](fn, *args, **kwargs)
    return await original(fn, *args, **kwargs)


async def trial(root, host, stop_early):
    db = root / 'state'
    files = {f'/release/{i}': bytes([i]) * 65536 for i in range(24)}
    window.ro.inventory(db, window.approved(), 36, 36 * window.ro.MAX)
    meter.prepare(db, files)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(root.parent / 'cert', root.parent / 'key')
    trust = ssl.create_default_context(cafile=str(root.parent / 'cert'))
    with socket.socket(socket.AF_INET6 if ':' in host else socket.AF_INET) as sock:
        sock.bind((host, 0))
        literal = '[::1]' if ':' in host else host
        origin = f'https://{literal}:{sock.getsockname()[1]}'
        args = db, 'proof.invalid', origin
        window.arm(*args)
        app = meter.application(*args, files)
        seen = asyncio.Event()
        received = 0

        @web.middleware
        async def count(request, handler):
            nonlocal received
            received += 1
            if received == len(files):
                seen.set()
            return await handler(request)

        app.middlewares.append(count)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.SockSite(runner, sock, ssl_context=ctx).start()
        try:
            async with ClientSession() as client:
                async def get(path):
                    async with client.get(origin + path, ssl=trust) as response:
                        if response.status == 200:
                            assert await response.read() == files[path]
                        return response.status

                # Hold the first four checks so a burst cannot pass by accident.
                release = asyncio.Event()
                active = peak = 0

                async def delayed(fn, *params, **kwargs):
                    nonlocal active, peak
                    if fn is not window.allowed:
                        return await original(fn, *params, **kwargs)
                    active += 1
                    peak = max(active, peak)
                    try:
                        await release.wait()
                        return await original(fn, *params, **kwargs)
                    finally:
                        active -= 1

                delays[db] = delayed
                try:
                    batch = asyncio.gather(*(get(p) for p in files))
                    try:
                        await asyncio.wait_for(seen.wait(), 5)
                        if stop_early:
                            window.stop(db)
                    finally:
                        release.set()
                    results = Counter(await asyncio.wait_for(batch, 10))
                finally:
                    del delays[db]
                print(host, 'stop' if stop_early else 'burst', dict(results), 'peak', peak)
                assert peak == 4
                assert results == {503 if stop_early else 200: 20, 429: 4}
                window.stop(db)
                assert await get('/release/0') == 503
                with closing(window.ro.connect(db)) as c:
                    row = c.execute('select reads, static_budget.remaining, quota.remaining, '
                                    'quota.bytes from static_budget, quota').fetchone()
                    reads = 0 if stop_early else 20
                    assert row == (reads, meter.LIMIT - reads * 65536, 36, 36 * window.ro.MAX)
        finally:
            window.stop(db)
            await runner.cleanup()


async def main():
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-days', '1', '-subj', '/CN=localhost', '-addext',
                        'subjectAltName=IP:127.0.0.1,IP:::1', '-keyout', base / 'key',
                        '-out', base / 'cert'], check=True, stderr=subprocess.PIPE)
        for stop in (False, True):
            with tempfile.TemporaryDirectory(dir=base) as a, tempfile.TemporaryDirectory(dir=base) as b:
                results = await asyncio.gather(trial(Path(a), '127.0.0.1', stop),
                                               trial(Path(b), '::1', stop), return_exceptions=True)
                for result in results:
                    if isinstance(result, BaseException):
                        raise result


if __name__ == '__main__':
    if not __debug__ or os.geteuid() == 0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with patch.object(asyncio, 'to_thread', dispatch):
        asyncio.run(main())
