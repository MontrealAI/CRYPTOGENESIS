"""Disposable single-host TEST fanout. No ledger, signing, ordering or persistence."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import secrets


@asynccontextmanager
async def mesh(origin, *, tls=None, observed=False):
    from websockets.asyncio.server import serve
    routes = ["/" + secrets.token_urlsafe(24) for _ in range(4)]
    peers = {}
    used = set()
    saw = asyncio.Event()

    async def forward(ws):
        path = ws.request.path
        if path not in routes or path in used:
            await ws.close(1008)
            return
        used.add(path)
        seat = routes.index(path)
        peers[seat] = ws
        try:
            async for data in ws:
                if not isinstance(data, str) or len(peers) != 4:
                    await ws.close(1008)
                    break
                async with asyncio.timeout(5):
                    await asyncio.gather(*(other.send(str(seat) + data)
                                           for i, other in peers.items() if i != seat))
                saw.set()
        finally:
            peers.pop(seat, None)

    async with serve(forward, "127.0.0.1", 0, origins=[origin], compression=None,
                     max_size=4 << 20, max_queue=4, close_timeout=1, ssl=tls) as server:
        port = server.sockets[0].getsockname()[1]
        scheme = "wss" if tls else "ws"
        urls = [f"{scheme}://127.0.0.1:{port}{path}" for path in routes]
        yield (urls, saw) if observed else urls


async def browser_decision(peers, *, tls=None):
    from urllib.parse import urlsplit
    url = urlsplit(peers[0].page.url)
    script = Path(__file__).with_name("round.js").read_text()
    async with mesh(f"{url.scheme}://{url.netloc}", tls=tls) as urls:
        async with asyncio.timeout(120):
            await asyncio.gather(*(p.page.evaluate(script, endpoint)
                                   for p, endpoint in zip(peers, urls, strict=True)))
            tasks = [asyncio.create_task(p.page.evaluate("() => window.runRound()"))
                     for p in peers]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                results = [t.result() for t in done]
                return results[0]
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await asyncio.gather(*(p.page.evaluate("() => window.stopRound()") for p in peers))
