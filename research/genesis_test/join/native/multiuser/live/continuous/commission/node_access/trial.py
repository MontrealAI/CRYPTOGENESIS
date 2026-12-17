"""Explicit disposable TEST exercise only. No live activation path."""
import argparse
import asyncio
import base64
from contextlib import AsyncExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
sys.path[:0] = list(map(str, [HERE, HERE.parent/'quorum/challenge', HERE.parent/'archive_trial']))
from access import access, direct_gateway
from build import derive, CLIENT, linked
from mirror import Mirror
from boundaries import check_routes
from browser import check, read, local, gateway, relay, wait_for
from release import readback, runtime

STATIC = 'f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470'
PREFIX = '/CRYPTOGENESIS/'
PROOF = 'https://localhost:8874'


def fixture(root, fronts):
    # Reuse the challenge's fresh TLS home and pinned session. A throwaway
    # directory key authorizes a direct gateway, relay and a separate read-only NODE.
    room, _ = local.setup(root, fronts)
    trust = read(root/'trust.json')
    body = read(root/'routes.json')['body']
    key = Ed25519PrivateKey.generate()
    trust['key'] = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    trust['bootstrap'].append(PROOF)
    body['proofs'].insert(0, PROOF)
    sig = base64.b64encode(key.sign(linked.raw(body))).decode()
    data = linked.raw(trust)
    (root/'trust.json').write_bytes(data)
    (root/'pin').write_text(sha256(data).hexdigest())
    (root/'routes.json').write_bytes(linked.raw(dict(body=body, signature=sig)))
    return room, sha256(data).hexdigest(), (root/'routes.json').read_bytes()


def static(root, port):
    folder = root/'build/site'
    site = web.Application()

    @web.middleware
    async def restrict(req, handler):
        if req.host != f'localhost:{port}' or req.method != 'GET' or not req.path.startswith(PREFIX):
            raise web.HTTPForbidden()
        return await handler(req)

    async def start(_):
        return web.FileResponse(folder/'index.html')

    async def trust(_):
        return web.FileResponse(root/'trust.json')

    site.middlewares.append(restrict)
    site.router.add_get(PREFIX, start)
    site.router.add_get(PREFIX+'trust.json', trust)
    site.router.add_static(PREFIX, folder)
    return site


async def listen(stack, app, port, tls, *, with_relay=False):
    # Force a new transport after every reply in the fault-injection trial.
    # Closing a listening socket alone leaves existing HTTP sessions alive.
    @web.middleware
    async def close_transport(req, handler):
        response = await handler(req)
        response.force_close()
        return response
    app.middlewares.insert(0, close_transport)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    stack.push_async_callback(runner.cleanup)
    site = web.TCPSite(runner, '127.0.0.1', port, ssl_context=tls)
    await site.start()
    if with_relay:
        loopback = web.TCPSite(runner, '127.0.0.1', 8765, ssl_context=tls)
        await loopback.start()
        return site, loopback
    return site


async def run(root, fronts, webroot, app, chromium):
    for name in ('NODE_OPTIONS', 'NODE_PATH', 'PYTHONHOME', 'PYTHONPATH', 'MESH_TRACE'):
        os.environ.pop(name, None)
    runtime()
    readback(app)
    manifest = linked.read(fronts/'FRONTS.json')
    check(sha256(manifest).hexdigest() == linked.FRONTS, 'Front inventory')
    for name in ('anchor.py', 'front.py', 'web/port.py', 'web/field.py'):
        check(sha256((fronts/name).read_bytes()).hexdigest() == json.loads(manifest)['files'][name], name)
    check(root.is_absolute() and root.resolve() == root and
          not any(root.is_relative_to(p) for p in (app, webroot, fronts)), 'Separate run')
    root.mkdir(mode=0o700)
    check(derive(webroot, root/'build') == STATIC, 'Browser output')
    for name in ('spool', 'spool/in', 'spool/out', 'private', 'verified', 'first', 'second', 'helia'):
        (root/name).mkdir(mode=0o700)
    out = root/'spool/out'
    (root/'public').symlink_to(out)
    worker = subprocess.Popen([sys.executable, '-I', '-B', HERE.parent/'quorum/challenge/seats.py',
                               root, fronts, app])
    try:
        await wait_for(out/'feed', worker)
        room, pin, signed = fixture(root, fronts)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(root/'server.pem', root/'server.key')
        service = gateway.gateway(webroot, root/'spool', relay.ORIGIN, expected_room=room)
        relay.install(service, root/'spool', room, {})
        async with AsyncExitStack() as stack:
            pin_hash = sha256((out/'pins').read_bytes()).hexdigest()
            index = linked.Index(out, root/'first', pin_hash, room, 8 << 20)
            direct_gateway(service, 8871, room, signed, linked.middleware(index))
            # The direct NODE works without the relay. An optional relay uses
            # the same admission process on its original private loopback socket.
            direct, intake = await listen(stack, service, 8871, tls, with_relay=True)
            front = linked.application(fronts, 8872, room, root/'server.pem', webroot, CLIENT,
                                       out, root/'second', pin_hash, 8 << 20)
            front.middlewares.insert(1, access(8872, room, signed))
            nodes = [direct, await listen(stack, front, 8872, tls)]
            mirror = await Mirror.open(root, app, read(out/'pins')['cid'])
            stack.push_async_callback(mirror.close)
            check(await mirror.read('audit') == read(root/'target.json'), 'Initial observer')
            proof_app = web.Application(middlewares=[access(8874, room, signed, mirror=mirror)])
            proofs = await listen(stack, proof_app, 8874, tls)
            ui = await listen(stack, static(root, 8873), 8873, tls)
            await listen(stack, static(root, 8875), 8875, tls)
            await check_routes(root, room)
            print('Origin, role and shared turn checks passed', flush=True)
            driver = await stack.enter_async_context(async_playwright())
            browser = await driver.chromium.launch(executable_path=chromium, args=[
                '--disable-gpu', '--no-proxy-server', '--disable-background-networking',
                '--disk-cache-size=1048576', '--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(browser.close)
            print('Chromium', browser.version, flush=True)
            from exercise_access import exercise
            result = await exercise(root, browser, room, pin, ui, nodes, intake, proofs, mirror, worker)
    finally:
        (root/'stop').touch()
        check(await asyncio.to_thread(worker.wait, 120) == 0, 'Native worker failed')
    result.update(static_sha256=STATIC, field=False, public=False)
    (root/'observations.json').write_text(json.dumps(result, indent=2)+'\n')
    print('PASS', result)


if __name__ == '__main__':
    os.umask(0o077)
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__, 'Use python -I -B')
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('run', 'fronts', 'web', 'app', 'chromium'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--disposable-test-only', required=True, action='store_true')
    args = parser.parse_args()
    asyncio.run(run(args.run, *(linked.directory(p) for p in (args.fronts, args.web, args.app)),
                    args.chromium))
