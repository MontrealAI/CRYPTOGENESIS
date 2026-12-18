"""Concurrent cold Chromium readers, one private TEST window and shared budgets."""
import asyncio
from collections import Counter
from contextlib import closing
import hashlib
import os
from pathlib import Path
from urllib.parse import unquote
import sys
import tempfile
import time

from aiohttp import web
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entry_trial import build, listener, materialize, meter, ro, tls, window
from pilot import witness


async def trial(root, archive, assets, chrome):
    with chrome.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == '78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121'
    public = root / 'public'
    public.mkdir()
    pins, db = root / 'pins', root / 'state'
    keys = materialize(archive, public, pins)
    ctx, pin = tls(root)
    ro.inventory(db, keys, 36, 36 * ro.MAX)
    runners = []

    async def close():
        while runners:
            await runners.pop().cleanup()

    with listener(False) as a, listener(True) as p:
        origin = 'https://127.0.0.1:' + str(a.getsockname()[1])
        authority = '[::1]:' + str(p.getsockname()[1])
        start = time.time_ns()
        end = start + 360 * 10**9
        files, url = build(assets, public, pins, keys, origin, authority, start, end)
        meter.prepare(db, files)
        args = db, authority, origin
        window.arm(*args, utc_window=(start, end))
        monitor = asyncio.create_task(window.cutoff(*args, close))
        reads = Counter()
        statuses = Counter()

        async def record_assets(req, res):
            if req.raw_path.startswith('/release/'):
                statuses[res.status] += 1


        async def record(req, res):
            if res.status == 200:
                reads[req.raw_path] += 1

        try:
            gateway = window.application(public, *args)
            gateway.on_response_prepare.append(record)
            static = meter.application(*args, files)
            static.on_response_prepare.append(record_assets)
            for app, sock in [(static, a), (gateway, p)]:
                runner = web.AppRunner(app, access_log=None)
                runners.append(runner)
                await runner.setup()
                await web.SockSite(runner, sock, ssl_context=ctx).start()
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(executable_path=str(chrome), args=[
                    '--ignore-certificate-errors-spki-list=' + pin, '--disable-background-networking',
                    '--no-proxy-server'])

                async def cold(locale):
                    page = await browser.new_page(locale=locale, viewport=dict(width=390, height=844),
                                                  is_mobile=True, has_touch=True)
                    before = time.monotonic()
                    await page.goto(url)
                    await page.locator('#verify').click(timeout=45000)
                    await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",
                                                 timeout=310000)
                    print(locale, await page.inner_text('#status'), round(time.monotonic()-before, 3), flush=True)
                    assert await page.get_attribute('body', 'data-state') == 'verified'
                    await page.locator('summary').click()
                    assert await page.text_content('code') == witness.SPEC['tx']
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.locator('#share').click()
                    assert unquote(await page.locator('#portable').input_value()) == unquote(url)

                try:
                    async with asyncio.TaskGroup() as group:
                        for locale in ('fr-CA', 'en-CA'):
                            group.create_task(cold(locale))
                finally:
                    await browser.close()
        finally:
            print('Asset responses', dict(statuses), flush=True)
            window.stop(db)
            await monitor
            await close()
    assert set(statuses) == {200}
    assert reads == {'/ipfs/' + k + '?format=raw': 2 for k in keys}
    assert not window.allowed(*args)
    with closing(ro.connect(db)) as c:
        assert c.execute('select active,remaining,bytes from quota').fetchall() == [(0, 18, 18 * ro.MAX)]
        print('Static reads and bytes', c.execute('select reads,?-remaining from static_budget',
                                                 (meter.LIMIT,)).fetchone())
    print('PASS two cold contexts, one shared window, 18 proof reads remaining')


if __name__ == '__main__':
    if not __debug__ or os.geteuid() == 0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(trial(Path(tmp), *map(Path, sys.argv[1:])))
