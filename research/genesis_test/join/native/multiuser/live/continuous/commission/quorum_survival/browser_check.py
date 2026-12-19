"""Before creating seats, verify the packaged Chromium <-> Python boundary."""

import asyncio
import os
from pathlib import Path

from aiohttp import web
from playwright.async_api import async_playwright

from publisher import ASSETS


async def check():
    base = Path(__file__).resolve().parent

    async def serve(request):
        if request.raw_path == "/":
            return web.Response(
                text='<script src="/py/pyodide.js"></script>'
                '<script src="/pq.js"></script>'
                '<script src="/client.js"></script>',
                content_type="text/html",
            )
        name = request.raw_path[1:]
        if name not in ASSETS[1:]:
            raise web.HTTPNotFound()
        path = (
            base / "node_modules/pyodide" / name[3:]
            if name.startswith("py/")
            else base / name
        )
        return web.FileResponse(path)

    app = web.Application()
    app.router.add_get("/{asset:.*}", serve)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(executable_path=os.environ["CHROMIUM"])
            try:
                page = await browser.new_page(service_workers="block")
                await page.goto(f"http://127.0.0.1:{runner.addresses[0][1]}/")
                answer = await page.evaluate("""async () => {
                  window.py = await loadPyodide({indexURL: location.origin+'/py/'})
                  py.unpackArchive(await (await fetch('/core.zip')).arrayBuffer(), 'zip')
                  py.runPython(await (await fetch('/wallet.py')).text())
                  return call('[p.SEATS,v]', {amount:7, memo:'Essai privé'})
                }""")
                if answer != [
                    ["seat-a", "seat-b", "seat-c", "seat-d"],
                    {"amount": 7, "memo": "Essai privé"},
                ]:
                    raise ValueError("Wallet bridge changed")
                print("PASS packaged browser bridge", browser.version)
            finally:
                await browser.close()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(check())
