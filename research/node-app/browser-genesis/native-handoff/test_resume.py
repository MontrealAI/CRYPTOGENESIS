"""Local Chromium lifecycle and cold alternate-origin test. No public listeners."""
from pathlib import Path
from threading import Thread
import sys, json, time
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
from viewer import server

root, routes = map(Path,sys.argv[1:3])
digest, chrome = sys.argv[3:]
def start(name):
    srv,url=server(root/'web',routes/name,digest)
    Thread(target=srv.serve_forever,daemon=True).start()
    return srv,url
def verify(page):
    start=time.monotonic()
    page.locator('#run').press('Enter')
    page.wait_for_function('mode===2||mode===3',timeout=240000)
    if page.locator('li').count()!=7:
        raise ValueError('missing verified history')
    return round(time.monotonic()-start,3),page.text_content('#identity')

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=chrome)
    primary,url=start('direct.bin')
    try:
        page=browser.new_page(locale='en-CA')
        page.goto(url)
        cdp=page.context.new_cdp_session(page)
        cdp.send('Page.setWebLifecycleState',{'state':'frozen'})
        page.context.set_offline(True)
        time.sleep(2)
        cdp.send('Page.setWebLifecycleState',{'state':'active'})
        page.locator('#run').press('Enter')
        page.wait_for_function('mode===3',timeout=15000)
        if page.locator('li').count():
            raise ValueError('false success while offline')
        page.context.set_offline(False)
        resumed,identity=verify(page)
    finally:
        primary.shutdown()
        primary.server_close()
    page.locator('#run').press('Enter')
    page.wait_for_function('mode===3',timeout=15000)
    if page.locator('li').count():
        raise ValueError('stale results')
    browser.close()
    alt,alternate=start('relay-b.bin')
    try:
        if alternate==url:
            raise ValueError('origin reused')
        fresh=p.chromium.launch(executable_path=chrome)
        late=fresh.new_page(locale='fr-CA')
        late.goto(alternate)
        cold,recovered=verify(late)
        audit=json.loads((routes/'audit.json').read_text())
        if identity!=audit['chain']+' / '+audit['tip'] or identity!=recovered:
            raise ValueError('different chain or tip')
        fresh.close()
        print(json.dumps(dict(reconnected_s=resumed,alternate_s=cold,primary_off=True,
            frozen_seconds=2,offline_refused=True,manual_alternate=True)))
    finally:
        alt.shutdown()
        alt.server_close()
