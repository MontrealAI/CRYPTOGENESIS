"""Serve a fixed immutable TEST fixture in a disposable loopback process."""

import asyncio
import json
import ssl
import sys
from hashlib import sha256
from pathlib import Path

from aiohttp import web

ASSETS = (
    "index.html",
    "core.zip",
    "client.js",
    "pq.js",
    "wallet.py",
    "py/pyodide.js",
    "py/pyodide.asm.mjs",
    "py/pyodide.asm.wasm",
    "py/python_stdlib.zip",
    "py/pyodide-lock.json",
)


def digest(data):
    return sha256(data).hexdigest()


def manifest(content):
    return digest(
        json.dumps({k: digest(v) for k, v in content.items()}, sort_keys=True).encode()
    )


def stage(base, dest, html):
    dest.mkdir(mode=0o700)
    data = {"index.html": html.encode()}
    for name in ASSETS[1:]:
        source = (
            base / "node_modules/pyodide" / name[3:]
            if name.startswith("py/")
            else base / name
        )
        data[name] = source.read_bytes()
    for name, value in data.items():
        path = dest / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(value)
    return manifest(data)


async def serve(port, dest, pin, cert, key):
    if port not in (8873, 8875):
        raise ValueError("fixture only")
    data = {k: (dest / k).read_bytes() for k in ASSETS}
    if manifest(data) != pin:
        raise ValueError("unexpected application")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    types = {
        "html": "text/html",
        "js": "text/javascript",
        "mjs": "text/javascript",
        "wasm": "application/wasm",
        "json": "application/json",
    }

    async def asset(req):
        if req.headers.getall("Host", []) != [f"localhost:{port}"]:
            raise web.HTTPForbidden()
        name = "index.html" if req.raw_path == "/CRYPTOGENESIS/" else req.raw_path[1:]
        if name not in data:
            raise web.HTTPNotFound()
        return web.Response(
            body=data[name],
            content_type=types.get(name.split(".")[-1], "application/octet-stream"),
            headers={"Cache-Control": "no-store"},
        )

    app = web.Application()
    app.router.add_get("/{path:.*}", asset)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port, ssl_context=context).start()
    print(pin, flush=True)
    await asyncio.Event().wait()


async def start(stack, port, dest, pin, crt, key):
    p = await asyncio.create_subprocess_exec(
        sys.executable,
        str(Path(__file__).resolve()),
        str(port),
        str(dest),
        pin,
        str(crt),
        str(key),
        stdout=asyncio.subprocess.PIPE,
    )

    async def stop():
        if p.returncode is None:
            p.terminate()
        await asyncio.wait_for(p.wait(), 10)

    stack.push_async_callback(stop)
    assert await asyncio.wait_for(p.stdout.readline(), 15) == (pin + "\n").encode()
    return p


if __name__ == "__main__":
    asyncio.run(serve(int(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:]))
