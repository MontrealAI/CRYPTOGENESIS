"""Use the unchanged work wallet's public receipt verifier on a blank origin."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from aiohttp import web
from playwright.async_api import async_playwright
from gateway import descriptor, sha
from ingress import configure, pinned
from work_trial import ORIGIN
from verify import raw, require


async def run(tmp, port, client, anchor, height, lang):
    start = monotonic()
    pins = anchor['pins']
    room = sha(descriptor(pins, ORIGIN))
    row = anchor['events'][height-1]
    out = tmp/'out'
    out.mkdir()
    (out/'pins').write_bytes(raw(pins))
    home = tmp/'home'
    subprocess.run(['sh',Path(__file__).resolve().parent.parent/'local_tls.sh',home],check=True)
    app = pinned(client, tmp, ORIGIN, room, port, work_ui=True)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, '127.0.0.1', 8765,
                          ssl_context=configure(home/'test.pem',home/'test.key')).start()
        async with async_playwright() as driver:
            browser = await driver.chromium.launch(executable_path=os.environ['CHROMIUM'],
                env={**os.environ,'HOME':str(home)},args=['--disable-gpu','--disk-cache-size=1048576'])
            try:
                page = await browser.new_page()
                reads = set()
                def observe(response):
                    if response.headers.get('x-test-source') == 'replica':
                        reads.add(response.url.split('/')[-1].split('?')[0])
                page.on('response', observe)
                await page.goto(f"{ORIGIN}/?{lang}#receipt/{room}/{row['root']}/{row['tx']}")
                await page.locator('#proof h2').wait_for(state='visible',timeout=180000)
                proof = await page.locator('#proof').text_content()
                require(all(row[k] in proof for k in ('tx','root','block','settlement')), 'Wrong receipt')
                require(len(reads) == height*3+2 and await page.locator('#join').is_hidden(), 'Wrong source')
                return dict(height=height, lang=lang, version=browser.version, reads=len(reads),
                            tx=row['tx'], elapsed_ms=round((monotonic()-start)*1000))
            finally:
                await browser.close()
    finally:
        await runner.cleanup()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        result = asyncio.run(run(Path(tmp), int(sys.argv[1]), Path(os.environ['TEST_ROOM_CLIENT']),
                                 json.load(sys.stdin), int(sys.argv[2]), sys.argv[3]))
        print(json.dumps(result))
