"""Private dual-stack TEST. Two cold readers, one durable proof budget, no browser."""
import asyncio
from contextlib import closing, ExitStack
import hashlib
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import zipfile

from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pilot import materialize, tls, ro, witness
import archive_window as window

U1 = '5aee91e795d719f66178cd9da0c78ea2841b71a1f7dabd8feac0abdb9745c13a'


def unpack(kit, app):
    with kit.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == U1
        with zipfile.ZipFile(f) as z:
            for name in z.namelist():
                if name.startswith('reader/') or name in ('reader.py', 'verify_receipt.py'):
                    z.extract(name, app)
    assert hashlib.sha256((app / 'verify_receipt.py').read_bytes()).hexdigest() == witness.VERIFIER


async def verify(app, folder, pins):
    base = app / 'reader'
    mesh = base / 'research/genesis_test/join/native/multiuser/live/continuous/mesh'
    paths = [app, mesh, mesh.parent, mesh.parents[1], mesh.parents[2], mesh.parents[3] / 'web', base]
    proc = await asyncio.create_subprocess_exec(
        sys.executable, '-B', '-s', app / 'verify_receipt.py', folder, pins, cwd=app,
        env=dict(BEACON_MESH=str(mesh), PYTHONPATH=os.pathsep.join(map(str, paths)),
                 PATH=os.defpath, PYTHONDONTWRITEBYTECODE='1'))
    try:
        assert await asyncio.wait_for(proc.wait(), 120) == 0
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


async def trial(root, archive, kit):
    app, public, pins = root / 'app', root / 'public', root / 'pins'
    unpack(kit, app)
    public.mkdir()
    keys = materialize(archive, public, pins)
    ctx, _ = tls(root)
    trust = ssl.create_default_context(cafile=str(root / 'cert'))
    state = root / 'quota'
    ro.inventory(state, keys, 36, 36 * ro.MAX)
    origin = 'https://reader.invalid'
    with ExitStack() as stack:
        v4 = stack.enter_context(socket.socket(socket.AF_INET))
        v6 = stack.enter_context(socket.socket(socket.AF_INET6))
        v6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        v4.bind(('127.0.0.1', 0))
        port = v4.getsockname()[1]
        v6.bind(('::1', port))
        authority = f'localhost:{port}'
        args = state, authority, origin
        window.arm(*args)
        runner = web.AppRunner(window.application(public, *args), access_log=None)
        await runner.setup()
        try:
            for sock in (v4, v6):
                await web.SockSite(runner, sock, ssl_context=ctx).start()
            headers = {'Host': authority, 'Origin': origin}

            async def cold(literal, folder):
                folder.mkdir()
                async with ClientSession(headers=headers) as client:
                    for key in keys:
                        url = f'https://{literal}:{port}/ipfs/{key}?format=raw'
                        async with client.get(url, ssl=trust, allow_redirects=False) as r:
                            assert r.status == 200 and r.headers['Access-Control-Allow-Origin'] == origin
                            data = await r.read()
                            assert data == (public / key).read_bytes()
                            (folder / key).write_bytes(data)
                assert sum(p.stat().st_size for p in folder.iterdir()) == 1515347

            async with asyncio.TaskGroup() as group:
                group.create_task(cold('127.0.0.1', root / 'v4'))
                group.create_task(cold('[::1]', root / 'v6'))
        finally:
            window.stop(state)
            await runner.cleanup()
    assert not window.allowed(*args)
    with closing(ro.connect(state)) as c:
        assert c.execute('select active,remaining,bytes from quota').fetchall() == [(0, 18, 18 * ro.MAX)]
    for key in keys:
        (public / key).unlink()
    for family in ('v4', 'v6'):
        await verify(app, root / family, pins)
        print(family, 'PASS after listener shutdown and source removal', flush=True)
    print('Shared remaining budget: 18 reads, 18 MiB. Historical TEST only.')


if __name__ == '__main__':
    if not __debug__ or os.geteuid() == 0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(trial(Path(tmp), *map(Path, sys.argv[1:])))
